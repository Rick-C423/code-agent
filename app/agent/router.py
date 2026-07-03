"""LangGraph 智能体模块：组织规划、路由、工具执行、反思和回答流程。"""

from typing import Any

def classify_task(question: str) -> str:
    """根据用户问题中的关键词判断仓库问答的任务类型。"""
    q = question.lower()
    if any(token in q for token in ("报告", "report", "分析报告")):
        return "report"
    if any(
        token in q
        for token in ("技术栈", "用了什么技术", "tech stack", "technology", "framework", "依赖", "middleware")
    ):
        return "tech_stack"
    if any(token in q for token in ("启动", "运行", "start", "run", "install", "部署")):
        return "startup"
    if any(token in q for token in ("在哪", "哪里", "实现", "认证", "auth", "接口", "api", "配置", "config")):
        return "module_location"
    return "code_qa"


def route_tools(task_type: str, workflow_config: dict[str, Any] | None = None) -> list[str]:
    """根据任务类型选择后续需要执行的工具列表。"""
    routes = {
        "report": ["report"],
        "tech_stack": ["tech_stack", "config_files"],
        "startup": ["readme", "config_files", "search"],
        "module_location": ["search", "rag"],
        "code_qa": ["rag", "search"],
    }
    disabled_tools: set[str] = set()
    if workflow_config:
        configured_routes = workflow_config.get("task_routes")
        if isinstance(configured_routes, dict):
            routes.update(
                {
                    key: value
                    for key, value in configured_routes.items()
                    if isinstance(value, list) and all(isinstance(item, str) for item in value)
                }
            )
        disabled_tools = set(workflow_config.get("disabled_tools") or [])
    selected = routes.get(task_type, ["rag", "search"])
    return [tool for tool in selected if tool not in disabled_tools]
