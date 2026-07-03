"""MCP 集成模块：把仓库分析能力注册为 FastMCP 工具。"""

from fastmcp import FastMCP

from app.mcp import mcp_tools
from app.storage.database import init_db

mcp = FastMCP("AI Repository Copilot")


@mcp.tool
def repo_analyze_tool(repo_url: str | None = None, local_path: str | None = None) -> dict:
    """函数：处理与其名称对应的业务逻辑，并返回结构化结果。"""
    return mcp_tools.analyze_repo(repo_url=repo_url, local_path=local_path)


@mcp.tool
def repo_tree_tool(repo_id: str) -> dict:
    """函数：处理与其名称对应的业务逻辑，并返回结构化结果。"""
    return mcp_tools.get_repo_tree(repo_id)


@mcp.tool
def read_file_tool(repo_id: str, relative_path: str) -> dict:
    """读取函数：在安全边界内读取文件、配置或已持久化的分析产物。"""
    return mcp_tools.read_file(repo_id, relative_path)


@mcp.tool
def search_code_tool(repo_id: str, keyword: str) -> list[dict]:
    """搜索函数：在已过滤的仓库文本中查找关键字、符号或配置项。"""
    return mcp_tools.search_code(repo_id, keyword)


@mcp.tool
def rag_retrieve_tool(repo_id: str, question: str) -> list[dict]:
    """函数：处理与其名称对应的业务逻辑，并返回结构化结果。"""
    return mcp_tools.retrieve_context(repo_id, question)


@mcp.tool
def tech_stack_tool(repo_id: str) -> dict:
    """函数：处理与其名称对应的业务逻辑，并返回结构化结果。"""
    return mcp_tools.detect_tech_stack(repo_id)


@mcp.tool
def report_tool(repo_id: str) -> dict:
    """函数：处理与其名称对应的业务逻辑，并返回结构化结果。"""
    return mcp_tools.generate_report(repo_id)


if __name__ == "__main__":
    init_db()
    mcp.run()
