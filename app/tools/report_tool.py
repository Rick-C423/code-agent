"""工具门面模块：把服务层能力封装成智能体可调用的简单接口。"""

from sqlmodel import Session

from app.services.report_service import ReportService
from app.storage.models import RepoRecord


class ReportTool:
    """ReportTool 类：封装与其名称对应的业务数据、状态或行为。"""
    def __init__(self, session: Session) -> None:
        """初始化对象依赖和运行时状态。"""
        self.report_service = ReportService(session)

    def generate_full_report(self, record: RepoRecord) -> dict:
        """函数：处理与其名称对应的业务逻辑，并返回结构化结果。"""
        report = self.report_service.generate_full_report(record)
        return {"repo_id": report.repo_id, "report_path": report.report_path, "content": report.content}
