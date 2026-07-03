"""Schema 模块：定义 API 请求、响应和中间结果的 Pydantic 数据结构。"""

from pydantic import BaseModel, Field


class RuntimeConfigResponse(BaseModel):
    """RuntimeConfigResponse 数据模型：用于 API 边界或分析结果中传递结构化数据。"""
    llm_api_key_set: bool
    llm_api_key_preview: str = ""
    llm_base_url: str
    llm_model: str
    embedding_api_key_set: bool
    embedding_api_key_preview: str = ""
    embedding_base_url: str
    embedding_model: str
    repo_base_dir: str
    vector_base_dir: str
    report_base_dir: str
    artifact_base_dir: str
    database_url: str
    max_file_size_bytes: int


class RuntimeConfigUpdate(BaseModel):
    """RuntimeConfigUpdate 数据模型：用于 API 边界或分析结果中传递结构化数据。"""
    llm_api_key: str | None = Field(default=None)
    llm_base_url: str | None = Field(default=None)
    llm_model: str | None = Field(default=None)
    embedding_api_key: str | None = Field(default=None)
    embedding_base_url: str | None = Field(default=None)
    embedding_model: str | None = Field(default=None)
    repo_base_dir: str | None = Field(default=None)
    vector_base_dir: str | None = Field(default=None)
    report_base_dir: str | None = Field(default=None)
    artifact_base_dir: str | None = Field(default=None)
    database_url: str | None = Field(default=None)
    max_file_size_bytes: int | None = Field(default=None, ge=1)


class RuntimeConfigUpdateResponse(BaseModel):
    """RuntimeConfigUpdateResponse 数据模型：用于 API 边界或分析结果中传递结构化数据。"""
    status: str
    config: RuntimeConfigResponse


class RuntimeConfigValidateRequest(RuntimeConfigUpdate):
    """RuntimeConfigValidateRequest 数据模型：用于 API 边界或分析结果中传递结构化数据。"""
    validate_llm: bool = True
    validate_embedding: bool = True


class ProviderValidationResult(BaseModel):
    """ProviderValidationResult 数据模型：用于 API 边界或分析结果中传递结构化数据。"""
    name: str
    status: str
    message: str
    latency_ms: int | None = None
    model: str = ""
    base_url: str = ""


class RuntimeConfigValidateResponse(BaseModel):
    """RuntimeConfigValidateResponse 数据模型：用于 API 边界或分析结果中传递结构化数据。"""
    status: str
    llm: ProviderValidationResult
    embedding: ProviderValidationResult
