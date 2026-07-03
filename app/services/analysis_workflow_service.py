"""服务层模块：承载仓库导入、扫描、检索、索引、报告和配置等核心业务。"""

import json
import time
import uuid
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlmodel import Session

from app.core.exceptions import AppError
from app.services.artifact_service import ArtifactService, SCHEMA_VERSION
from app.services.code_map_service import CodeMapService
from app.services.index_service import IndexService
from app.services.project_logic_service import ProjectLogicService
from app.services.repo_service import RepoService
from app.services.report_service import ReportService
from app.services.scan_service import ScanService
from app.services.tech_detect_service import TechDetectService
from app.storage.models import RepoRecord, WorkflowRunRecord


WORKFLOW_NODE_ORDER = [
    "repo_prepare",
    "scan_tree",
    "detect_tech",
    "build_code_map",
    "understand_project_logic",
    "persist_symbols",
    "optional_vector_index",
    "generate_report_summary",
    "write_manifest",
]

WORKFLOW_NODE_META = {
    "repo_prepare": {
        "title": "Repository preparation",
        "purpose": "Clone GitHub repository or register a local path, then create/update repository metadata.",
    },
    "scan_tree": {
        "title": "Directory scan",
        "purpose": "Build a filtered directory tree and architecture summary.",
    },
    "detect_tech": {
        "title": "Technology detection",
        "purpose": "Detect languages, frameworks, databases, middleware, build tools, and deployment clues.",
    },
    "build_code_map": {
        "title": "Code value map",
        "purpose": "Parse source files into file/class/function/method value summaries.",
    },
    "understand_project_logic": {
        "title": "Project logic",
        "purpose": "Build file reading notes and project runtime logic with rule evidence and optional LLM understanding.",
    },
    "persist_symbols": {
        "title": "Symbol index",
        "purpose": "Write searchable symbol index for files, classes, functions, and methods.",
    },
    "optional_vector_index": {
        "title": "Optional vector index",
        "purpose": "Build local vector/RAG index when embedding configuration is available.",
    },
    "generate_report_summary": {
        "title": "Report summary",
        "purpose": "Generate Markdown repository report from static analysis artifacts.",
    },
    "write_manifest": {
        "title": "Artifact manifest",
        "purpose": "Write artifact manifest so later UI/API calls can reuse local files.",
    },
}


