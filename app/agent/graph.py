"""LangGraph 智能体模块：组织规划、路由、工具执行、反思和回答流程。"""

from langgraph.graph import END, StateGraph
from sqlmodel import Session

from app.agent.nodes import AgentNodes
from app.agent.state import AgentState


def build_graph(session: Session):
    """构建 LangGraph 状态图，并按规划、路由、工具、反思、回答的顺序连接节点。"""
    nodes = AgentNodes(session)
    graph = StateGraph(AgentState)
    graph.add_node("planner", nodes.planner_node)
    graph.add_node("router", nodes.router_node)
    graph.add_node("tool_executor", nodes.tool_executor_node)
    graph.add_node("reflector", nodes.reflector_node)
    graph.add_node("answer_generator", nodes.answer_node)
    graph.set_entry_point("planner")
    graph.add_edge("planner", "router")
    graph.add_edge("router", "tool_executor")
    graph.add_edge("tool_executor", "reflector")
    graph.add_edge("reflector", "answer_generator")
    graph.add_edge("answer_generator", END)
    return graph.compile()
