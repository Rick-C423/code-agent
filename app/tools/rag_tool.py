"""工具门面模块：把服务层能力封装成智能体可调用的简单接口。"""

from pathlib import Path

from app.services.index_service import IndexService


class RagTool:
    """RagTool 类：封装与其名称对应的业务数据、状态或行为。"""
    def __init__(self) -> None:
        """初始化对象依赖和运行时状态。"""
        self.index_service = IndexService()

    def build_repo_index(self, repo_id: str, repo_path: Path) -> dict:
        """构建函数：把原始输入转换为后续可复用的结构、图或索引。"""
        return self.index_service.build_repo_index(repo_id, repo_path)

    def retrieve_context(self, repo_id: str, repo_path: Path, question: str) -> list[dict]:
        """搜索函数：在已过滤的仓库文本中查找关键字、符号或配置项。"""
        return self.index_service.retrieve_context(repo_id, repo_path, question)