class AnalysisWorkflowService:
    """仓库分析工作流服务：按固定节点生成并保存目录树、技术栈、代码地图、索引和报告。"""
    def __init__(self, session: Session, progress_callback: Callable[[dict], None] | None = None) -> None:
        """初始化对象依赖和运行时状态。"""
        self.session = session
        self.progress_callback = progress_callback
        self.repo_service = RepoService(session)
        self.artifacts = ArtifactService()
        self.scan_service = ScanService()
        self.tech_service = TechDetectService()
        self.code_map_service = CodeMapService()
        self.project_logic_service = ProjectLogicService()
        self.index_service = IndexService()
        self.report_service = ReportService(session)

    def run(self, repo_url: str | None = None, local_path: str | None = None) -> dict:
        """函数：处理与其名称对应的业务逻辑，并返回结构化结果。"""
        run_id = uuid.uuid4().hex
        context: dict[str, Any] = {
            "run_id": run_id,
            "repo_url": repo_url,
            "local_path": local_path,
            "nodes": [],
            "artifacts": {},
        }
        status = "running"
        record: RepoRecord | None = None
        started_at = self._now_dt()

        try:
            record = self._run_node(
                context,
                "repo_prepare",
                lambda: self._repo_prepare(repo_url, local_path),
                detail={
                    "purpose": "Clone GitHub repository or register a local path, then create/update repository metadata.",
                    "input": {"repo_url": repo_url or "", "local_path": local_path or ""},
                    "expected_output": ["repo_id", "repository_name", "repository_path"],
                    "long_running_hint": "For GitHub URLs this node can spend time in git clone before later scan nodes start.",
                },
            )
            self._run_node(
                context,
                "scan_tree",
                lambda: self._scan_tree(record),
                detail={
                    "purpose": "Build a filtered directory tree and architecture summary.",
                    "input": {"repo_id": record.repo_id, "path": record.path},
                    "expected_output": ["repo_tree.json", "tree_summary", "core_directories"],
                },
            )
            self._run_node(
                context,
                "detect_tech",
                lambda: self._detect_tech(record),
                detail={
                    "purpose": "Detect languages, frameworks, databases, middleware, build tools, and deployment clues.",
                    "input": {"repo_id": record.repo_id, "path": record.path},
                    "expected_output": ["tech_stack.json"],
                },
            )
            code_map = self._run_node(
                context,
                "build_code_map",
                lambda: self._build_code_map(record),
                detail={
                    "purpose": "Parse source files into file/class/function/method value summaries.",
                    "input": {"repo_id": record.repo_id, "path": record.path},
                    "expected_output": ["code_map.json", "file_summaries/*.json"],
                },
            )
            self._run_node(
                context,
                "understand_project_logic",
                lambda: self._understand_project_logic(record, code_map),
                detail={
                    "purpose": "Build file reading notes and project runtime logic with rule evidence and optional LLM understanding.",
                    "input": {"repo_id": record.repo_id, "path": record.path},
                    "expected_output": ["project_logic.json", "file_notes", "runtime_steps"],
                },
            )
            self._run_node(
                context,
                "persist_symbols",
                lambda: self._persist_symbols(record, code_map),
                detail={
                    "purpose": "Write searchable symbol index for files, classes, functions, and methods.",
                    "input": {"repo_id": record.repo_id},
                    "expected_output": ["symbols.json"],
                },
            )
            self._run_node(
                context,
                "optional_vector_index",
                lambda: self._optional_vector_index(record),
                detail={
                    "purpose": "Build local vector/RAG index when embedding configuration is available.",
                    "input": {"repo_id": record.repo_id, "path": record.path},
                    "expected_output": ["vector_index.json"],
                },
            )
            self._run_node(
                context,
                "generate_report_summary",
                lambda: self._generate_report(record),
                detail={
                    "purpose": "Generate Markdown repository report from static analysis artifacts.",
                    "input": {"repo_id": record.repo_id},
                    "expected_output": ["data/reports/*.md"],
                },
            )
            manifest = self._run_node(
                context,
                "write_manifest",
                lambda: self._write_manifest(record, context),
                detail={
                    "purpose": "Write artifact manifest so later UI/API calls can reuse local files.",
                    "input": {"repo_id": record.repo_id, "run_id": run_id},
                    "expected_output": ["manifest.json", "workflow_runs/*.json"],
                },
            )
            status = "completed"
            record.analysis_status = status
            record.last_workflow_run_id = run_id
            record.artifact_dir = str(self.artifacts.artifact_dir(record.repo_id))
            self.session.add(record)
            self.session.commit()
            self._persist_run_record(record.repo_id, run_id, status, context, started_at)
            return {
                "repo_id": record.repo_id,
                "run_id": run_id,
                "status": status,
                "artifact_manifest": manifest,
                "nodes": context["nodes"],
            }
        except Exception as exc:
            status = "failed"
            error = exc.message if isinstance(exc, AppError) else str(exc)
            if record:
                record.analysis_status = status
                record.last_workflow_run_id = run_id
                record.artifact_dir = str(self.artifacts.artifact_dir(record.repo_id))
                self.session.add(record)
                self.session.commit()
                self._write_failed_run(record.repo_id, run_id, context, error)
                self._persist_run_record(record.repo_id, run_id, status, context, started_at, error=error)
            raise

    def get_manifest(self, repo_id: str) -> dict:
        """读取函数：在安全边界内读取文件、配置或已持久化的分析产物。"""
        return self.artifacts.read_json(repo_id, "manifest.json")

    def get_workflow_run(self, repo_id: str, run_id: str) -> dict:
        """读取函数：在安全边界内读取文件、配置或已持久化的分析产物。"""
        return self.artifacts.read_json(repo_id, f"workflow_runs/{run_id}.json")

    def _repo_prepare(self, repo_url: str | None, local_path: str | None) -> RepoRecord:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        record = self.repo_service.analyze(repo_url=repo_url, local_path=local_path)
        record.analysis_status = "running"
        record.artifact_dir = str(self.artifacts.artifact_dir(record.repo_id))
        self.session.add(record)
        self.session.commit()
        self.session.refresh(record)
        return record

    def _scan_tree(self, record: RepoRecord) -> dict:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        repo_path = Path(record.path)
        tree = self.scan_service.build_tree(repo_path)
        core_dirs = self.scan_service.core_directories(repo_path)
        architecture = self.scan_service.detect_architecture(repo_path)
        payload = {
            "schema_version": SCHEMA_VERSION,
            "repo_id": record.repo_id,
            "generated_at": self._now(),
            "tree": tree,
            "tree_summary": self.scan_service.tree_lines(tree, limit=120),
            "core_directories": core_dirs,
            "architecture_patterns": architecture,
        }
        self.artifacts.write_json(record.repo_id, "repo_tree.json", payload)
        record.tree_json = json.dumps(tree, ensure_ascii=False)
        self.session.add(record)
        self.session.commit()
        return payload

    def _detect_tech(self, record: RepoRecord) -> dict:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        tech_stack = self.tech_service.detect(Path(record.path))
        payload = {
            "schema_version": SCHEMA_VERSION,
            "repo_id": record.repo_id,
            "generated_at": self._now(),
            "tech_stack": tech_stack,
        }
        self.artifacts.write_json(record.repo_id, "tech_stack.json", payload)
        record.tech_stack_json = json.dumps(tech_stack, ensure_ascii=False)
        self.session.add(record)
        self.session.commit()
        return payload

    def _build_code_map(self, record: RepoRecord) -> dict:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        code_map = self.code_map_service.build_code_map(Path(record.path))
        payload = {
            "schema_version": SCHEMA_VERSION,
            "repo_id": record.repo_id,
            "generated_at": self._now(),
            **code_map,
        }
        self.artifacts.write_json(record.repo_id, "code_map.json", payload)
        self._write_file_summaries(record.repo_id, code_map["top_files"])
        return payload

    def _understand_project_logic(self, record: RepoRecord, code_map_payload: dict) -> dict:
        """生成项目运行逻辑、文件阅读档案和关系边。"""
        tech_stack = json.loads(record.tech_stack_json or "{}")
        payload = self.project_logic_service.build_project_logic(
            record.repo_id,
            Path(record.path),
            code_map_payload,
            tech_stack,
        )
        payload["generated_at"] = self._now()
        self.artifacts.write_json(record.repo_id, "project_logic.json", payload)
        return payload

    def _persist_symbols(self, record: RepoRecord, code_map_payload: dict) -> dict:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        payload = {
            "schema_version": SCHEMA_VERSION,
            "repo_id": record.repo_id,
            "generated_at": self._now(),
            "symbols": code_map_payload["symbols"],
        }
        self.artifacts.write_json(record.repo_id, "symbols.json", payload)
        return payload

    def _optional_vector_index(self, record: RepoRecord) -> dict:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        try:
            result = self.index_service.build_repo_index(record.repo_id, Path(record.path))
            record.index_status = "completed"
        except AppError as exc:
            result = {"repo_id": record.repo_id, "status": "not_configured", "error": exc.message}
            record.index_status = "not_configured"
        self.session.add(record)
        self.session.commit()
        payload = {
            "schema_version": SCHEMA_VERSION,
            "repo_id": record.repo_id,
            "generated_at": self._now(),
            "index": result,
        }
        self.artifacts.write_json(record.repo_id, "vector_index.json", payload)
        return payload

    def _generate_report(self, record: RepoRecord) -> dict:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        report = self.report_service.generate_full_report(record)
        return {
            "repo_id": record.repo_id,
            "report_path": report.report_path,
            "content_length": len(report.content),
        }

    def _write_manifest(self, record: RepoRecord, context: dict) -> dict:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        artifacts = {
            "repo_tree": "repo_tree.json",
            "tech_stack": "tech_stack.json",
            "code_map": "code_map.json",
            "project_logic": "project_logic.json",
            "symbols": "symbols.json",
            "vector_index": "vector_index.json",
            "workflow_run": f"workflow_runs/{context['run_id']}.json",
        }
        summary = {
            "analysis_status": "completed",
            "index_status": record.index_status,
            "node_count": len(context["nodes"]),
        }
        manifest = self.artifacts.write_manifest(record.repo_id, context["run_id"], artifacts, summary)
        context["artifacts"]["manifest"] = "manifest.json"
        self._write_run_json(record.repo_id, context["run_id"], "completed", context)
        return manifest

    def _write_file_summaries(self, repo_id: str, top_files: list[dict]) -> None:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        for file_summary in top_files[:80]:
            safe_name = self._safe_file_artifact_name(file_summary["path"])
            self.artifacts.write_json(
                repo_id,
                f"file_summaries/{safe_name}.json",
                {
                    "schema_version": SCHEMA_VERSION,
                    "repo_id": repo_id,
                    "generated_at": self._now(),
                    "file": file_summary,
                },
            )

    def _run_node(self, context: dict, name: str, fn: Callable[[], Any], detail: dict | None = None) -> Any:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        started = time.perf_counter()
        node = {"name": name, "status": "running", "started_at": self._now(), "detail": detail or {}}
        self._emit_progress(node)
        try:
            result = fn()
            node["status"] = "completed"
            node["summary"] = self._summarize_result(result)
            node["outputs"] = self._summarize_outputs(result)
            return result
        except Exception as exc:
            node["status"] = "failed"
            node["error"] = exc.message if isinstance(exc, AppError) else str(exc)
            raise
        finally:
            node["finished_at"] = self._now()
            node["duration_ms"] = int((time.perf_counter() - started) * 1000)
            context["nodes"].append(node)
            self._emit_progress(node)

    def _emit_progress(self, node: dict) -> None:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        if self.progress_callback:
            self.progress_callback(dict(node))

    def _summarize_result(self, result: Any) -> dict:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        if isinstance(result, RepoRecord):
            return {"repo_id": result.repo_id, "name": result.name, "path": result.path}
        if isinstance(result, dict):
            summary = {}
            for key, value in result.items():
                if key in {"tree", "files", "symbols", "top_files"} and isinstance(value, (list, dict)):
                    summary[key] = len(value)
                elif key in {"repo_id", "generated_at", "schema_version"}:
                    summary[key] = value
                elif isinstance(value, (str, int, float, bool)) or value is None:
                    summary[key] = value
            return summary
        return {"type": type(result).__name__}

    def _summarize_outputs(self, result: Any) -> dict:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        if isinstance(result, RepoRecord):
            return {
                "repo_id": result.repo_id,
                "name": result.name,
                "source": result.source,
                "path": result.path,
                "analysis_status": result.analysis_status,
            }
        if isinstance(result, dict):
            outputs: dict[str, Any] = {}
            for key, value in result.items():
                if key in {"tree", "files", "symbols", "top_files"} and isinstance(value, (list, dict)):
                    outputs[f"{key}_count"] = len(value)
                elif key == "tech_stack" and isinstance(value, dict):
                    outputs["tech_stack_keys"] = sorted(value.keys())
                elif key == "index" and isinstance(value, dict):
                    outputs["index_status"] = value.get("status", "unknown")
                    if value.get("error"):
                        outputs["index_error"] = value["error"]
                elif key in {"report_path", "content_length", "repo_id", "generated_at", "schema_version"}:
                    outputs[key] = value
            return outputs
        return {"type": type(result).__name__}

    def _persist_run_record(
        self,
        repo_id: str,
        run_id: str,
        status: str,
        context: dict,
        started_at: datetime,
        error: str = "",
    ) -> None:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        record = WorkflowRunRecord(
            run_id=run_id,
            repo_id=repo_id,
            status=status,
            artifact_path=str(self.artifacts.artifact_dir(repo_id) / f"workflow_runs/{run_id}.json"),
            started_at=started_at,
            finished_at=self._now_dt(),
            nodes_json=json.dumps(context["nodes"], ensure_ascii=False),
            error=error,
        )
        self.session.merge(record)
        self.session.commit()

    def _write_failed_run(self, repo_id: str, run_id: str, context: dict, error: str) -> None:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        self._write_run_json(repo_id, run_id, "failed", context, error=error)

    def _write_run_json(self, repo_id: str, run_id: str, status: str, context: dict, error: str = "") -> dict:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        payload = {
            "schema_version": SCHEMA_VERSION,
            "repo_id": repo_id,
            "run_id": run_id,
            "status": status,
            "generated_at": self._now(),
            "nodes": context["nodes"],
            "error": error,
        }
        self.artifacts.write_json(repo_id, f"workflow_runs/{run_id}.json", payload)
        return payload

    def _safe_file_artifact_name(self, relative_path: str) -> str:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        return relative_path.replace("/", "__").replace("\\", "__").replace(":", "_")

    def _now(self) -> str:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        return datetime.now(timezone.utc).isoformat()

    def _now_dt(self) -> datetime:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        return datetime.now(timezone.utc)
