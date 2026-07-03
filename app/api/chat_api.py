"""HTTP API 层模块：将前端和外部调用转换为服务层操作，并返回结构化响应。"""

from fastapi import APIRouter, Depends
from sqlmodel import Session

from app.agent.graph import build_graph
from app.schemas.chat_schema import ChatRequest, ChatResponse
from app.storage.database import get_session

router = APIRouter(tags=["chat"])


@router.post("/chat", response_model=ChatResponse)
def chat(payload: ChatRequest, session: Session = Depends(get_session)) -> ChatResponse:
    """API 处理函数：接收请求参数，调用服务层，并组装 HTTP 响应。"""
    graph = build_graph(session)
    state = graph.invoke({"repo_id": payload.repo_id, "question": payload.question})
    return ChatResponse(
        repo_id=payload.repo_id,
        question=payload.question,
        answer=state["final_answer"],
        tools=state.get("selected_tools", []),
        references=state.get("references", []),
        task_type=state.get("task_type", ""),
        llm_trace_ids=state.get("llm_trace_ids", []),
        workflow_debug=state.get("workflow_debug", []),
    )
