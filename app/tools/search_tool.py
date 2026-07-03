"""工具门面模块：把服务层能力封装成智能体可调用的简单接口。"""

from pathlib import Path

from app.services.search_service import SearchService


class SearchTool:
    """SearchTool 类：封装与其名称对应的业务数据、状态或行为。"""
    def __init__(self) -> None:
        """初始化对象依赖和运行时状态。"""
        self.search_service = SearchService()

    def search_keyword(self, repo_path: Path, keyword: str) -> list[dict]:
        """搜索函数：在已过滤的仓库文本中查找关键字、符号或配置项。"""
        return self.search_service.search_keyword(repo_path, keyword)

    def find_file_by_name(self, repo_path: Path, name: str) -> list[dict]:
        """搜索函数：在已过滤的仓库文本中查找关键字、符号或配置项。"""
        return self.search_service.find_file_by_name(repo_path, name)

    def search_class_or_function(self, repo_path: Path, name: str) -> list[dict]:
        """搜索函数：在已过滤的仓库文本中查找关键字、符号或配置项。"""
        return self.search_service.search_class_or_function(repo_path, name)

    def search_config_key(self, repo_path: Path, key: str) -> list[dict]:
        """搜索函数：在已过滤的仓库文本中查找关键字、符号或配置项。"""
        return self.search_service.search_config_key(repo_path, key)
