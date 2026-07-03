"""Schema 模块：定义 API 请求、响应和中间结果的 Pydantic 数据结构。"""

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    """ChatRequest 数据模型：用于 API 边界或分析结果中传递结构化数据。"""
    repo_id: str
    question: str = Field(min_length=1)


class ChatResponse(BaseModel):
    """ChatResponse 数据模型：用于 API 边界或分析结果中传递结构化数据。"""
    repo_id: str
    question: str
    answer: str
    tools: list[str]
    references: list[dict]
    task_type: str = ""
    llm_trace_ids: list[str] = Field(default_factory=list)
    workflow_debug: list[dict] = Field(default_factory=list)
