import json
from pathlib import Path

from sqlmodel import Session, SQLModel, create_engine

from app.core.config import get_settings
from app.core.exceptions import FileAccessError
from app.agent.graph import build_graph
from app.services.analysis_workflow_service import AnalysisWorkflowService
from app.services.artifact_service import ArtifactService
from app.services.code_map_service import CodeMapService
from app.services.job_service import JobService
from app.services.repo_service import RepoService
from app.services.scan_service import ScanService
from app.services.search_service import SearchService
from app.services.tech_detect_service import TechDetectService
from app.storage.models import RepoRecord


def make_sample_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "sample"
    (repo / "app" / "api").mkdir(parents=True)
    (repo / "node_modules").mkdir(parents=True)
    (repo / "README.md").write_text("# Sample\n\nRun with uvicorn app.main:app --reload\n", encoding="utf-8")
    (repo / "requirements.txt").write_text("fastapi\nuvicorn\nlanggraph\n", encoding="utf-8")
    (repo / "app" / "main.py").write_text(
        "from fastapi import FastAPI\n\napp = FastAPI()\n\ndef authenticate_user():\n    return True\n",
        encoding="utf-8",
    )
    (repo / "node_modules" / "ignored.js").write_text("secret", encoding="utf-8")
    return repo


def test_scan_filters_ignored_dirs(tmp_path: Path) -> None:
    repo = make_sample_repo(tmp_path)
    tree = ScanService().build_tree(repo)
    lines = "\n".join(ScanService().tree_lines(tree))
    assert "node_modules" not in lines
    assert "README.md" in lines


def test_detect_python_fastapi_stack(tmp_path: Path) -> None:
    repo = make_sample_repo(tmp_path)
    tech = TechDetectService().detect(repo)
    assert "Python" in tech["languages"]
    assert "FastAPI" in tech["backend_frameworks"]
    assert "LangGraph" in tech["middleware"]


def test_search_python_symbol(tmp_path: Path) -> None:
    repo = make_sample_repo(tmp_path)
    hits = SearchService().search_class_or_function(repo, "authenticate")
    assert hits
    assert hits[0]["path"] == "app/main.py"


def test_code_map_extracts_file_class_and_method_value(tmp_path: Path) -> None:
    repo = make_sample_repo(tmp_path)
    (repo / "app" / "api" / "repo_api.py").write_text(
        "from fastapi import APIRouter\n\n"
        "router = APIRouter()\n\n"
        "class RepoController:\n"
        "    \"\"\"Coordinates repository endpoints.\"\"\"\n"
        "    def analyze_repo(self, repo_url: str):\n"
        "        return repo_url\n\n"
        "@router.get('/health')\n"
        "def health():\n"
        "    return {'ok': True}\n",
        encoding="utf-8",
    )
    summary = CodeMapService().summarize_file(repo, "app/api/repo_api.py")
    assert summary["module"] == "API"
    assert "FastAPI" in summary["role"]
    assert summary["classes"][0]["name"] == "RepoController"
    assert summary["classes"][0]["methods"][0]["name"] == "analyze_repo"
    assert summary["functions"][0]["decorators"] == ["router.get"]


def test_code_map_classifies_docs_examples_separately_from_api(tmp_path: Path) -> None:
    repo = make_sample_repo(tmp_path)
    docs_file = repo / "docs_src" / "generate_clients" / "tutorial002_py310.py"
    docs_file.parent.mkdir(parents=True)
    docs_file.write_text(
        "from fastapi import FastAPI\n"
        "from pydantic import BaseModel\n\n"
        "app = FastAPI()\n\n"
        "class Item(BaseModel):\n"
        "    name: str\n\n"
        "@app.get('/items')\n"
        "def get_items():\n"
        "    return []\n",
        encoding="utf-8",
    )
    route_file = repo / "src" / "routes" / "items.py"
    route_file.parent.mkdir(parents=True)
    route_file.write_text(
        "from fastapi import APIRouter\n\n"
        "router = APIRouter()\n\n"
        "@router.get('/items')\n"
        "def list_items():\n"
        "    return []\n",
        encoding="utf-8",
    )

    docs_summary = CodeMapService().summarize_file(repo, "docs_src/generate_clients/tutorial002_py310.py")
    route_summary = CodeMapService().summarize_file(repo, "src/routes/items.py")

    assert docs_summary["module"] == "Example"
    assert "example" in docs_summary["role"].lower()
    assert route_summary["module"] == "API"
    assert "FastAPI" in route_summary["role"]


