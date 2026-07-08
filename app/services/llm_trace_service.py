"""服务层模块：承载仓库导入、扫描、检索、索引、报告和配置等核心业务。"""

import json
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.core.config import get_settings


class LLMTraceService:
    """LLMTraceService 类：封装与其名称对应的业务数据、状态或行为。"""
    def __init__(self) -> None:
        """初始化对象依赖和运行时状态。"""
        self.settings = get_settings()

    def trace_dir(self) -> Path:
        """函数：处理与其名称对应的业务逻辑，并返回结构化结果。"""
        path = self.settings.artifact_base_dir / "_llm_traces"
        path.mkdir(parents=True, exist_ok=True)
        return path

    def record(
        self,
        *,
        trace_type: str,
        provider: str,
        model: str,
        base_url: str,
        messages: list[dict[str, Any]] | None = None,
        request: dict[str, Any] | None = None,
        response: dict[str, Any] | None = None,
        error: str = "",
        repo_id: str = "",
        task_type: str = "",
        tools: list[str] | None = None,
        token_usage: dict[str, Any] | None = None,
        started_at: float | None = None,
    ) -> dict:
        """函数：处理与其名称对应的业务逻辑，并返回结构化结果。"""
        now = datetime.now(timezone.utc).isoformat()
        latency_ms = int((time.perf_counter() - started_at) * 1000) if started_at else None
        trace = {
            "trace_id": uuid.uuid4().hex,
            "created_at": now,
            "type": trace_type,
            "provider": provider,
            "model": model,
            "base_url": base_url,
            "repo_id": repo_id,
            "task_type": task_type,
            "tools": tools or [],
            "messages": messages or [],
            "request": request or {},
            "response": response or {},
            "token_usage": token_usage or (response or {}).get("usage", {}),
            "error": error,
            "status": "failed" if error else "ok",
            "latency_ms": latency_ms,
        }
        self._append(trace)
        return trace

    @staticmethod
    def usage_from_response(response: Any) -> dict:
        """Extract token usage from OpenAI-compatible SDK responses when available."""
        usage = getattr(response, "usage", None)
        if not usage:
            return {}
        if hasattr(usage, "model_dump"):
            return usage.model_dump()
        if isinstance(usage, dict):
            return usage
        return {
            "prompt_tokens": getattr(usage, "prompt_tokens", None),
            "completion_tokens": getattr(usage, "completion_tokens", None),
            "total_tokens": getattr(usage, "total_tokens", None),
        }

    def list_traces(self, limit: int = 50) -> list[dict]:
        """读取函数：在安全边界内读取文件、配置或已持久化的分析产物。"""
        path = self.trace_dir() / "traces.jsonl"
        if not path.exists():
            return []
        lines = path.read_text(encoding="utf-8").splitlines()
        traces = [json.loads(line) for line in lines[-limit:] if line.strip()]
        return list(reversed(traces))

    def _append(self, trace: dict) -> None:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        path = self.trace_dir() / "traces.jsonl"
        with path.open("a", encoding="utf-8") as file:
            file.write(json.dumps(trace, ensure_ascii=False) + "\n")
