"""HTTP API 层模块：将前端和外部调用转换为服务层操作，并返回结构化响应。"""

from fastapi import APIRouter

from app.schemas.config_schema import (
    RuntimeConfigResponse,
    RuntimeConfigUpdate,
    RuntimeConfigUpdateResponse,
    RuntimeConfigValidateRequest,
    RuntimeConfigValidateResponse,
)
from app.services.config_file_service import ConfigFileService
from app.services.workflow_config_service import WorkflowConfigService

router = APIRouter(prefix="/config", tags=["config"])


@router.get("", response_model=RuntimeConfigResponse)
def get_config() -> RuntimeConfigResponse:
    """API 处理函数：接收请求参数，调用服务层，并组装 HTTP 响应。"""
    return ConfigFileService().get_runtime_config()


@router.put("", response_model=RuntimeConfigUpdateResponse)
def update_config(payload: RuntimeConfigUpdate) -> RuntimeConfigUpdateResponse:
    """API 处理函数：接收请求参数，调用服务层，并组装 HTTP 响应。"""
    config = ConfigFileService().update_runtime_config(payload)
    return RuntimeConfigUpdateResponse(status="saved", config=config)


@router.post("/validate", response_model=RuntimeConfigValidateResponse)
def validate_config(payload: RuntimeConfigValidateRequest) -> RuntimeConfigValidateResponse:
    """API 处理函数：接收请求参数，调用服务层，并组装 HTTP 响应。"""
    return ConfigFileService().validate_runtime_config(payload)


@router.get("/workflow")
def get_workflow_config() -> dict:
    """读取当前可编辑的提示词、工具路由和禁用工具配置。"""
    return WorkflowConfigService().get_config()


@router.put("/workflow")
def update_workflow_config(payload: dict) -> dict:
    """保存界面编辑后的提示词、工具路由和禁用工具配置。"""
    return {"status": "saved", "config": WorkflowConfigService().update_config(payload)}
