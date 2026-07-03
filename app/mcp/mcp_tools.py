"""MCP 集成模块：把仓库分析能力注册为 FastMCP 工具。"""

import json

from sqlmodel import Session

from app.services.file_service import FileService
from app.services.index_service import IndexService
from app.services.report_service import ReportService
from app.services.repo_service import RepoService
from app.services.search_service import SearchService
from app.services.tech_detect_service import TechDetectService
from app.storage.database import engine


def analyze_repo(repo_url: str | None = None, local_path: str | None = None) -> dict:
    """函数：处理与其名称对应的业务逻辑，并返回结构化结果。"""
    with Session(engine) as session:
        record = RepoService(session).analyze(repo_url=repo_url, local_path=local_path)
        return {
            "repo_id": record.repo_id,
            "name": record.name,
            "path": record.path,
            "tech_stack": json.loads(record.tech_stack_json),
        }


def get_repo_tree(repo_id: str) -> dict:
    """读取函数：在安全边界内读取文件、配置或已持久化的分析产物。"""
    with Session(engine) as session:
        record = RepoService(session).get_record(repo_id)
        return json.loads(record.tree_json)


def read_file(repo_id: str, relative_path: str) -> dict:
    """读取函数：在安全边界内读取文件、配置或已持久化的分析产物。"""
    with Session(engine) as session:
        repo_path = RepoService(session).get_repo_path(repo_id)
        return {"path": relative_path, "content": FileService().safe_read_file(repo_path, relative_path)}


def search_code(repo_id: str, keyword: str) -> list[dict]:
    """搜索函数：在已过滤的仓库文本中查找关键字、符号或配置项。"""
    with Session(engine) as session:
        repo_path = RepoService(session).get_repo_path(repo_id)
        return SearchService().search_keyword(repo_path, keyword)


def retrieve_context(repo_id: str, question: str) -> list[dict]:
    """搜索函数：在已过滤的仓库文本中查找关键字、符号或配置项。"""
    with Session(engine) as session:
        repo_path = RepoService(session).get_repo_path(repo_id)
        return IndexService().retrieve_context(repo_id, repo_path, question)


def detect_tech_stack(repo_id: str) -> dict:
    """检测函数：根据文件名、依赖、源码和配置线索推断目标信息。"""
    with Session(engine) as session:
        repo_path = RepoService(session).get_repo_path(repo_id)
        return TechDetectService().detect(repo_path)


def generate_report(repo_id: str) -> dict:
    """函数：处理与其名称对应的业务逻辑，并返回结构化结果。"""
    with Session(engine) as session:
        record = RepoService(session).get_record(repo_id)
        report = ReportService(session).generate_full_report(record)
        return {"repo_id": report.repo_id, "report_path": report.report_path, "content": report.content}
