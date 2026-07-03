"""服务层模块：承载仓库导入、扫描、检索、索引、报告和配置等核心业务。"""

import ast
import re
import json
import os
import time
from collections import Counter, defaultdict
from pathlib import Path

from openai import OpenAI

from app.core.config import get_settings
from app.services.file_service import FileService
from app.services.llm_trace_service import LLMTraceService
from app.services.scan_service import ScanService

SOURCE_EXTENSIONS = {".py", ".js", ".jsx", ".ts", ".tsx", ".java"}
MAX_FILES = 220
MAX_SYMBOLS_PER_FILE = 80
MODULE_CHOICES = {
    "Entry",
    "API",
    "Service",
    "Agent",
    "Tool",
    "Schema",
    "Storage",
    "Core",
    "MCP",
    "Static",
    "Example",
    "Test",
    "Other",
}


class CodeMapService:
    """代码地图服务：扫描源码并提取文件价值、类、函数、方法和符号索引。"""
    def __init__(self) -> None:
        """初始化对象依赖和运行时状态。"""
        self.settings = get_settings()
        self.scan_service = ScanService()
        self.file_service = FileService()
        self.trace_service = LLMTraceService()

    def build_code_map(self, repo_path: Path, top_files: int = 20) -> dict:
        """构建函数：把原始输入转换为后续可复用的结构、图或索引。"""
        files = [path for path in self.scan_service.iter_files(repo_path) if path.suffix.lower() in SOURCE_EXTENSIONS]
        summaries = [self.summarize_file(repo_path, path.relative_to(repo_path).as_posix()) for path in files[:MAX_FILES]]
        summaries = self._llm_refine_classifications(summaries)
        summaries = sorted(summaries, key=self._importance_score, reverse=True)
        modules = Counter(item["module"] for item in summaries)
        symbols = self.symbols_from_summaries(summaries)
        return {
            "summary": {
                "total_files": len(summaries),
                "total_classes": sum(len(item["classes"]) for item in summaries),
                "total_functions": sum(
                    len(item["functions"]) + sum(len(cls.get("methods", [])) for cls in item["classes"])
                    for item in summaries
                ),
                "modules": dict(sorted(modules.items())),
                "mode": "static",
                "explanation": "基础分析模式：文件/类/方法说明来自 AST、命名规则、目录分层和装饰器识别。",
            },
            "top_files": summaries[:top_files],
            "files": summaries,
            "symbols": symbols,
        }

    def summarize_file(self, repo_path: Path, relative_path: str) -> dict:
        """渲染函数：把结构化数据转换为前端或 Markdown 可展示的内容。"""
        path = self.file_service.resolve_inside_repo(repo_path, relative_path)
        rel = path.relative_to(repo_path).as_posix()
        text = self.file_service.safe_read_file(repo_path, rel, max_chars=160_000)
        imports: list[str] = []
        classes: list[dict] = []
        functions: list[dict] = []

        if path.suffix.lower() == ".py":
            imports, classes, functions = self._parse_python(text)
        else:
            classes, functions = self._parse_regex(text)

        module = self._infer_module(rel, classes, functions, imports)
        file_role = self._infer_file_role(rel, module, classes, functions, imports)
        value = self._infer_file_value(rel, module, classes, functions)
        return {
            "path": rel,
            "name": path.name,
            "extension": path.suffix.lower(),
            "module": module,
            "classification_source": "rule",
            "classification_confidence": 0.72 if module == "Other" else 0.86,
            "classification_reason": f"Rule-based classification from path/imports/symbols: {module}.",
            "role": file_role,
            "value": value,
            "imports": imports[:30],
            "classes": classes[:MAX_SYMBOLS_PER_FILE],
            "functions": functions[:MAX_SYMBOLS_PER_FILE],
            "symbol_count": len(classes) + len(functions),
            "line_count": len(text.splitlines()),
            "key_snippets": self._key_snippets(text),
        }

    def symbols(self, repo_path: Path) -> list[dict]:
        """函数：处理与其名称对应的业务逻辑，并返回结构化结果。"""
        return self.build_code_map(repo_path, top_files=0)["symbols"]

    def symbols_from_summaries(self, summaries: list[dict]) -> list[dict]:
        """函数：处理与其名称对应的业务逻辑，并返回结构化结果。"""
        symbols = []
        for file_summary in summaries:
            for item in file_summary["classes"]:
                symbols.append(
                    {
                        "name": item["name"],
                        "kind": "class",
                        "path": file_summary["path"],
                        "line": item["line"],
                        "module": file_summary["module"],
                        "role": item["role"],
                    }
                )
                for method in item.get("methods", []):
                    symbols.append(
                        {
                            "name": f"{item['name']}.{method['name']}",
                            "kind": "method",
                            "path": file_summary["path"],
                            "line": method["line"],
                            "module": file_summary["module"],
                            "role": method["role"],
                        }
                    )
            for item in file_summary["functions"]:
                symbols.append(
                    {
                        "name": item["name"],
                        "kind": "function",
                        "path": file_summary["path"],
                        "line": item["line"],
                        "module": file_summary["module"],
                        "role": item["role"],
                    }
                )
        return sorted(symbols, key=lambda item: (item["module"], item["path"], item["line"]))

    def reading_order(self, summaries: list[dict]) -> list[dict]:
        """读取函数：在安全边界内读取文件、配置或已持久化的分析产物。"""
        module_order = [
            "Entry",
            "API",
            "Schema",
            "Service",
            "Agent",
            "Tool",
            "Storage",
            "Core",
            "MCP",
            "Static",
            "Example",
            "Test",
        ]
        grouped: dict[str, list[dict]] = defaultdict(list)
        for item in summaries:
            grouped[item["module"]].append(item)
        order = []
        for module in module_order:
            for item in sorted(grouped.get(module, []), key=self._importance_score, reverse=True)[:3]:
                order.append(
                    {
                        "path": item["path"],
                        "module": item["module"],
                        "reason": item["value"],
                    }
                )
        return order[:15]

    def _parse_python(self, text: str) -> tuple[list[str], list[dict], list[dict]]:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        try:
            tree = ast.parse(text)
        except SyntaxError:
            return [], [], []
        imports = self._python_imports(tree)
        classes = []
        functions = []
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                methods = [
                    self._python_function_summary(item, in_class=True)
                    for item in node.body
                    if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef))
                ]
                bases = [self._expr_name(base) for base in node.bases]
                decorators = [self._expr_name(item) for item in node.decorator_list]
                classes.append(
                    {
                        "name": node.name,
                        "line": node.lineno,
                        "docstring": ast.get_docstring(node) or "",
                        "bases": [item for item in bases if item],
                        "decorators": [item for item in decorators if item],
                        "methods": methods[:40],
                        "role": self._infer_class_role(node.name, bases, decorators, methods),
                    }
                )
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                functions.append(self._python_function_summary(node, in_class=False))
        return imports, classes, functions

    def _python_function_summary(self, node: ast.FunctionDef | ast.AsyncFunctionDef, in_class: bool) -> dict:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        decorators = [self._expr_name(item) for item in node.decorator_list]
        args = [arg.arg for arg in node.args.args]
        returns = self._expr_name(node.returns) if node.returns is not None else ""
        return {
            "name": node.name,
            "line": node.lineno,
            "args": args,
            "async": isinstance(node, ast.AsyncFunctionDef),
            "decorators": [item for item in decorators if item],
            "returns": returns or "",
            "docstring": ast.get_docstring(node) or "",
            "role": self._infer_function_role(node.name, decorators, args, in_class),
        }

    def _python_imports(self, tree: ast.Module) -> list[str]:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        imports = []
        for node in tree.body:
            if isinstance(node, ast.Import):
                imports.extend(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                module = node.module or ""
                imports.append(module)
        return sorted(set(item for item in imports if item))

    def _parse_regex(self, text: str) -> tuple[list[dict], list[dict]]:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        classes = []
        functions = []
        class_re = re.compile(r"\b(class|interface)\s+([A-Za-z_][\w$]*)")
        func_re = re.compile(
            r"\b(async\s+)?(function\s+)?([A-Za-z_][\w$]*)\s*\([^)]*\)\s*(?:\{|=>)|"
            r"\b(public|private|protected)\s+[A-Za-z_<>\[\]]+\s+([A-Za-z_][\w$]*)\s*\("
        )
        for idx, line in enumerate(text.splitlines(), start=1):
            class_match = class_re.search(line)
            if class_match:
                name = class_match.group(2)
                classes.append(
                    {
                        "name": name,
                        "line": idx,
                        "docstring": "",
                        "bases": [],
                        "decorators": [],
                        "methods": [],
                        "role": self._infer_class_role(name, [], [], []),
                    }
                )
            func_match = func_re.search(line)
            if func_match:
                name = func_match.group(3) or func_match.group(5)
                if name and name not in {"if", "for", "while", "switch"}:
                    functions.append(
                        {
                            "name": name,
                            "line": idx,
                            "args": [],
                            "async": bool(func_match.group(1)),
                            "decorators": [],
                            "returns": "",
                            "docstring": "",
                            "role": self._infer_function_role(name, [], [], False),
                        }
                    )
        return classes[:MAX_SYMBOLS_PER_FILE], functions[:MAX_SYMBOLS_PER_FILE]

    def _infer_module(
        self,
        rel: str,
        classes: list[dict] | None = None,
        functions: list[dict] | None = None,
        imports: list[str] | None = None,
    ) -> str:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        parts = rel.split("/")
        lowered = [part.lower() for part in parts]
        file_name = lowered[-1] if lowered else ""
        classes = classes or []
        functions = functions or []
        imports = imports or []
        if rel == "app/main.py":
            return "Entry"
        if file_name.startswith("test_") or any(
            part in {"tests", "test", "testing", "app_testing"} or part.endswith("_testing") for part in lowered
        ):
            return "Test"
        if any(part in {"docs", "doc", "documentation", "docs_src", "examples", "example", "tutorial", "tutorials"} for part in lowered):
            return "Example"
        if any(part in {"api", "apis", "route", "routes", "router", "routers", "endpoint", "endpoints", "controller", "controllers", "views"} for part in lowered):
            return "API"
        if "services" in lowered or "service" in lowered:
            return "Service"
        if "agent" in lowered:
            return "Agent"
        if "tools" in lowered:
            return "Tool"
        if "schemas" in lowered:
            return "Schema"
        if "storage" in lowered:
            return "Storage"
        if "core" in lowered:
            return "Core"
        if "mcp" in lowered:
            return "MCP"
        if "static" in lowered:
            return "Static"
        if any("APIRouter" in item or item.endswith("fastapi") for item in imports):
            return "API"
        if any(cls["name"].endswith(("Request", "Response", "Summary")) for cls in classes):
            return "Schema"
        if any(cls["name"].endswith("Service") for cls in classes):
            return "Service"
        if any(function["name"].startswith("test_") for function in functions):
            return "Test"
        return "Other"

    def _infer_file_role(
        self,
        rel: str,
        module: str,
        classes: list[dict],
        functions: list[dict],
        imports: list[str],
    ) -> str:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        module_roles = {
            "Entry": "FastAPI application entrypoint: initializes the app, lifecycle, routes, static UI, and health checks.",
            "API": "HTTP interface layer: exposes backend capabilities as FastAPI routes and validates request flow.",
            "Service": "Business service layer: owns repository analysis logic and reusable domain behavior.",
            "Agent": "Agent orchestration layer: classifies questions, routes tool calls, and composes final answers.",
            "Tool": "Tool adapter layer: wraps services for Agent and MCP tool calling.",
            "Schema": "Data contract layer: defines request and response models used by API boundaries.",
            "Storage": "Persistence layer: defines SQLite models and database session lifecycle.",
            "Core": "Infrastructure layer: centralizes configuration, logging, and application exceptions.",
            "MCP": "MCP integration layer: exposes repository capabilities through FastMCP tools.",
            "Static": "Browser demo layer: renders the local product demo without a frontend build chain.",
            "Example": "Documentation/example layer: contains tutorial, sample, or generated demonstration code.",
            "Test": "Regression test layer: protects scanning, API, and analysis behavior.",
        }
        if module == "Example":
            return "Documentation or example module that demonstrates framework usage rather than core runtime behavior."
        if module == "Test":
            return module_roles["Test"]
        if module == "Static":
            return module_roles["Static"]
        if any("APIRouter" in item or item.endswith("fastapi") for item in imports):
            return "FastAPI route module that maps HTTP requests to repository analysis services."
        if any(cls["name"].endswith("Service") for cls in classes):
            return "Service module that encapsulates reusable analysis or application logic."
        if any(cls["name"].endswith(("Request", "Response", "Summary")) for cls in classes):
            return "Schema module that documents and validates structured data moving through the API."
        return module_roles.get(module, f"{module} module containing {len(classes)} classes and {len(functions)} functions.")

    def _infer_file_value(self, rel: str, module: str, classes: list[dict], functions: list[dict]) -> str:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        if rel == "app/main.py":
            return "Start here to understand how the application boots, registers routes, and serves the demo UI."
        if module == "API":
            return "Shows the public capabilities users can call and how requests enter the system."
        if module == "Service":
            return "Contains the core implementation value; this is where repository understanding is produced."
        if module == "Agent":
            return "Explains how tool selection and answer generation are coordinated."
        if module == "Tool":
            return "Shows how internal services become callable tools for Agent/MCP workflows."
        if module == "Schema":
            return "Clarifies the API contract and makes responses predictable for frontend and clients."
        if module == "Static":
            return "Makes the project demonstrable in a browser without extra frontend tooling."
        if module == "Example":
            return "Useful as a usage example or documentation fixture, but usually less important than core source files."
        return f"Useful for understanding the {module.lower()} responsibilities and its {len(classes) + len(functions)} exposed symbols."

    def _infer_class_role(
        self,
        name: str,
        bases: list[str],
        decorators: list[str],
        methods: list[dict],
    ) -> str:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        lowered = name.lower()
        joined_bases = " ".join(bases)
        if name.endswith("Service"):
            return "Business service object that groups domain operations behind a focused API."
        if name.endswith("Tool"):
            return "Tool adapter that exposes service behavior to Agent or MCP callers."
        if "BaseModel" in joined_bases or name.endswith(("Request", "Response", "Summary")):
            return "Pydantic data model that defines structured input or output fields."
        if "SQLModel" in joined_bases:
            return "Database model that maps application records into SQLite tables."
        if "state" in lowered:
            return "State structure used to pass data through the Agent workflow."
        if methods:
            return f"Class with {len(methods)} methods that organizes related behavior around {self._humanize_name(name)}."
        return f"Class definition for {self._humanize_name(name)}."

    def _infer_function_role(
        self,
        name: str,
        decorators: list[str],
        args: list[str],
        in_class: bool,
    ) -> str:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        joined = " ".join(decorators)
        if any(token in joined for token in ("router.get", "router.post", "app.get", "mcp.tool")):
            return "Public callable endpoint/tool that exposes application behavior."
        if name.startswith("test_"):
            return "Regression test that verifies expected behavior."
        if name.startswith("_"):
            return "Internal helper that supports the surrounding class or module."
        if name.startswith("get_"):
            return "Read operation that retrieves structured data or application state."
        if name.startswith(("build_", "generate_")):
            return "Construction operation that assembles derived output from repository data."
        if name.startswith(("detect_", "classify_", "infer_")):
            return "Analysis operation that classifies code or extracts meaning from inputs."
        if name.startswith(("search_", "find_")):
            return "Lookup operation that locates files, symbols, or code evidence."
        if name.startswith(("read_", "safe_read")):
            return "File access operation that reads repository content safely."
        if in_class:
            return f"Method that contributes to {self._humanize_name(name)} behavior."
        return f"Function that performs {self._humanize_name(name)}."

    def _expr_name(self, node: ast.AST | None) -> str:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        if node is None:
            return ""
        if isinstance(node, ast.Name):
            return node.id
        if isinstance(node, ast.Attribute):
            base = self._expr_name(node.value)
            return f"{base}.{node.attr}" if base else node.attr
        if isinstance(node, ast.Call):
            return self._expr_name(node.func)
        if isinstance(node, ast.Subscript):
            return self._expr_name(node.value)
        if isinstance(node, ast.Constant):
            return str(node.value)
        return ""

    def _key_snippets(self, text: str) -> list[str]:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        snippets = []
        for line in text.splitlines():
            stripped = line.strip()
            if stripped.startswith(("@router.", "@app.", "@mcp.tool", "class ", "def ", "async def ")):
                snippets.append(stripped[:180])
            if len(snippets) >= 12:
                break
        return snippets

    def _humanize_name(self, name: str) -> str:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        spaced = re.sub(r"(?<!^)(?=[A-Z])", " ", name).replace("_", " ")
        return spaced.lower()

    def _llm_refine_classifications(self, summaries: list[dict]) -> list[dict]:
        """使用 LLM 批量复核模块分类，失败时保留规则分类结果。"""
        if not summaries or not self.settings.llm_api_key or os.environ.get("PYTEST_CURRENT_TEST"):
            return summaries

        refined = [dict(item) for item in summaries]
        index_by_path = {item["path"]: item for item in refined}
        for batch in self._classification_batches(refined, size=30):
            messages = self._classification_messages(batch)
            started = time.perf_counter()
            try:
                client = OpenAI(api_key=self.settings.llm_api_key, base_url=self.settings.llm_base_url, timeout=60)
                response = client.chat.completions.create(
                    model=self.settings.llm_model,
                    messages=messages,
                    temperature=0,
                )
                content = response.choices[0].message.content or ""
                decisions = self._parse_classification_response(content)
                applied = []
                for decision in decisions:
                    path = str(decision.get("path", ""))
                    module = str(decision.get("module", ""))
                    if path not in index_by_path or module not in MODULE_CHOICES:
                        continue
                    confidence = float(decision.get("confidence", 0.7) or 0.7)
                    reason = str(decision.get("reason", "")).strip()
                    item = index_by_path[path]
                    item["module"] = module
                    item["classification_source"] = "llm"
                    item["classification_confidence"] = max(0, min(1, confidence))
                    item["classification_reason"] = reason or f"LLM classified this file as {module}."
                    item["role"] = self._infer_file_role(path, module, item["classes"], item["functions"], item["imports"])
                    item["value"] = self._infer_file_value(path, module, item["classes"], item["functions"])
                    applied.append({"path": path, "module": module, "confidence": item["classification_confidence"]})
                self.trace_service.record(
                    trace_type="code_map_classification",
                    provider="openai-compatible",
                    model=self.settings.llm_model,
                    base_url=self.settings.llm_base_url,
                    messages=messages,
                    response={"content": content, "applied": applied},
                    started_at=started,
                )
            except Exception as exc:
                self.trace_service.record(
                    trace_type="code_map_classification",
                    provider="openai-compatible",
                    model=self.settings.llm_model,
                    base_url=self.settings.llm_base_url,
                    messages=messages,
                    error=str(exc),
                    started_at=started,
                )
        return refined

    def _classification_batches(self, summaries: list[dict], size: int) -> list[list[dict]]:
        """把待分类文件切成小批次，避免单次提示词过长。"""
        return [summaries[index : index + size] for index in range(0, len(summaries), size)]

    def _classification_messages(self, batch: list[dict]) -> list[dict]:
        """构造 LLM 分类提示词，仅包含源码元信息而不是完整文件内容。"""
        files = []
        for item in batch:
            files.append(
                {
                    "path": item["path"],
                    "rule_module": item["module"],
                    "extension": item["extension"],
                    "imports": item.get("imports", [])[:12],
                    "classes": [cls["name"] for cls in item.get("classes", [])[:12]],
                    "functions": [fn["name"] for fn in item.get("functions", [])[:18]],
                    "decorators": sorted(
                        {
                            decorator
                            for fn in item.get("functions", [])[:18]
                            for decorator in fn.get("decorators", [])
                        }
                    )[:12],
                    "key_snippets": item.get("key_snippets", [])[:8],
                }
            )
        system = (
            "你是代码仓库模块分类器。请只基于给定元信息分类，不要编造不存在的源码。"
            "可选模块：Entry, API, Service, Agent, Tool, Schema, Storage, Core, MCP, Static, Example, Test, Other。"
            "优先级规则：测试文件/测试目录归 Test；docs_src/examples/tutorial/docs 归 Example，即使里面演示了 FastAPI；"
            "routes/controllers/endpoints/api 且暴露 HTTP 入口归 API；Pydantic 请求响应模型归 Schema；"
            "业务逻辑类或 *Service 归 Service；静态前端资源归 Static。"
            "返回严格 JSON：{\"files\":[{\"path\":\"...\",\"module\":\"...\",\"confidence\":0.0-1.0,\"reason\":\"中文简短原因\"}]}"
        )
        user = json.dumps({"files": files}, ensure_ascii=False)
        return [{"role": "system", "content": system}, {"role": "user", "content": user}]

    def _parse_classification_response(self, content: str) -> list[dict]:
        """解析 LLM 分类 JSON，兼容模型额外包裹文本的情况。"""
        try:
            data = json.loads(content)
        except json.JSONDecodeError:
            match = re.search(r"\{.*\}", content, flags=re.DOTALL)
            if not match:
                return []
            try:
                data = json.loads(match.group(0))
            except json.JSONDecodeError:
                return []
        files = data.get("files", []) if isinstance(data, dict) else []
        return files if isinstance(files, list) else []

    def _importance_score(self, item: dict) -> tuple[int, int, int]:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        module_weight = {
            "Entry": 100,
            "API": 90,
            "Service": 85,
            "Agent": 80,
            "Tool": 75,
            "Schema": 65,
            "Storage": 60,
            "Core": 55,
            "MCP": 50,
            "Example": 20,
            "Test": 30,
            "Static": 25,
            "Other": 10,
        }
        return (
            module_weight.get(item["module"], 0),
            item["symbol_count"],
            -len(item["path"]),
        )
