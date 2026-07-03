"""应用入口模块：创建 FastAPI 应用，注册路由、静态资源、健康检查和统一异常处理。"""

import platform
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api import chat_api, config_api, repo_api, report_api, trace_api
from app.core.config import get_settings
from app.core.exceptions import AppError
from app.core.logger import configure_logging
from app.storage.database import init_db

configure_logging()
settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """应用生命周期钩子：启动时创建必要目录并初始化数据库。"""
    settings.ensure_dirs()
    init_db()
    yield


app = FastAPI(
    title="AI Repository Copilot",
    version="0.1.0",
    description="Repository analysis agent powered by FastAPI, LangGraph, RAG, and MCP.",
    lifespan=lifespan,
)


@app.middleware("http")
async def no_store_static_assets(request: Request, call_next):
    """为静态页面资源添加禁用缓存响应头，便于开发时立即看到前端更新。"""
    response = await call_next(request)
    path = request.url.path
    if path == "/" or path.endswith((".html", ".js", ".css")):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
    return response


@app.exception_handler(AppError)
async def app_error_handler(_: Request, exc: AppError) -> JSONResponse:
    """将应用内部的业务异常转换为统一 JSON 响应。"""
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})


@app.get("/health")
def health() -> dict:
    """返回服务健康状态、Python 版本、模型配置状态和关键目录。"""
    current_settings = get_settings()
    llm_configured = bool(current_settings.llm_api_key)
    embedding_configured = bool(current_settings.embedding_api_key)
    return {
        "status": "ok",
        "python": platform.python_version(),
        "mode": "ai_enhanced" if llm_configured or embedding_configured else "basic",
        "llm_configured": llm_configured,
        "embedding_configured": embedding_configured,
        "available_capabilities": [
            "repository clone/load",
            "directory scan",
            "technology detection",
            "code search",
            "file/class/method value map",
            "markdown report",
        ],
        "locked_capabilities": [
            capability
            for configured, capability in (
                (llm_configured, "LLM natural language synthesis"),
                (embedding_configured, "Embedding RAG retrieval"),
            )
            if not configured
        ],
        "repo_base_dir": str(current_settings.repo_base_dir),
        "vector_base_dir": str(current_settings.vector_base_dir),
        "report_base_dir": str(current_settings.report_base_dir),
        "artifact_base_dir": str(current_settings.artifact_base_dir),
        "database_url": current_settings.database_url,
    }


app.include_router(repo_api.router)
app.include_router(chat_api.router)
app.include_router(report_api.router)
app.include_router(config_api.router)
app.include_router(trace_api.router)

app.mount("/", StaticFiles(directory="app/static", html=True), name="static")
