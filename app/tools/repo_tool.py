"""工具门面模块：把服务层能力封装成智能体可调用的简单接口。"""

import json
from pathlib import Path

from sqlmodel import Session

from app.services.repo_service import RepoService
from app.services.scan_service import ScanService


class RepoTool:
    """RepoTool 类：封装与其名称对应的业务数据、状态或行为。"""
    def __init__(self, session: Session) -> None:
        """初始化对象依赖和运行时状态。"""
        self.repo_service = RepoService(session)
        self.scan_service = ScanService()

    def analyze_repo(self, repo_url: str | None = None, local_path: str | None = None) -> dict:
        """函数：处理与其名称对应的业务逻辑，并返回结构化结果。"""
        record = self.repo_service.analyze(repo_url=repo_url, local_path=local_path)
        tree = json.loads(record.tree_json)
        return {
            "repo_id": record.repo_id,
            "name": record.name,
            "source": record.source,
            "path": record.path,
            "tree_summary": self.scan_service.tree_lines(tree, limit=40),
            "tech_stack": json.loads(record.tech_stack_json),
        }

    def get_repo_tree(self, repo_id: str) -> dict:
        """读取函数：在安全边界内读取文件、配置或已持久化的分析产物。"""
        record = self.repo_service.get_record(repo_id)
        return json.loads(record.tree_json)

    def get_repo_path(self, repo_id: str) -> Path:
        """读取函数：在安全边界内读取文件、配置或已持久化的分析产物。"""
        return self.repo_service.get_repo_path(repo_id)
