"""工具门面模块：把服务层能力封装成智能体可调用的简单接口。"""

from pathlib import Path

from app.services.file_service import FileService


class FileTool:
    """FileTool 类：封装与其名称对应的业务数据、状态或行为。"""
    def __init__(self) -> None:
        """初始化对象依赖和运行时状态。"""
        self.file_service = FileService()

    def read_file(self, repo_path: Path, relative_path: str) -> dict:
        """读取函数：在安全边界内读取文件、配置或已持久化的分析产物。"""
        return {"path": relative_path, "content": self.file_service.safe_read_file(repo_path, relative_path)}

    def read_readme(self, repo_path: Path) -> dict | None:
        """读取函数：在安全边界内读取文件、配置或已持久化的分析产物。"""
        return self.file_service.read_readme(repo_path)

    def read_config_files(self, repo_path: Path) -> list[dict]:
        """读取函数：在安全边界内读取文件、配置或已持久化的分析产物。"""
        return self.file_service.read_important_files(repo_path)
