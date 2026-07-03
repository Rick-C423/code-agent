from collections.abc import Generator
from pathlib import Path

from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine

from app.main import app
from app.storage.database import get_session


def make_sample_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "api-sample"
    (repo / "app" / "api").mkdir(parents=True)
    (repo / "README.md").write_text("# API Sample\n\nRun with uvicorn app.main:app --reload\n", encoding="utf-8")
    (repo / "requirements.txt").write_text("fastapi\nuvicorn\n", encoding="utf-8")
    (repo / "app" / "main.py").write_text(
        "from fastapi import FastAPI\n\n"
        "app = FastAPI()\n\n"
        "class Greeter:\n"
        "    def hello(self):\n"
        "        return 'world'\n",
        encoding="utf-8",
    )
    (repo / "app" / "api" / "repo_api.py").write_text(
        "from fastapi import APIRouter\n\n"
        "router = APIRouter()\n\n"
        "@router.get('/repos')\n"
        "def list_repos():\n"
        "    return []\n",
        encoding="utf-8",
    )
    return repo


def test_health_and_repo_list(tmp_path: Path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'api.db'}")
    SQLModel.metadata.create_all(engine)

    def override_session() -> Generator[Session, None, None]:
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = override_session
    try:
        client = TestClient(app)
        health = client.get("/health")
        assert health.status_code == 200
        assert health.json()["status"] == "ok"
        assert "python" in health.json()

        empty_repos = client.get("/repo")
        assert empty_repos.status_code == 200
        assert empty_repos.json() == []

        repo = make_sample_repo(tmp_path)
        analyzed = client.post("/repo/analyze", json={"local_path": str(repo)})
        assert analyzed.status_code == 200
        repo_id = analyzed.json()["repo_id"]

        repos = client.get("/repo")
        assert repos.status_code == 200
        assert repos.json()[0]["repo_id"] == repo_id

        code_map = client.get(f"/repo/{repo_id}/code-map")
        assert code_map.status_code == 200
        assert code_map.json()["summary"]["total_classes"] == 1

        symbols = client.get(f"/repo/{repo_id}/symbols")
        assert symbols.status_code == 200
        assert any(item["name"] == "Greeter" for item in symbols.json()["symbols"])

        file_summary = client.get(f"/repo/{repo_id}/files/app/main.py/summary")
        assert file_summary.status_code == 200
        assert file_summary.json()["file"]["module"] == "Entry"

        structure = client.get(f"/repo/{repo_id}/structure")
        assert structure.status_code == 200
        modules = {item["name"] for item in structure.json()["modules"]}
        assert "Entry" in modules
        assert "API" in modules
        assert any(edge["source"] == "Entry" and edge["target"] == "API" for edge in structure.json()["edges"])

        workflow = client.post("/repo/analyze-workflow", json={"local_path": str(repo)})
        assert workflow.status_code == 200
        assert workflow.json()["status"] == "completed"
        run_id = workflow.json()["run_id"]

        artifacts = client.get(f"/repo/{repo_id}/artifacts")
        assert artifacts.status_code == 200
        assert artifacts.json()["manifest"]["artifacts"]["code_map"] == "code_map.json"

        workflow_run = client.get(f"/repo/{repo_id}/workflow-runs/{run_id}")
        assert workflow_run.status_code == 200
        assert workflow_run.json()["workflow_run"]["status"] == "completed"

        config = client.get("/config")
        assert config.status_code == 200
        assert "llm_configured" not in config.json()
    finally:
        app.dependency_overrides.clear()
