"""数据存储模块：定义数据库模型、连接初始化和会话管理。"""

from collections.abc import Generator
from sqlalchemy import text

from sqlmodel import Session, SQLModel, create_engine

from app.core.config import get_settings

settings = get_settings()
engine = create_engine(settings.database_url, echo=False)


def init_db() -> None:
    """函数：处理与其名称对应的业务逻辑，并返回结构化结果。"""
    SQLModel.metadata.create_all(engine)
    _migrate_sqlite()


def _migrate_sqlite() -> None:
    """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
    if not settings.database_url.startswith("sqlite:///"):
        return
    with engine.begin() as connection:
        repo_columns = {
            row[1] for row in connection.execute(text("PRAGMA table_info(reporecord)")).fetchall()
        }
        migrations = {
            "artifact_dir": "ALTER TABLE reporecord ADD COLUMN artifact_dir VARCHAR DEFAULT ''",
            "last_workflow_run_id": "ALTER TABLE reporecord ADD COLUMN last_workflow_run_id VARCHAR DEFAULT ''",
            "analysis_status": "ALTER TABLE reporecord ADD COLUMN analysis_status VARCHAR DEFAULT 'not_started'",
            "index_status": "ALTER TABLE reporecord ADD COLUMN index_status VARCHAR DEFAULT 'not_started'",
        }
        for column, statement in migrations.items():
            if column not in repo_columns:
                connection.execute(text(statement))


def get_session() -> Generator[Session, None, None]:
    """读取函数：在安全边界内读取文件、配置或已持久化的分析产物。"""
    with Session(engine) as session:
        yield session
