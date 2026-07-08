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
from app.services.project_logic_service import ProjectLogicService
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


def test_scan_filters_generated_repo_cache_dirs(tmp_path: Path) -> None:
    repo = make_sample_repo(tmp_path)
    cached_repo_file = repo / "data" / "repos" / "other-repo" / "app.py"
    cached_repo_file.parent.mkdir(parents=True)
    cached_repo_file.write_text("def should_not_be_seen():\n    return True\n", encoding="utf-8")
    artifact_file = repo / "data" / "artifacts" / "repo-1" / "summary.py"
    artifact_file.parent.mkdir(parents=True)
    artifact_file.write_text("def artifact_symbol():\n    return True\n", encoding="utf-8")

    files = [path.relative_to(repo).as_posix() for path in ScanService().iter_files(repo)]
    tree_lines = "\n".join(ScanService().tree_lines(ScanService().build_tree(repo)))
    code_map = CodeMapService().build_code_map(repo)

    assert "data/repos/other-repo/app.py" not in files
    assert "data/artifacts/repo-1/summary.py" not in files
    assert "other-repo" not in tree_lines
    assert all(not item["path"].startswith("data/repos/") for item in code_map["files"])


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
    assert "FastAPI 路由模块" in summary["role"]
    assert summary["classes"][0]["name"] == "RepoController"
    assert summary["classes"][0]["methods"][0]["name"] == "analyze_repo"
    assert summary["functions"][0]["decorators"] == ["router.get"]


def test_code_map_describes_api_endpoint_capabilities(tmp_path: Path) -> None:
    repo = make_sample_repo(tmp_path)
    (repo / "app" / "api" / "repo_api.py").write_text(
        "from fastapi import APIRouter, Depends\n"
        "from sqlmodel import Session\n"
        "from app.schemas.repo_schema import CodeMapResponse, RepoAnalyzeWorkflowJobResponse\n"
        "from app.services.code_map_service import CodeMapService\n"
        "from app.services.job_service import JobService\n"
        "from app.storage.database import get_session\n\n"
        "router = APIRouter()\n\n"
        "@router.get('/{repo_id}/code-map', response_model=CodeMapResponse)\n"
        "def get_code_map(repo_id: str, session: Session = Depends(get_session)) -> CodeMapResponse:\n"
        "    code_map = CodeMapService().build_code_map(repo_id)\n"
        "    return CodeMapResponse(repo_id=repo_id, **code_map)\n\n"
        "@router.post('/analyze-workflow/jobs', response_model=RepoAnalyzeWorkflowJobResponse)\n"
        "def create_analyze_workflow_job(payload: dict):\n"
        "    job = JobService().create_analysis_job(payload)\n"
        "    return RepoAnalyzeWorkflowJobResponse(job_id=job.job_id)\n",
        encoding="utf-8",
    )

    summary = CodeMapService().summarize_file(repo, "app/api/repo_api.py")
    roles = {item["name"]: item["role"] for item in summary["functions"]}
    contracts = {item["name"]: item["io_contract"] for item in summary["functions"]}
    get_contract = contracts["get_code_map"]
    job_contract = contracts["create_analyze_workflow_job"]

    assert "读取或构建代码价值地图" in roles["get_code_map"]
    assert "创建异步分析任务" in roles["create_analyze_workflow_job"]
    assert get_contract["trigger"]["label"] == "GET /{repo_id}/code-map"
    assert get_contract["trigger"]["response_model"] == "CodeMapResponse"
    assert any(item["name"] == "repo_id" and item["source"] == "path" for item in get_contract["inputs"])
    assert any(item["name"] == "session" and item["source"] == "dependency" for item in get_contract["inputs"])
    assert any(item["type"] == "CodeMapResponse" and "files" in item["fields"] for item in get_contract["outputs"])
    assert "CodeMapService.build_code_map" in get_contract["calls"]
    assert get_contract["confidence"] == "high"
    assert get_contract["feature"]["domain"] == "代码地图"
    assert get_contract["feature"]["layer"] == "入口"
    assert job_contract["trigger"]["label"] == "POST /analyze-workflow/jobs"
    assert any(item["name"] == "payload" and item["source"] == "body" for item in job_contract["inputs"])
    assert "JobService.create_analysis_job" in job_contract["calls"]
    assert job_contract["feature"]["domain"] == "分析工作流"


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
    assert "示例" in docs_summary["role"]
    assert route_summary["module"] == "API"
    assert "FastAPI 路由模块" in route_summary["role"]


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
    assert "回归测试" in summary["role"]


