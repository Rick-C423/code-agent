"""HTTP API 层模块：将前端和外部调用转换为服务层操作，并返回结构化响应。"""

from fastapi import APIRouter, Depends
from sqlmodel import Session

from app.schemas.report_schema import ReportRequest, ReportResponse
from app.services.report_service import ReportService
from app.services.repo_service import RepoService
from app.storage.database import get_session

router = APIRouter(prefix="/report", tags=["report"])


@router.post("/generate", response_model=ReportResponse)
def generate_report(payload: ReportRequest, session: Session = Depends(get_session)) -> ReportResponse:
    """API 处理函数：接收请求参数，调用服务层，并组装 HTTP 响应。"""
    record = RepoService(session).get_record(payload.repo_id)
    report = ReportService(session).generate_full_report(record)
    return ReportResponse(repo_id=report.repo_id, report_path=report.report_path, content=report.content)
