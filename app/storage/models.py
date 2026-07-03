"""数据存储模块：定义数据库模型、连接初始化和会话管理。"""

from datetime import datetime, timezone

from sqlmodel import Field, SQLModel


def utc_now() -> datetime:
    """返回带 UTC 时区的当前时间，用作数据库默认时间戳。"""
    return datetime.now(timezone.utc)


class RepoRecord(SQLModel, table=True):
    """RepoRecord 类：封装与其名称对应的业务数据、状态或行为。"""
    repo_id: str = Field(primary_key=True, index=True)
    name: str
    source: str
    path: str
    created_at: datetime = Field(default_factory=utc_now)
    analyzed_at: datetime = Field(default_factory=utc_now)
    tech_stack_json: str = "{}"
    tree_json: str = "{}"
    artifact_dir: str = ""
    last_workflow_run_id: str = ""
    analysis_status: str = "not_started"
    index_status: str = "not_started"


class WorkflowRunRecord(SQLModel, table=True):
    """WorkflowRunRecord 类：封装与其名称对应的业务数据、状态或行为。"""
    run_id: str = Field(primary_key=True, index=True)
    repo_id: str = Field(index=True)
    status: str
    artifact_path: str
    started_at: datetime = Field(default_factory=utc_now)
    finished_at: datetime | None = None
    nodes_json: str = "[]"
    error: str = ""


class ChatHistory(SQLModel, table=True):
    """ChatHistory 类：封装与其名称对应的业务数据、状态或行为。"""
    id: int | None = Field(default=None, primary_key=True)
    repo_id: str = Field(index=True)
    question: str
    answer: str
    tools_json: str = "[]"
    references_json: str = "[]"
    created_at: datetime = Field(default_factory=utc_now)


class ReportRecord(SQLModel, table=True):
    """ReportRecord 类：封装与其名称对应的业务数据、状态或行为。"""
    id: int | None = Field(default=None, primary_key=True)
    repo_id: str = Field(index=True)
    report_path: str
    content: str
    created_at: datetime = Field(default_factory=utc_now)