def test_code_map_classifies_frontend_components(tmp_path: Path) -> None:
    repo = make_sample_repo(tmp_path)
    component_file = repo / "src" / "components" / "RepoPanel.tsx"
    component_file.parent.mkdir(parents=True)
    component_file.write_text(
        "import React from 'react'\n\n"
        "export function RepoPanel() {\n"
        "  const handleRefresh = () => true\n"
        "  return <button onClick={handleRefresh}>Refresh</button>\n"
        "}\n",
        encoding="utf-8",
    )

    summary = CodeMapService().summarize_file(repo, "src/components/RepoPanel.tsx")

    assert summary["module"] == "Frontend"
    assert "浏览器界面" in summary["value"]


def test_code_map_assigns_regex_methods_to_classes(tmp_path: Path) -> None:
    repo = make_sample_repo(tmp_path)
    service_file = repo / "src" / "services" / "RepoService.java"
    service_file.parent.mkdir(parents=True)
    service_file.write_text(
        "package demo;\n\n"
        "public class RepoService {\n"
        "  public String analyzeRepo(String url) {\n"
        "    return url;\n"
        "  }\n"
        "}\n",
        encoding="utf-8",
    )

    summary = CodeMapService().summarize_file(repo, "src/services/RepoService.java")

    assert summary["module"] == "Service"
    assert summary["classes"][0]["name"] == "RepoService"
    assert summary["classes"][0]["methods"][0]["name"] == "analyzeRepo"
    assert summary["functions"] == []


def test_code_map_handles_unclassified_source_as_other(tmp_path: Path) -> None:
    repo = make_sample_repo(tmp_path)
    utility_file = repo / "misc" / "tiny.js"
    utility_file.parent.mkdir(parents=True)
    utility_file.write_text("const answer = 42;\n", encoding="utf-8")

    summary = CodeMapService().summarize_file(repo, "misc/tiny.js")

    assert summary["module"] == "Other"
    assert summary["classification_confidence"] > 0


def test_project_logic_filters_generated_paths_from_cached_payload() -> None:
    payload = {
        "file_notes": [
            {"path": "app/main.py", "module": "Entry"},
            {"path": "data/repos/other/app.py", "module": "API"},
        ],
        "edges": [
            {"source": "app/main.py", "target": "data/repos/other/app.py", "reason": "bad"},
            {"source": "app/main.py", "target": "app/main.py", "reason": "ok"},
        ],
        "recommended_reading_order": ["app/main.py", "data/repos/other/app.py"],
        "runtime_steps": [{"step": "请求进入", "evidence": ["app/main.py", "data/repos/other/app.py"]}],
        "risks_or_unknowns": ["data/repos/other 是外部项目", "仍需确认动态调用"],
    }

    filtered = ProjectLogicService().exclude_generated_paths(payload)

    assert [note["path"] for note in filtered["file_notes"]] == ["app/main.py"]
    assert filtered["edges"] == [{"source": "app/main.py", "target": "app/main.py", "reason": "ok"}]
    assert filtered["recommended_reading_order"] == ["app/main.py"]
    assert filtered["runtime_steps"] == [{"step": "请求进入", "evidence": ["app/main.py"]}]
    assert filtered["risks_or_unknowns"] == ["仍需确认动态调用"]


def test_project_logic_adds_symbol_details_from_code_map(tmp_path: Path) -> None:
    repo = make_sample_repo(tmp_path)
    (repo / "app" / "api" / "repo_api.py").write_text(
        "from fastapi import APIRouter\n\n"
        "router = APIRouter()\n\n"
        "@router.get('/repos')\n"
        "def list_repos():\n"
        "    return []\n",
        encoding="utf-8",
    )
    code_map = CodeMapService().build_code_map(repo)
    logic = ProjectLogicService().build_project_logic("repo-1", repo, code_map, {"languages": ["Python"]})
    repo_note = next(note for note in logic["file_notes"] if note["path"] == "app/api/repo_api.py")

    assert repo_note["symbol_details"][0]["name"] == "list_repos"
    assert repo_note["symbol_details"][0]["kind"] == "function"
    assert "列出已分析仓库" in repo_note["symbol_details"][0]["role"]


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
