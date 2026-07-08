"""服务层模块：承载仓库导入、扫描、检索、索引、报告和配置等核心业务。"""

from pathlib import Path
import time

from openai import OpenAI

from app.core.config import get_settings
from app.schemas.config_schema import (
    ProviderValidationResult,
    RuntimeConfigResponse,
    RuntimeConfigUpdate,
    RuntimeConfigValidateRequest,
    RuntimeConfigValidateResponse,
)
from app.services.llm_trace_service import LLMTraceService

ENV_KEYS = {
    "llm_api_key": "LLM_API_KEY",
    "llm_base_url": "LLM_BASE_URL",
    "llm_model": "LLM_MODEL",
    "embedding_api_key": "EMBEDDING_API_KEY",
    "embedding_base_url": "EMBEDDING_BASE_URL",
    "embedding_model": "EMBEDDING_MODEL",
    "repo_base_dir": "REPO_BASE_DIR",
    "vector_base_dir": "VECTOR_BASE_DIR",
    "report_base_dir": "REPORT_BASE_DIR",
    "artifact_base_dir": "ARTIFACT_BASE_DIR",
    "database_url": "DATABASE_URL",
    "max_file_size_bytes": "MAX_FILE_SIZE_BYTES",
}


class ConfigFileService:
    """ConfigFileService 类：封装与其名称对应的业务数据、状态或行为。"""
    def __init__(self, env_path: Path | None = None) -> None:
        """初始化对象依赖和运行时状态。"""
        self.env_path = env_path or Path(".env")
        self.env_example_path = Path(".env.example")
        self.trace_service = LLMTraceService()

    def get_runtime_config(self) -> RuntimeConfigResponse:
        """读取函数：在安全边界内读取文件、配置或已持久化的分析产物。"""
        settings = get_settings()
        return RuntimeConfigResponse(
            llm_api_key_set=bool(settings.llm_api_key),
            llm_api_key_preview=self._preview_secret(settings.llm_api_key),
            llm_base_url=settings.llm_base_url,
            llm_model=settings.llm_model,
            embedding_api_key_set=bool(settings.embedding_api_key),
            embedding_api_key_preview=self._preview_secret(settings.embedding_api_key),
            embedding_base_url=settings.embedding_base_url,
            embedding_model=settings.embedding_model,
            repo_base_dir=str(settings.repo_base_dir),
            vector_base_dir=str(settings.vector_base_dir),
            report_base_dir=str(settings.report_base_dir),
            artifact_base_dir=str(settings.artifact_base_dir),
            database_url=settings.database_url,
            max_file_size_bytes=settings.max_file_size_bytes,
        )

    def update_runtime_config(self, payload: RuntimeConfigUpdate) -> RuntimeConfigResponse:
        """写入函数：将分析结果、配置或运行记录持久化到本地。"""
        values = self._read_env()
        update_data = payload.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            env_key = ENV_KEYS[field]
            values[env_key] = "" if value is None else str(value)
        self._write_env(values)
        get_settings.cache_clear()
        settings = get_settings()
        settings.ensure_dirs()
        return self.get_runtime_config()

    def validate_runtime_config(self, payload: RuntimeConfigValidateRequest) -> RuntimeConfigValidateResponse:
        """检测函数：根据文件名、依赖、源码和配置线索推断目标信息。"""
        current = get_settings()
        llm_api_key = self._pick(payload.llm_api_key, current.llm_api_key)
        llm_base_url = self._pick(payload.llm_base_url, current.llm_base_url)
        llm_model = self._pick(payload.llm_model, current.llm_model)
        embedding_api_key = self._pick(payload.embedding_api_key, current.embedding_api_key)
        embedding_base_url = self._pick(payload.embedding_base_url, current.embedding_base_url)
        embedding_model = self._pick(payload.embedding_model, current.embedding_model)

        llm = (
            self._validate_llm(llm_api_key, llm_base_url, llm_model)
            if payload.validate_llm
            else ProviderValidationResult(name="llm", status="skipped", message="LLM validation skipped.")
        )
        embedding = (
            self._validate_embedding(embedding_api_key, embedding_base_url, embedding_model)
            if payload.validate_embedding
            else ProviderValidationResult(name="embedding", status="skipped", message="Embedding validation skipped.")
        )
        overall = "ok" if llm.status in {"ok", "skipped"} and embedding.status in {"ok", "skipped"} else "failed"
        return RuntimeConfigValidateResponse(status=overall, llm=llm, embedding=embedding)

    def _read_env(self) -> dict[str, str]:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        if not self.env_path.exists() and self.env_example_path.exists():
            self.env_path.write_text(self.env_example_path.read_text(encoding="utf-8"), encoding="utf-8")
        values: dict[str, str] = {}
        if not self.env_path.exists():
            return values
        for line in self.env_path.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip()
        for env_key in ENV_KEYS.values():
            values.setdefault(env_key, "")
        return values

    def _write_env(self, values: dict[str, str]) -> None:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        ordered_keys = list(ENV_KEYS.values())
        lines = [f"{key}={values.get(key, '')}" for key in ordered_keys]
        self.env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    def _preview_secret(self, value: str | None) -> str:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        if not value:
            return ""
        if len(value) <= 8:
            return "*" * len(value)
        return f"{value[:4]}...{value[-4:]}"

    def _pick(self, candidate, fallback):
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        return fallback if candidate is None else candidate

    def _validate_llm(self, api_key: str | None, base_url: str, model: str) -> ProviderValidationResult:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        if not api_key:
            return ProviderValidationResult(
                name="llm",
                status="missing",
                message="LLM_API_KEY is empty.",
                model=model,
                base_url=base_url,
            )
        started = time.perf_counter()
        try:
            client = OpenAI(api_key=api_key, base_url=base_url, timeout=15)
            messages = [{"role": "user", "content": "Reply with OK."}]
            response = client.chat.completions.create(
                model=model,
                messages=messages,
                max_tokens=8,
                temperature=0,
            )
            content = response.choices[0].message.content or ""
            self.trace_service.record(
                trace_type="config_validation",
                provider="openai-compatible",
                model=model,
                base_url=base_url,
                messages=messages,
                response={"content": content},
                token_usage=self.trace_service.usage_from_response(response),
                started_at=started,
            )
            return ProviderValidationResult(
                name="llm",
                status="ok",
                message=f"LLM responded: {content[:40]}",
                latency_ms=int((time.perf_counter() - started) * 1000),
                model=model,
                base_url=base_url,
            )
        except Exception as exc:
            self.trace_service.record(
                trace_type="config_validation",
                provider="openai-compatible",
                model=model,
                base_url=base_url,
                messages=[{"role": "user", "content": "Reply with OK."}],
                error=str(exc),
                started_at=started,
            )
            return ProviderValidationResult(
                name="llm",
                status="failed",
                message=str(exc),
                latency_ms=int((time.perf_counter() - started) * 1000),
                model=model,
                base_url=base_url,
            )

    def _validate_embedding(self, api_key: str | None, base_url: str, model: str) -> ProviderValidationResult:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        if not api_key:
            return ProviderValidationResult(
                name="embedding",
                status="missing",
                message="EMBEDDING_API_KEY is empty.",
                model=model,
                base_url=base_url,
            )
        started = time.perf_counter()
        try:
            client = OpenAI(api_key=api_key, base_url=base_url, timeout=15)
            response = client.embeddings.create(model=model, input="repository analysis")
            dimensions = len(response.data[0].embedding)
            self.trace_service.record(
                trace_type="embedding_validation",
                provider="openai-compatible",
                model=model,
                base_url=base_url,
                request={"input": "repository analysis"},
                response={"dimensions": dimensions},
                token_usage=self.trace_service.usage_from_response(response),
                started_at=started,
            )
            return ProviderValidationResult(
                name="embedding",
                status="ok",
                message=f"Embedding responded with {dimensions} dimensions.",
                latency_ms=int((time.perf_counter() - started) * 1000),
                model=model,
                base_url=base_url,
            )
        except Exception as exc:
            self.trace_service.record(
                trace_type="embedding_validation",
                provider="openai-compatible",
                model=model,
                base_url=base_url,
                request={"input": "repository analysis"},
                error=str(exc),
                started_at=started,
            )
            return ProviderValidationResult(
                name="embedding",
                status="failed",
                message=str(exc),
                latency_ms=int((time.perf_counter() - started) * 1000),
                model=model,
                base_url=base_url,
            )
