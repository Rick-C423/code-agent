"""服务层模块：承载仓库导入、扫描、检索、索引、报告和配置等核心业务。"""

from pathlib import Path

from app.core.config import get_settings
from app.core.exceptions import FileAccessError
from app.services.scan_service import IMPORTANT_FILE_NAMES, ScanService


class FileService:
    """FileService 类：封装与其名称对应的业务数据、状态或行为。"""
    def __init__(self) -> None:
        """初始化对象依赖和运行时状态。"""
        self.settings = get_settings()
        self.scan_service = ScanService()

    def resolve_inside_repo(self, repo_path: Path, relative_path: str) -> Path:
        """函数：处理与其名称对应的业务逻辑，并返回结构化结果。"""
        base = repo_path.resolve()
        target = (base / relative_path).resolve()
        if base != target and base not in target.parents:
            raise FileAccessError("Requested file is outside the repository.")
        return target

    def safe_read_file(self, repo_path: Path, relative_path: str, max_chars: int = 20_000) -> str:
        """函数：处理与其名称对应的业务逻辑，并返回结构化结果。"""
        target = self.resolve_inside_repo(repo_path, relative_path)
        if not target.exists() or not target.is_file():
            raise FileAccessError(f"File not found: {relative_path}", status_code=404)
        if target.stat().st_size > self.settings.max_file_size_bytes:
            raise FileAccessError(f"File is larger than limit: {relative_path}")
        if not self.scan_service.is_probably_text(target):
            raise FileAccessError(f"File does not look like a supported text file: {relative_path}")
        try:
            return target.read_text(encoding="utf-8", errors="replace")[:max_chars]
        except OSError as exc:
            raise FileAccessError(str(exc)) from exc

    def read_important_files(self, repo_path: Path, max_files: int = 20) -> list[dict]:
        """读取函数：在安全边界内读取文件、配置或已持久化的分析产物。"""
        files = []
        for path in self.scan_service.iter_files(repo_path):
            if path.name.lower() in IMPORTANT_FILE_NAMES:
                rel = path.relative_to(repo_path).as_posix()
                files.append({"path": rel, "content": self.safe_read_file(repo_path, rel, max_chars=8_000)})
            if len(files) >= max_files:
                break
        return files

    def read_readme(self, repo_path: Path) -> dict | None:
        """读取函数：在安全边界内读取文件、配置或已持久化的分析产物。"""
        for candidate in repo_path.iterdir():
            if candidate.is_file() and candidate.name.lower().startswith("readme"):
                rel = candidate.relative_to(repo_path).as_posix()
                return {"path": rel, "content": self.safe_read_file(repo_path, rel, max_chars=12_000)}
        return None
