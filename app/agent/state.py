"""LangGraph 智能体模块：组织规划、路由、工具执行、反思和回答流程。"""

from typing import TypedDict


class AgentState(TypedDict, total=False):
    """AgentState 类：封装与其名称对应的业务数据、状态或行为。"""
    repo_id: str
    question: str
    task_type: str
    selected_tools: list[str]
    tool_results: dict
    retrieved_context: list[dict]
    references: list[dict]
    evidence_ready: bool
    reflection: str
    final_answer: str
    workflow_debug: list[dict]
    llm_trace_ids: list[str]
