"""HTTP API 层模块：将前端和外部调用转换为服务层操作，并返回结构化响应。"""

import json

from fastapi import APIRouter, Depends
from sqlmodel import Session

from app.schemas.repo_schema import (
    ArtifactManifestResponse,
    CodeMapResponse,
    FileSummaryResponse,
    RepoAnalyzeRequest,
    RepoAnalyzeResponse,
    RepoAnalyzeWorkflowRequest,
    RepoAnalyzeWorkflowResponse,
    RepoAnalyzeWorkflowJobResponse,
    RepoListItem,
    StructureResponse,
    RepoTreeResponse,
    SymbolsResponse,
    WorkflowRunResponse,
)
from app.services.analysis_workflow_service import AnalysisWorkflowService
from app.services.artifact_service import ArtifactService
from app.services.code_map_service import CodeMapService
from app.services.job_service import job_service
from app.services.project_logic_service import ProjectLogicService
from app.services.repo_service import RepoService
from app.services.scan_service import ScanService
from app.services.structure_service import StructureService
from app.storage.database import get_session

router = APIRouter(prefix="/repo", tags=["repo"])


@router.get("", response_model=list[RepoListItem])
def list_repos(session: Session = Depends(get_session)) -> list[RepoListItem]:
    """API 处理函数：接收请求参数，调用服务层，并组装 HTTP 响应。"""
    records = RepoService(session).list_records()
    return [
        RepoListItem(
            repo_id=record.repo_id,
            name=record.name,
            source=record.source,
            path=record.path,
            analyzed_at=record.analyzed_at.isoformat(),
        )
        for record in records
    ]


@router.post("/analyze", response_model=RepoAnalyzeResponse)
def analyze_repo(payload: RepoAnalyzeRequest, session: Session = Depends(get_session)) -> RepoAnalyzeResponse:
    """API 处理函数：接收请求参数，调用服务层，并组装 HTTP 响应。"""
    service = RepoService(session)
    scan_service = ScanService()
    record = service.analyze(repo_url=payload.repo_url, local_path=payload.local_path)
    tree = json.loads(record.tree_json)
    return RepoAnalyzeResponse(
        repo_id=record.repo_id,
        name=record.name,
        source=record.source,
        path=record.path,
        tree_summary=scan_service.tree_lines(tree, limit=60),
        tech_stack=json.loads(record.tech_stack_json),
    )


@router.post("/analyze-workflow", response_model=RepoAnalyzeWorkflowResponse)
def analyze_repo_workflow(
    payload: RepoAnalyzeWorkflowRequest,
    session: Session = Depends(get_session),
) -> RepoAnalyzeWorkflowResponse:
    """API 处理函数：接收请求参数，调用服务层，并组装 HTTP 响应。"""
    result = AnalysisWorkflowService(session).run(repo_url=payload.repo_url, local_path=payload.local_path)
    return RepoAnalyzeWorkflowResponse(**result)


@router.post("/analyze-workflow/jobs", response_model=RepoAnalyzeWorkflowJobResponse)
def create_analyze_workflow_job(payload: RepoAnalyzeWorkflowRequest) -> RepoAnalyzeWorkflowJobResponse:
    """API 处理函数：接收请求参数，调用服务层，并组装 HTTP 响应。"""
    job = job_service.create_analysis_job(repo_url=payload.repo_url, local_path=payload.local_path)
    return RepoAnalyzeWorkflowJobResponse(**job)


@router.get("/analyze-workflow/jobs/{job_id}", response_model=RepoAnalyzeWorkflowJobResponse)
def get_analyze_workflow_job(job_id: str) -> RepoAnalyzeWorkflowJobResponse:
    """API 处理函数：接收请求参数，调用服务层，并组装 HTTP 响应。"""
    from app.core.exceptions import NotFoundError

    job = job_service.get_job(job_id)
    if not job:
        raise NotFoundError(f"Job not found: {job_id}")
    return RepoAnalyzeWorkflowJobResponse(**job)


@router.get("/{repo_id}/tree", response_model=RepoTreeResponse)
def get_repo_tree(repo_id: str, session: Session = Depends(get_session)) -> RepoTreeResponse:
    """API 处理函数：接收请求参数，调用服务层，并组装 HTTP 响应。"""
    record = RepoService(session).get_record(repo_id)
    return RepoTreeResponse(repo_id=repo_id, tree=json.loads(record.tree_json))


@router.get("/{repo_id}/structure", response_model=StructureResponse)
def get_structure(repo_id: str, session: Session = Depends(get_session)) -> StructureResponse:
    """API 处理函数：接收请求参数，调用服务层，并组装 HTTP 响应。"""
    record = RepoService(session).get_record(repo_id)
    structure = StructureService().build_structure(record)
    return StructureResponse(**structure)


