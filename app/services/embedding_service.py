"""服务层模块：承载仓库导入、扫描、检索、索引、报告和配置等核心业务。"""

import time

from openai import OpenAI

from app.core.config import get_settings
from app.core.exceptions import ConfigurationError
from app.services.llm_trace_service import LLMTraceService


class EmbeddingService:
    """EmbeddingService 类：封装与其名称对应的业务数据、状态或行为。"""
    def __init__(self) -> None:
        """初始化对象依赖和运行时状态。"""
        self.settings = get_settings()
        self.trace_service = LLMTraceService()

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """函数：处理与其名称对应的业务逻辑，并返回结构化结果。"""
        if not self.settings.embedding_api_key:
            raise ConfigurationError("EMBEDDING_API_KEY is required to build or query the RAG index.")
        client = OpenAI(api_key=self.settings.embedding_api_key, base_url=self.settings.embedding_base_url)
        started = time.perf_counter()
        try:
            response = client.embeddings.create(model=self.settings.embedding_model, input=texts)
            embeddings = [item.embedding for item in response.data]
            dimensions = len(embeddings[0]) if embeddings else 0
            self.trace_service.record(
                trace_type="embedding",
                provider="openai-compatible",
                model=self.settings.embedding_model,
                base_url=self.settings.embedding_base_url,
                request={"input_count": len(texts), "preview": texts[:2]},
                response={"embedding_count": len(embeddings), "dimensions": dimensions},
                token_usage=self.trace_service.usage_from_response(response),
                started_at=started,
            )
            return embeddings
        except Exception as exc:
            self.trace_service.record(
                trace_type="embedding",
                provider="openai-compatible",
                model=self.settings.embedding_model,
                base_url=self.settings.embedding_base_url,
                request={"input_count": len(texts), "preview": texts[:2]},
                error=str(exc),
                started_at=started,
            )
            raise
