"""服务层模块：承载仓库导入、扫描、检索、索引、报告和配置等核心业务。"""

import json
from collections import defaultdict
from pathlib import Path

from app.services.code_map_service import CodeMapService
from app.services.scan_service import ScanService
from app.storage.models import RepoRecord


MODULE_DESCRIPTIONS = {
    "Entry": "Application entrypoint and route/static registration",
    "API": "HTTP interface layer exposed through FastAPI routers",
    "Frontend": "Browser application screens, components, hooks, and client state",
    "Static": "Browser demo UI and client-side interaction",
    "Service": "Business logic and repository analysis implementation",
    "Agent": "LangGraph planning, routing, tool execution, and answering flow",
    "Tool": "Adapters that expose services as Agent or MCP tools",
    "Schema": "Pydantic request and response contracts",
    "Storage": "SQLite models and database session lifecycle",
    "Core": "Configuration, logging, and shared exceptions",
    "MCP": "FastMCP server and MCP tool registration",
    "Example": "Documentation, tutorial, sample, or generated demonstration code",
    "Test": "Regression tests for service and API behavior",
    "Other": "Supporting source files outside recognized layers",
}

DEFAULT_EDGES = [
    ("Entry", "API", "FastAPI entrypoint includes HTTP routers"),
    ("Entry", "Frontend", "Entrypoints bootstrap browser-facing application screens"),
    ("Entry", "Static", "FastAPI serves the browser demo"),
    ("Frontend", "API", "Frontend screens call HTTP routes for repository data"),
    ("API", "Service", "API handlers delegate repository analysis work"),
    ("API", "Schema", "API request and response payloads use schemas"),
    ("Service", "Storage", "Services read and update SQLite records"),
    ("Service", "Core", "Services use settings and application exceptions"),
    ("Service", "Agent", "Repository evidence is consumed by the agent flow"),
    ("Agent", "Tool", "Agent nodes call tool adapters and services"),
    ("Tool", "Service", "Tools wrap service layer behavior"),
    ("MCP", "Tool", "MCP tools expose repository capabilities externally"),
    ("Test", "API", "API tests verify public behavior"),
    ("Test", "Service", "Service tests verify analysis behavior"),
]


class StructureService:
    """StructureService 类：封装与其名称对应的业务数据、状态或行为。"""
    def __init__(self) -> None:
        """初始化对象依赖和运行时状态。"""
        self.scan_service = ScanService()
        self.code_map_service = CodeMapService()

    def build_structure(self, record: RepoRecord) -> dict:
        """构建函数：把原始输入转换为后续可复用的结构、图或索引。"""
        repo_path = Path(record.path)
        tree = json.loads(record.tree_json or "{}") or self.scan_service.build_tree(repo_path)
        core_dirs = self.scan_service.core_directories(repo_path)
        architecture = self.scan_service.detect_architecture(repo_path)
        code_map = self.code_map_service.build_code_map(repo_path, top_files=0)
        modules = self._build_modules(code_map["files"])
        module_names = {item["name"] for item in modules}
        edges = [
            {"source": source, "target": target, "reason": reason}
            for source, target, reason in DEFAULT_EDGES
            if source in module_names and target in module_names
        ]
        return {
            "repo_id": record.repo_id,
            "tree": tree,
            "core_directories": core_dirs,
            "architecture_patterns": architecture,
            "modules": modules,
            "edges": edges,
        }

    def _build_modules(self, files: list[dict]) -> list[dict]:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        grouped: dict[str, list[dict]] = defaultdict(list)
        for file_summary in files:
            grouped[file_summary["module"]].append(file_summary)

        order = [
            "Entry",
            "API",
            "Frontend",
            "Static",
            "Service",
            "Agent",
            "Tool",
            "Schema",
            "Storage",
            "Core",
            "MCP",
            "Example",
            "Test",
            "Other",
        ]
        modules = []
        for module in order:
            module_files = grouped.get(module, [])
            if not module_files:
                continue
            function_count = sum(
                len(item["functions"]) + sum(len(cls.get("methods", [])) for cls in item["classes"])
                for item in module_files
            )
            modules.append(
                {
                    "name": module,
                    "description": MODULE_DESCRIPTIONS.get(module, "Project module"),
                    "file_count": len(module_files),
                    "class_count": sum(len(item["classes"]) for item in module_files),
                    "function_count": function_count,
                    "files": [
                        {
                            "path": item["path"],
                            "role": item["role"],
                            "value": item["value"],
                            "symbol_count": item["symbol_count"],
                        }
                        for item in module_files[:30]
                    ],
                }
            )
        return modules
