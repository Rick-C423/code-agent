"""HTTP API 层模块：将前端和外部调用转换为服务层操作，并返回结构化响应。"""

from fastapi import APIRouter

from app.services.llm_trace_service import LLMTraceService

router = APIRouter(prefix="/traces", tags=["traces"])


@router.get("/llm")
def list_llm_traces(limit: int = 50) -> dict:
    """API 处理函数：接收请求参数，调用服务层，并组装 HTTP 响应。"""
    return {"traces": LLMTraceService().list_traces(limit=limit)}
