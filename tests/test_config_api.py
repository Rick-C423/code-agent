from pathlib import Path

from app.core.config import get_settings
from app.services.config_file_service import ConfigFileService


def test_config_file_service_updates_env_and_reload(tmp_path: Path) -> None:
    env_path = tmp_path / ".env"
    env_path.write_text(
        "LLM_API_KEY=\n"
        "LLM_BASE_URL=https://api.openai.com/v1\n"
        "LLM_MODEL=gpt-4o-mini\n"
        "EMBEDDING_API_KEY=\n"
        "EMBEDDING_BASE_URL=https://api.openai.com/v1\n"
        "EMBEDDING_MODEL=text-embedding-3-small\n"
        "REPO_BASE_DIR=data/repos\n"
        "VECTOR_BASE_DIR=data/indexes\n"
        "REPORT_BASE_DIR=data/reports\n"
        "ARTIFACT_BASE_DIR=data/artifacts\n"
        "DATABASE_URL=sqlite:///data/app.db\n"
        "MAX_FILE_SIZE_BYTES=1048576\n",
        encoding="utf-8",
    )
    service = ConfigFileService(env_path=env_path)
    from app.schemas.config_schema import RuntimeConfigUpdate

    service.update_runtime_config(
        RuntimeConfigUpdate(
            llm_api_key="test-key",
            llm_base_url="https://example.com/v1",
            llm_model="demo-model",
        )
    )
    text = env_path.read_text(encoding="utf-8")
    assert "LLM_API_KEY=test-key" in text
    assert "LLM_BASE_URL=https://example.com/v1" in text

    get_settings.cache_clear()


def test_config_validation_reports_missing_keys(tmp_path: Path) -> None:
    env_path = tmp_path / ".env"
    env_path.write_text(
        "LLM_API_KEY=\n"
        "LLM_BASE_URL=https://api.openai.com/v1\n"
        "LLM_MODEL=gpt-4o-mini\n"
        "EMBEDDING_API_KEY=\n"
        "EMBEDDING_BASE_URL=https://api.openai.com/v1\n"
        "EMBEDDING_MODEL=text-embedding-3-small\n"
        "REPO_BASE_DIR=data/repos\n"
        "VECTOR_BASE_DIR=data/indexes\n"
        "REPORT_BASE_DIR=data/reports\n"
        "ARTIFACT_BASE_DIR=data/artifacts\n"
        "DATABASE_URL=sqlite:///data/app.db\n"
        "MAX_FILE_SIZE_BYTES=1048576\n",
        encoding="utf-8",
    )
    service = ConfigFileService(env_path=env_path)
    from app.schemas.config_schema import RuntimeConfigValidateRequest

    result = service.validate_runtime_config(
        RuntimeConfigValidateRequest(llm_api_key="", embedding_api_key="")
    )
    assert result.status == "failed"
    assert result.llm.status == "missing"
    assert result.embedding.status == "missing"