def test_code_map_keeps_fastapi_tests_as_test_module(tmp_path: Path) -> None:
    repo = make_sample_repo(tmp_path)
    test_file = repo / "docs_src" / "app_testing" / "test_main.py"
    test_file.parent.mkdir(parents=True)
    test_file.write_text(
        "from fastapi.testclient import TestClient\n\n"
        "def test_read_main():\n"
        "    assert True\n",
        encoding="utf-8",
    )

    summary = CodeMapService().summarize_file(repo, "docs_src/app_testing/test_main.py")

    assert summary["module"] == "Test"
    assert "Regression test" in summary["role"]


def test_code_map_builds_symbols(tmp_path: Path) -> None:
    repo = make_sample_repo(tmp_path)
    code_map = CodeMapService().build_code_map(repo)
    symbol_names = {item["name"] for item in code_map["symbols"]}
    assert "authenticate_user" in symbol_names
    assert code_map["summary"]["total_files"] >= 1


def test_repo_service_records_local_repo(tmp_path: Path) -> None:
    repo = make_sample_repo(tmp_path)
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        record = RepoService(session).analyze(local_path=str(repo))
        assert record.repo_id
        assert record.name == "sample"
        stored = session.get(RepoRecord, record.repo_id)
        assert stored is not None
        assert json.loads(stored.tech_stack_json)["backend_frameworks"] == ["FastAPI"]


def test_artifact_service_writes_and_blocks_traversal(tmp_path: Path, monkeypatch) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "artifact_base_dir", tmp_path / "artifacts")
    service = ArtifactService()
    path = service.write_json("repo-1", "manifest.json", {"ok": True})
    assert path.exists()
    assert service.read_json("repo-1", "manifest.json")["ok"] is True
    try:
        service.write_json("repo-1", "../bad.json", {"bad": True})
    except FileAccessError:
        pass
    else:
        raise AssertionError("Path traversal should be blocked")


def test_analysis_workflow_persists_artifacts(tmp_path: Path, monkeypatch) -> None:
    repo = make_sample_repo(tmp_path)
    settings = get_settings()
    monkeypatch.setattr(settings, "artifact_base_dir", tmp_path / "artifacts")
    monkeypatch.setattr(settings, "vector_base_dir", tmp_path / "indexes")
    engine = create_engine(f"sqlite:///{tmp_path / 'workflow.db'}")
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        result = AnalysisWorkflowService(session).run(local_path=str(repo))
        assert result["status"] == "completed"
        repo_id = result["repo_id"]
        artifact_dir = tmp_path / "artifacts" / repo_id
        assert (artifact_dir / "manifest.json").exists()
        assert (artifact_dir / "code_map.json").exists()
        assert (artifact_dir / "symbols.json").exists()
        assert (artifact_dir / "workflow_runs" / f"{result['run_id']}.json").exists()


def test_job_snapshot_includes_frontend_progress_summary() -> None:
    service = JobService()
    snapshot = service._enrich_snapshot(
        {
            "job_id": "job-1",
            "type": "analysis_workflow",
            "status": "running",
            "nodes": [
                {"name": "repo_prepare", "status": "completed", "duration_ms": 10, "detail": {}},
                {"name": "scan_tree", "status": "running", "duration_ms": 0, "detail": {}},
            ],
        }
    )

    assert snapshot["progress"]["completed"] == 1
    assert snapshot["progress"]["total"] >= 9
    assert snapshot["current_node"]["name"] == "scan_tree"
    assert snapshot["next_nodes"][0] == "detect_tech"
    assert snapshot["call_flow"][0]["title"] == "Repository preparation"


def test_agent_does_not_call_llm_without_effective_repo_evidence(tmp_path: Path, monkeypatch) -> None:
    empty_repo = tmp_path / "empty-repo"
    (empty_repo / ".git").mkdir(parents=True)
    settings = get_settings()
    monkeypatch.setattr(settings, "llm_api_key", "test-key")
    engine = create_engine(f"sqlite:///{tmp_path / 'agent.db'}")
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        record = RepoRecord(
            repo_id="empty-repo",
            name="empty-repo",
            source=str(empty_repo),
            path=str(empty_repo),
            analysis_status="completed",
            tech_stack_json=json.dumps(
                {
                    "languages": [],
                    "backend_frameworks": [],
                    "frontend_frameworks": [],
                    "databases": [],
                    "middleware": [],
                    "build_tools": [],
                    "deployment": [],
                    "evidence": [],
                }
            ),
            tree_json="{}",
        )
        session.add(record)
        session.commit()
        state = build_graph(session).invoke({"repo_id": "empty-repo", "question": "这个项目用了哪些技术栈？"})
        assert state["evidence_ready"] is False
        assert "不能回答" in state["final_answer"]
        assert "有效的仓库分析证据" in state["final_answer"]
