"""服务层模块：承载仓库导入、扫描、检索、索引、报告和配置等核心业务。"""

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.core.config import get_settings
from app.core.exceptions import FileAccessError, NotFoundError

SCHEMA_VERSION = 1


class ArtifactService:
    """ArtifactService 类：封装与其名称对应的业务数据、状态或行为。"""
    def __init__(self) -> None:
        """初始化对象依赖和运行时状态。"""
        self.settings = get_settings()

    def artifact_dir(self, repo_id: str) -> Path:
        """函数：处理与其名称对应的业务逻辑，并返回结构化结果。"""
        safe_repo_id = self._safe_segment(repo_id)
        return (self.settings.artifact_base_dir / safe_repo_id).resolve()

    def write_json(self, repo_id: str, relative_path: str, payload: dict) -> Path:
        """写入函数：将分析结果、配置或运行记录持久化到本地。"""
        target = self._safe_path(repo_id, relative_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return target

    def read_json(self, repo_id: str, relative_path: str) -> dict:
        """读取函数：在安全边界内读取文件、配置或已持久化的分析产物。"""
        target = self._safe_path(repo_id, relative_path)
        if not target.exists():
            raise NotFoundError(f"Artifact not found: {relative_path}")
        return json.loads(target.read_text(encoding="utf-8"))

    def exists(self, repo_id: str, relative_path: str) -> bool:
        """函数：处理与其名称对应的业务逻辑，并返回结构化结果。"""
        return self._safe_path(repo_id, relative_path).exists()

    def write_manifest(self, repo_id: str, run_id: str, artifacts: dict[str, str], summary: dict) -> dict:
        """写入函数：将分析结果、配置或运行记录持久化到本地。"""
        manifest = {
            "schema_version": SCHEMA_VERSION,
            "repo_id": repo_id,
            "run_id": run_id,
            "generated_at": self._now(),
            "artifact_dir": str(self.artifact_dir(repo_id)),
            "artifacts": artifacts,
            "summary": summary,
        }
        self.write_json(repo_id, "manifest.json", manifest)
        return manifest

    def artifact_info(self, repo_id: str, relative_path: str) -> dict:
        """函数：处理与其名称对应的业务逻辑，并返回结构化结果。"""
        path = self._safe_path(repo_id, relative_path)
        return {
            "path": relative_path,
            "absolute_path": str(path),
            "exists": path.exists(),
            "size_bytes": path.stat().st_size if path.exists() else 0,
        }

    def _safe_path(self, repo_id: str, relative_path: str) -> Path:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        base = self.artifact_dir(repo_id)
        target = (base / relative_path).resolve()
        if base != target and base not in target.parents:
            raise FileAccessError("Artifact path is outside the repository artifact directory.")
        return target

    def _safe_segment(self, value: str) -> str:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        safe = re.sub(r"[^a-zA-Z0-9_.-]+", "-", value).strip("-")
        if not safe:
            raise FileAccessError("Invalid artifact path segment.")
        return safe

    def _now(self) -> str:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        return datetime.now(timezone.utc).isoformat()
