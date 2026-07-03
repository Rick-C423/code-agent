"""服务层模块：承载仓库导入、扫描、检索、索引、报告和配置等核心业务。"""

import threading
import time
import uuid
from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any

from sqlmodel import Session

from app.services.analysis_workflow_service import AnalysisWorkflowService, WORKFLOW_NODE_META, WORKFLOW_NODE_ORDER
from app.storage.database import engine


class JobService:
    """后台任务服务：管理异步分析任务的创建、进度、结果和错误。"""
    def __init__(self) -> None:
        """初始化对象依赖和运行时状态。"""
        self._jobs: dict[str, dict[str, Any]] = {}
        self._lock = threading.Lock()

    def create_analysis_job(self, repo_url: str | None = None, local_path: str | None = None) -> dict:
        """构建函数：把原始输入转换为后续可复用的结构、图或索引。"""
        job_id = uuid.uuid4().hex
        job = {
            "job_id": job_id,
            "type": "analysis_workflow",
            "status": "queued",
            "repo_id": "",
            "run_id": "",
            "created_at": self._now(),
            "started_at": "",
            "finished_at": "",
            "elapsed_ms": 0,
            "nodes": [],
            "result": None,
            "error": "",
        }
        with self._lock:
            self._jobs[job_id] = job

        thread = threading.Thread(target=self._run_analysis, args=(job_id, repo_url, local_path), daemon=True)
        thread.start()
        return self.get_job(job_id) or job

    def get_job(self, job_id: str) -> dict | None:
        """读取函数：在安全边界内读取文件、配置或已持久化的分析产物。"""
        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return None
            snapshot = dict(job)
            snapshot["nodes"] = [dict(node) for node in job["nodes"]]
            if snapshot["started_at"] and snapshot["status"] in {"queued", "running"}:
                snapshot["elapsed_ms"] = int((time.perf_counter() - job["_started_perf"]) * 1000)
            snapshot.pop("_started_perf", None)
            return self._enrich_snapshot(snapshot)

    def _run_analysis(self, job_id: str, repo_url: str | None, local_path: str | None) -> None:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        started_perf = time.perf_counter()
        self._update(job_id, status="running", started_at=self._now(), _started_perf=started_perf)
        try:
            with Session(engine) as session:
                service = AnalysisWorkflowService(session, progress_callback=self._progress_callback(job_id))
                result = service.run(repo_url=repo_url, local_path=local_path)
            elapsed_ms = int((time.perf_counter() - started_perf) * 1000)
            self._update(
                job_id,
                status="completed",
                repo_id=result["repo_id"],
                run_id=result["run_id"],
                result=result,
                finished_at=self._now(),
                elapsed_ms=elapsed_ms,
            )
        except Exception as exc:
            elapsed_ms = int((time.perf_counter() - started_perf) * 1000)
            self._update(job_id, status="failed", error=str(exc), finished_at=self._now(), elapsed_ms=elapsed_ms)

    def _progress_callback(self, job_id: str) -> Callable[[dict], None]:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        def callback(event: dict) -> None:
            """函数：处理与其名称对应的业务逻辑，并返回结构化结果。"""
            with self._lock:
                job = self._jobs.get(job_id)
                if not job:
                    return
                nodes = job["nodes"]
                name = event.get("name", "")
                existing = next((node for node in nodes if node.get("name") == name), None)
                if existing:
                    existing.update(event)
                else:
                    nodes.append(dict(event))
        return callback

    def _update(self, job_id: str, **updates) -> None:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        with self._lock:
            if job_id in self._jobs:
                self._jobs[job_id].update(updates)

    def _enrich_snapshot(self, job: dict) -> dict:
        """补充前端直接可用的进度、当前节点和完整调用链。"""
        nodes = job.get("nodes", [])
        node_by_name = {node.get("name", ""): node for node in nodes}
        ordered_names = WORKFLOW_NODE_ORDER + [
            node.get("name", "") for node in nodes if node.get("name", "") not in WORKFLOW_NODE_ORDER
        ]
        call_flow = [self._flow_item(name, index, node_by_name.get(name)) for index, name in enumerate(ordered_names)]
        completed_count = sum(1 for item in call_flow if item["status"] == "completed")
        failed_item = next((item for item in call_flow if item["status"] == "failed"), None)
        running_item = next((item for item in call_flow if item["status"] == "running"), None)
        pending_item = next((item for item in call_flow if item["status"] == "pending"), None)
        current = running_item or failed_item or pending_item
        total = len(call_flow) or 1
        if job.get("status") == "completed":
            percent = 100
        elif failed_item:
            percent = int((completed_count / total) * 100)
        else:
            percent = min(99, int((completed_count / total) * 100))
        if job.get("status") == "queued":
            percent = 0
        job["progress"] = {
            "total": total,
            "completed": completed_count,
            "running": 1 if running_item else 0,
            "failed": 1 if failed_item else 0,
            "percent": percent,
        }
        job["current_node"] = current
        job["next_nodes"] = [item["name"] for item in call_flow if item["status"] == "pending"][:3]
        job["call_flow"] = call_flow
        return job

    def _flow_item(self, name: str, index: int, node: dict | None) -> dict:
        """把运行节点和静态流程目录合并为一个 UI 友好的节点。"""
        meta = WORKFLOW_NODE_META.get(name, {})
        detail = (node or {}).get("detail", {})
        return {
            "name": name,
            "title": detail.get("title") or meta.get("title") or name,
            "status": (node or {}).get("status", "pending"),
            "index": index + 1,
            "duration_ms": (node or {}).get("duration_ms", 0),
            "purpose": detail.get("purpose") or meta.get("purpose", ""),
            "summary": (node or {}).get("summary", {}),
            "outputs": (node or {}).get("outputs", {}),
        }

    def _now(self) -> str:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        return datetime.now(timezone.utc).isoformat()


job_service = JobService()
