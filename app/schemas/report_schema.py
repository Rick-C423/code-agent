"""Schema 模块：定义 API 请求、响应和中间结果的 Pydantic 数据结构。"""

from pydantic import BaseModel


class ReportRequest(BaseModel):
    """ReportRequest 数据模型：用于 API 边界或分析结果中传递结构化数据。"""
    repo_id: str


class ReportResponse(BaseModel):
    """ReportResponse 数据模型：用于 API 边界或分析结果中传递结构化数据。"""
    repo_id: str
    report_path: str
    content: str