@router.get("/{repo_id}/code-map", response_model=CodeMapResponse)
def get_code_map(repo_id: str, session: Session = Depends(get_session)) -> CodeMapResponse:
    """API 处理函数：接收请求参数，调用服务层，并组装 HTTP 响应。"""
    artifacts = ArtifactService()
    code_map_service = CodeMapService()
    if artifacts.exists(repo_id, "code_map.json"):
        payload = artifacts.read_json(repo_id, "code_map.json")
        code_map = {
            "summary": payload["summary"],
            "top_files": payload["top_files"],
            "files": payload["files"],
            "symbols": payload["symbols"],
        }
    else:
        repo_path = RepoService(session).get_repo_path(repo_id)
        code_map = code_map_service.build_code_map(repo_path)
    code_map = code_map_service.localize_code_map(code_map)
    return CodeMapResponse(repo_id=repo_id, **code_map)


@router.get("/{repo_id}/project-logic")
def get_project_logic(repo_id: str, session: Session = Depends(get_session)) -> dict:
    """读取或生成项目运行逻辑档案。"""
    artifacts = ArtifactService()
    project_logic_service = ProjectLogicService()
    code_map_service = CodeMapService()
    if artifacts.exists(repo_id, "project_logic.json"):
        payload = artifacts.read_json(repo_id, "project_logic.json")
        if artifacts.exists(repo_id, "code_map.json"):
            code_map = code_map_service.localize_code_map(artifacts.read_json(repo_id, "code_map.json"))
            payload = project_logic_service.enrich_with_code_map(payload, code_map)
        return project_logic_service.exclude_generated_paths(payload)
    record = RepoService(session).get_record(repo_id)
    repo_path = RepoService(session).get_repo_path(repo_id)
    if artifacts.exists(repo_id, "code_map.json"):
        code_map = code_map_service.localize_code_map(artifacts.read_json(repo_id, "code_map.json"))
    else:
        code_map = code_map_service.build_code_map(repo_path)
    tech_stack = json.loads(record.tech_stack_json or "{}")
    payload = project_logic_service.build_project_logic(repo_id, repo_path, code_map, tech_stack)
    payload = project_logic_service.exclude_generated_paths(payload)
    artifacts.write_json(repo_id, "project_logic.json", payload)
    return payload


@router.get("/{repo_id}/symbols", response_model=SymbolsResponse)
def get_symbols(repo_id: str, session: Session = Depends(get_session)) -> SymbolsResponse:
    """API 处理函数：接收请求参数，调用服务层，并组装 HTTP 响应。"""
    artifacts = ArtifactService()
    if artifacts.exists(repo_id, "symbols.json"):
        symbols = artifacts.read_json(repo_id, "symbols.json")["symbols"]
    else:
        repo_path = RepoService(session).get_repo_path(repo_id)
        symbols = CodeMapService().symbols(repo_path)
    return SymbolsResponse(repo_id=repo_id, symbols=symbols)


@router.get("/{repo_id}/artifacts", response_model=ArtifactManifestResponse)
def get_artifacts(repo_id: str, session: Session = Depends(get_session)) -> ArtifactManifestResponse:
    """API 处理函数：接收请求参数，调用服务层，并组装 HTTP 响应。"""
    RepoService(session).get_record(repo_id)
    manifest = AnalysisWorkflowService(session).get_manifest(repo_id)
    return ArtifactManifestResponse(repo_id=repo_id, manifest=manifest)


@router.get("/{repo_id}/workflow-runs/{run_id}", response_model=WorkflowRunResponse)
def get_workflow_run(
    repo_id: str,
    run_id: str,
    session: Session = Depends(get_session),
) -> WorkflowRunResponse:
    """API 处理函数：接收请求参数，调用服务层，并组装 HTTP 响应。"""
    RepoService(session).get_record(repo_id)
    workflow_run = AnalysisWorkflowService(session).get_workflow_run(repo_id, run_id)
    return WorkflowRunResponse(repo_id=repo_id, run_id=run_id, workflow_run=workflow_run)


@router.get("/{repo_id}/files/{file_path:path}/summary", response_model=FileSummaryResponse)
def get_file_summary(
    repo_id: str,
    file_path: str,
    session: Session = Depends(get_session),
) -> FileSummaryResponse:
    """API 处理函数：接收请求参数，调用服务层，并组装 HTTP 响应。"""
    repo_path = RepoService(session).get_repo_path(repo_id)
    summary = CodeMapService().summarize_file(repo_path, file_path)
    return FileSummaryResponse(repo_id=repo_id, file=summary)
