"""核心支撑模块：提供全局配置、日志和统一异常定义。"""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """应用配置对象：集中管理目录、数据库、文件限制和 OpenAI 兼容模型配置。"""
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    llm_api_key: str | None = Field(default=None, alias="LLM_API_KEY")
    llm_base_url: str = Field(default="https://api.openai.com/v1", alias="LLM_BASE_URL")
    llm_model: str = Field(default="gpt-4o-mini", alias="LLM_MODEL")

    embedding_api_key: str | None = Field(default=None, alias="EMBEDDING_API_KEY")
    embedding_base_url: str = Field(default="https://api.openai.com/v1", alias="EMBEDDING_BASE_URL")
    embedding_model: str = Field(default="text-embedding-3-small", alias="EMBEDDING_MODEL")

    repo_base_dir: Path = Field(default=Path("data/repos"), alias="REPO_BASE_DIR")
    vector_base_dir: Path = Field(default=Path("data/indexes"), alias="VECTOR_BASE_DIR")
    report_base_dir: Path = Field(default=Path("data/reports"), alias="REPORT_BASE_DIR")
    artifact_base_dir: Path = Field(default=Path("data/artifacts"), alias="ARTIFACT_BASE_DIR")
    database_url: str = Field(default="sqlite:///data/app.db", alias="DATABASE_URL")
    max_file_size_bytes: int = Field(default=1_048_576, alias="MAX_FILE_SIZE_BYTES")

    def ensure_dirs(self) -> None:
        """函数：处理与其名称对应的业务逻辑，并返回结构化结果。"""
        self.repo_base_dir.mkdir(parents=True, exist_ok=True)
        self.vector_base_dir.mkdir(parents=True, exist_ok=True)
        self.report_base_dir.mkdir(parents=True, exist_ok=True)
        self.artifact_base_dir.mkdir(parents=True, exist_ok=True)
        if self.database_url.startswith("sqlite:///"):
            Path(self.database_url.removeprefix("sqlite:///")).parent.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    """返回缓存后的应用配置对象。"""
    settings = Settings()
    settings.ensure_dirs()
    return settings
