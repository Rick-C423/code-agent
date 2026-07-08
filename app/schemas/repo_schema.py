"""Schema 模块：定义 API 请求、响应和中间结果的 Pydantic 数据结构。"""

from pydantic import BaseModel, Field, model_validator


class RepoListItem(BaseModel):
    """RepoListItem 数据模型：用于 API 边界或分析结果中传递结构化数据。"""
    repo_id: str
    name: str
    source: str
    path: str
    analyzed_at: str


class RepoAnalyzeRequest(BaseModel):
    """RepoAnalyzeRequest 数据模型：用于 API 边界或分析结果中传递结构化数据。"""
    repo_url: str | None = None
    local_path: str | None = None

    @model_validator(mode="after")
    def validate_source(self) -> "RepoAnalyzeRequest":
        """检测函数：根据文件名、依赖、源码和配置线索推断目标信息。"""
        if bool(self.repo_url) == bool(self.local_path):
            raise ValueError("Provide exactly one of repo_url or local_path.")
        return self


class RepoAnalyzeWorkflowRequest(RepoAnalyzeRequest):
    """RepoAnalyzeWorkflowRequest 数据模型：用于 API 边界或分析结果中传递结构化数据。"""
    pass


class RepoAnalyzeResponse(BaseModel):
    """RepoAnalyzeResponse 数据模型：用于 API 边界或分析结果中传递结构化数据。"""
    repo_id: str
    name: str
    source: str
    path: str
    tree_summary: list[str] = Field(default_factory=list)
    tech_stack: dict


class RepoAnalyzeWorkflowResponse(BaseModel):
    """RepoAnalyzeWorkflowResponse 数据模型：用于 API 边界或分析结果中传递结构化数据。"""
    repo_id: str
    run_id: str
    status: str
    artifact_manifest: dict
    nodes: list[dict] = Field(default_factory=list)


class RepoAnalyzeWorkflowJobResponse(BaseModel):
    """RepoAnalyzeWorkflowJobResponse 数据模型：用于 API 边界或分析结果中传递结构化数据。"""
    job_id: str
    type: str = "analysis_workflow"
    status: str
    repo_id: str = ""
    run_id: str = ""
    created_at: str = ""
    started_at: str = ""
    finished_at: str = ""
    progress: dict = Field(default_factory=dict)
    current_node: dict | None = None
    next_nodes: list[str] = Field(default_factory=list)
    call_flow: list[dict] = Field(default_factory=list)
    nodes: list[dict] = Field(default_factory=list)
    result: dict | None = None
    error: str = ""
    elapsed_ms: int = 0


class RepoTreeResponse(BaseModel):
    """RepoTreeResponse 数据模型：用于 API 边界或分析结果中传递结构化数据。"""
    repo_id: str
    tree: dict


class FunctionSummary(BaseModel):
    """FunctionSummary 数据模型：用于 API 边界或分析结果中传递结构化数据。"""
    name: str
    line: int
    args: list[str] = Field(default_factory=list)
    async_: bool = Field(default=False, alias="async")
    decorators: list[str] = Field(default_factory=list)
    returns: str = ""
    docstring: str = ""
    role: str = ""
    io_contract: dict = Field(default_factory=dict)


class ClassSummary(BaseModel):
    """ClassSummary 数据模型：用于 API 边界或分析结果中传递结构化数据。"""
    name: str
    line: int
    docstring: str = ""
    bases: list[str] = Field(default_factory=list)
    decorators: list[str] = Field(default_factory=list)
    methods: list[FunctionSummary] = Field(default_factory=list)
    role: str = ""


class FileSummary(BaseModel):
    """FileSummary 数据模型：用于 API 边界或分析结果中传递结构化数据。"""
    path: str
    name: str
    extension: str
    module: str
    classification_source: str = "rule"
    classification_confidence: float = 0.0
    classification_reason: str = ""
    role: str
    value: str
    imports: list[str] = Field(default_factory=list)
    classes: list[ClassSummary] = Field(default_factory=list)
    functions: list[FunctionSummary] = Field(default_factory=list)
    symbol_count: int
    line_count: int
    key_snippets: list[str] = Field(default_factory=list)


class SymbolSummary(BaseModel):
    """SymbolSummary 数据模型：用于 API 边界或分析结果中传递结构化数据。"""
    name: str
    kind: str
    path: str
    line: int
    module: str
    role: str


class CodeMapResponse(BaseModel):
    """CodeMapResponse 数据模型：用于 API 边界或分析结果中传递结构化数据。"""
    repo_id: str
    summary: dict
    top_files: list[FileSummary]
    files: list[FileSummary]
    symbols: list[SymbolSummary]


class FileSummaryResponse(BaseModel):
    """FileSummaryResponse 数据模型：用于 API 边界或分析结果中传递结构化数据。"""
    repo_id: str
    file: FileSummary


class SymbolsResponse(BaseModel):
    """SymbolsResponse 数据模型：用于 API 边界或分析结果中传递结构化数据。"""
    repo_id: str
    symbols: list[SymbolSummary]


class StructureModule(BaseModel):
    """StructureModule 数据模型：用于 API 边界或分析结果中传递结构化数据。"""
    name: str
    description: str
    file_count: int
    class_count: int
    function_count: int
    files: list[dict] = Field(default_factory=list)


class StructureEdge(BaseModel):
    """StructureEdge 数据模型：用于 API 边界或分析结果中传递结构化数据。"""
    source: str
    target: str
    reason: str


class StructureResponse(BaseModel):
    """StructureResponse 数据模型：用于 API 边界或分析结果中传递结构化数据。"""
    repo_id: str
    tree: dict
    core_directories: list[dict] = Field(default_factory=list)
    architecture_patterns: list[str] = Field(default_factory=list)
    modules: list[StructureModule] = Field(default_factory=list)
    edges: list[StructureEdge] = Field(default_factory=list)


class ArtifactManifestResponse(BaseModel):
    """ArtifactManifestResponse 数据模型：用于 API 边界或分析结果中传递结构化数据。"""
    repo_id: str
    manifest: dict


class WorkflowRunResponse(BaseModel):
    """WorkflowRunResponse 数据模型：用于 API 边界或分析结果中传递结构化数据。"""
    repo_id: str
    run_id: str
    workflow_run: dict
