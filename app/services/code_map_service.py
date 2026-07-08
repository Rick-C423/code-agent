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
    "Frontend",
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
        payload = {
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
        return self.localize_code_map(payload)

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
            imports, classes, functions = self._parse_regex(text)

        module = self._infer_module(rel, classes, functions, imports)
        file_role = self._infer_file_role(rel, module, classes, functions, imports)
        value = self._infer_file_value(rel, module, classes, functions)
        summary = {
            "path": rel,
            "name": path.name,
            "extension": path.suffix.lower(),
            "module": module,
            "classification_source": "rule",
            "classification_confidence": self._classification_confidence(module, rel, classes, functions, imports),
            "classification_reason": self._classification_reason(rel, module, classes, functions, imports),
            "role": file_role,
            "value": value,
            "imports": imports[:30],
            "classes": classes[:MAX_SYMBOLS_PER_FILE],
            "functions": functions[:MAX_SYMBOLS_PER_FILE],
            "symbol_count": len(classes) + len(functions),
            "line_count": len(text.splitlines()),
            "key_snippets": self._key_snippets(text),
        }
        return self._localize_file_summary(summary)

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

    def localize_code_map(self, code_map: dict) -> dict:
        """把旧产物中的英文职责说明转换为中文，避免历史 code_map.json 继续显示英文。"""
        code_map = self.exclude_generated_paths(code_map)
        localized = {
            **code_map,
            "summary": dict(code_map.get("summary", {})),
            "top_files": [self._localize_file_summary(item) for item in code_map.get("top_files", [])],
            "files": [self._localize_file_summary(item) for item in code_map.get("files", [])],
            "symbols": [self._localize_symbol_summary(item) for item in code_map.get("symbols", [])],
        }
        return localized

    def exclude_generated_paths(self, code_map: dict) -> dict:
        """过滤旧代码地图中误扫进来的 data/repos、data/artifacts 等生成目录。"""
        files = [
            item
            for item in code_map.get("files", [])
            if not self.scan_service.is_generated_relative_path(item.get("path", ""))
        ]
        top_files = [
            item
            for item in code_map.get("top_files", files[:20])
            if not self.scan_service.is_generated_relative_path(item.get("path", ""))
        ]
        symbols = [
            item
            for item in code_map.get("symbols", [])
            if not self.scan_service.is_generated_relative_path(item.get("path", ""))
        ]
        modules = Counter(item.get("module", "Other") for item in files)
        summary = dict(code_map.get("summary", {}))
        summary.update(
            {
                "total_files": len(files),
                "total_classes": sum(len(item.get("classes", [])) for item in files),
                "total_functions": sum(
                    len(item.get("functions", []))
                    + sum(len(cls.get("methods", [])) for cls in item.get("classes", []))
                    for item in files
                ),
                "modules": dict(sorted(modules.items())),
            }
        )
        return {
            **code_map,
            "summary": summary,
            "top_files": top_files,
            "files": files,
            "symbols": symbols,
        }

    def _localize_file_summary(self, item: dict) -> dict:
        """本地化文件、类、方法和函数说明。"""
        localized = dict(item)
        localized["role"] = self._localize_text(localized.get("role", ""))
        localized["value"] = self._localize_text(localized.get("value", ""))
        localized["classification_reason"] = self._localize_text(localized.get("classification_reason", ""))
        localized["classes"] = [self._localize_class_summary(cls) for cls in localized.get("classes", [])]
        localized["functions"] = [self._localize_function_summary(fn) for fn in localized.get("functions", [])]
        return localized

    def _localize_class_summary(self, item: dict) -> dict:
        """本地化类说明。"""
        localized = dict(item)
        localized["role"] = self._localize_text(localized.get("role", ""))
        localized["methods"] = [self._localize_function_summary(method) for method in localized.get("methods", [])]
        return localized

    def _localize_function_summary(self, item: dict) -> dict:
        """本地化函数或方法说明。"""
        localized = dict(item)
        localized["role"] = self._localize_text(localized.get("role", ""))
        specific_role = self._specific_function_role(str(localized.get("name", "")))
        if specific_role and self._is_generic_function_role(localized["role"]):
            localized["role"] = specific_role
        return localized

    def _localize_symbol_summary(self, item: dict) -> dict:
        """本地化符号索引中的职责说明。"""
        localized = dict(item)
        localized["role"] = self._localize_text(localized.get("role", ""))
        name = str(localized.get("name", "")).split(".")[-1]
        specific_role = self._specific_function_role(name)
        if specific_role and self._is_generic_function_role(localized["role"]):
            localized["role"] = specific_role
        return localized

    def _is_generic_function_role(self, role: str) -> bool:
        """判断职责说明是否仍是泛化模板。"""
        return role in {
            "",
            "Public callable endpoint/tool that exposes application behavior.",
            "对外可调用的端点或工具，用于暴露应用能力。",
            "Read operation that retrieves structured data or application state.",
            "读取操作，用于获取结构化数据或应用状态。",
            "Construction operation that assembles derived output from repository data.",
            "构建操作，用于从仓库数据组装派生结果。",
            "Function that performs.",
        }

    def _localize_text(self, text: str) -> str:
        """将当前已知的英文说明转换为中文，兼容旧产物中的模板文本。"""
        if not text:
            return text
        exact = {
            "No strong path, import, decorator, or symbol evidence matched a known module.": "没有足够强的路径、导入、装饰器或符号线索匹配已知模块。",
            "FastAPI application entrypoint: initializes the app, lifecycle, routes, static UI, and health checks.": "FastAPI 应用入口：初始化应用、生命周期、路由、静态界面和健康检查。",
            "HTTP interface layer: exposes backend capabilities as FastAPI routes and validates request flow.": "HTTP 接口层：通过 FastAPI 路由暴露后端能力，并校验请求流程。",
            "Business service layer: owns repository analysis logic and reusable domain behavior.": "业务服务层：承载仓库分析逻辑和可复用领域行为。",
            "Agent orchestration layer: classifies questions, routes tool calls, and composes final answers.": "Agent 编排层：分类问题、路由工具调用并组合最终答案。",
            "Tool adapter layer: wraps services for Agent and MCP tool calling.": "工具适配层：把服务封装给 Agent 和 MCP 工具调用。",
            "Frontend application layer: renders user-facing screens, components, hooks, and browser state.": "前端应用层：渲染面向用户的页面、组件、hooks 和浏览器状态。",
            "Data contract layer: defines request and response models used by API boundaries.": "数据契约层：定义 API 边界使用的请求和响应模型。",
            "Persistence layer: defines SQLite models and database session lifecycle.": "持久化层：定义 SQLite 模型和数据库会话生命周期。",
            "Infrastructure layer: centralizes configuration, logging, and application exceptions.": "基础设施层：集中管理配置、日志和应用异常。",
            "MCP integration layer: exposes repository capabilities through FastMCP tools.": "MCP 集成层：通过 FastMCP 工具暴露仓库能力。",
            "Browser demo layer: renders the local product demo without a frontend build chain.": "浏览器演示层：无需前端构建链即可渲染本地产品演示。",
            "Documentation/example layer: contains tutorial, sample, or generated demonstration code.": "文档/示例层：包含教程、样例或生成的演示代码。",
            "Regression test layer: protects scanning, API, and analysis behavior.": "回归测试层：保护扫描、API 和分析行为。",
            "Documentation or example module that demonstrates framework usage rather than core runtime behavior.": "文档或示例模块：用于演示框架用法，而不是核心运行时行为。",
            "FastAPI route module that maps HTTP requests to repository analysis services.": "FastAPI 路由模块：把 HTTP 请求映射到仓库分析服务。",
            "Service module that encapsulates reusable analysis or application logic.": "服务模块：封装可复用的分析逻辑或应用逻辑。",
            "Schema module that documents and validates structured data moving through the API.": "数据结构模块：说明并校验 API 中流转的结构化数据。",
            "Start here to understand how the application boots, registers routes, and serves the demo UI.": "建议从这里开始理解应用如何启动、注册路由并提供演示界面。",
            "Shows the public capabilities users can call and how requests enter the system.": "展示用户可调用的公开能力，以及请求如何进入系统。",
            "Contains the core implementation value; this is where repository understanding is produced.": "包含核心实现价值，是仓库理解结果产生的主要位置。",
            "Explains how tool selection and answer generation are coordinated.": "说明工具选择和答案生成如何协同工作。",
            "Shows how internal services become callable tools for Agent/MCP workflows.": "展示内部服务如何包装成 Agent/MCP 工作流可调用的工具。",
            "Shows how repository analysis results are presented and operated in the browser UI.": "展示仓库分析结果如何在浏览器界面中呈现和操作。",
            "Clarifies the API contract and makes responses predictable for frontend and clients.": "明确 API 数据契约，让前端和客户端能稳定处理响应。",
            "Makes the project demonstrable in a browser without extra frontend tooling.": "让项目无需额外前端构建工具即可在浏览器中演示。",
            "Useful as a usage example or documentation fixture, but usually less important than core source files.": "适合作为用法示例或文档样例，通常优先级低于核心源码。",
            "Explains how tests lock in expected behavior and protect future changes.": "说明测试如何固定预期行为并保护后续变更。",
            "Public callable endpoint/tool that exposes application behavior.": "对外可调用的端点或工具，用于暴露应用能力。",
            "Initializer that wires object state and dependencies.": "初始化对象状态和依赖关系。",
            "Regression test that verifies expected behavior.": "回归测试，用于验证预期行为。",
            "UI or event handling operation that connects user interaction to state changes.": "界面或事件处理逻辑，用于把用户交互连接到状态变化。",
            "Mutation operation that changes stored or in-memory application state.": "变更操作，用于修改持久化或内存中的应用状态。",
            "Internal helper that supports the surrounding class or module.": "内部辅助逻辑，用于支撑所在类或模块。",
            "Read operation that retrieves structured data or application state.": "读取操作，用于获取结构化数据或应用状态。",
            "Construction operation that assembles derived output from repository data.": "构建操作，用于从仓库数据组装派生结果。",
            "Analysis operation that classifies code or extracts meaning from inputs.": "分析操作，用于分类代码或从输入中提取含义。",
            "Lookup operation that locates files, symbols, or code evidence.": "查找操作，用于定位文件、符号或代码证据。",
            "File access operation that reads repository content safely.": "文件访问操作，用于安全读取仓库内容。",
            "Business service object that groups domain operations behind a focused API.": "业务服务对象：通过清晰接口组织领域操作。",
            "Request handling object that coordinates an external interaction with domain behavior.": "请求处理对象：协调外部交互与领域行为。",
            "Tool adapter that exposes service behavior to Agent or MCP callers.": "工具适配器：把服务能力暴露给 Agent 或 MCP 调用方。",
            "Pydantic data model that defines structured input or output fields.": "Pydantic 数据模型：定义结构化输入或输出字段。",
            "Database model that maps application records into SQLite tables.": "数据库模型：把应用记录映射到 SQLite 表。",
            "State structure used to pass data through the Agent workflow.": "状态结构：在 Agent 工作流中传递数据。",
        }
        if text in exact:
            return exact[text]
        if text.startswith("Rule evidence selected "):
            return text.replace("Rule evidence selected", "规则证据选择").replace("; strongest scores:", "；最高得分：")
        match = re.fullmatch(r"Useful for understanding the (.+) responsibilities and its (\d+) exposed symbols\.", text)
        if match:
            return f"用于理解 {match.group(1)} 模块职责及其 {match.group(2)} 个暴露符号。"
        match = re.fullmatch(r"Class with (\d+) methods that organizes related behavior around (.+)\.", text)
        if match:
            return f"包含 {match.group(1)} 个方法的类，围绕 {match.group(2)} 组织相关行为。"
        match = re.fullmatch(r"Class definition for (.+)\.", text)
        if match:
            return f"{match.group(1)} 的类定义。"
        match = re.fullmatch(r"Method that contributes to (.+) behavior\.", text)
        if match:
            return f"方法：支撑{self._action_label_zh(match.group(1))}。"
        match = re.fullmatch(r"Function that performs (.+)\.", text)
        if match:
            return f"函数：执行{self._action_label_zh(match.group(1))}。"
        match = re.fullmatch(r"方法：支撑 (.+) 行为。", text)
        if match:
            return f"方法：支撑{self._action_label_zh(match.group(1))}。"
        match = re.fullmatch(r"函数：执行 (.+)。", text)
        if match:
            return f"函数：执行{self._action_label_zh(match.group(1))}。"
        return text

    def _action_label_zh(self, value: str) -> str:
        """把英文函数名拆词结果转换成更自然的中文动作。"""
        normalized = value.replace("_", " ").strip().lower()
        exact = {
            "analyze repo": "分析仓库",
            "app error handler": "处理应用错误",
            "ask question": "发送问题并获取回答",
            "build code map": "构建代码地图",
            "build repo index": "构建仓库索引",
            "create analysis job": "创建分析任务",
            "detect tech stack": "识别技术栈",
            "escape html": "转义 HTML",
            "generate report": "生成报告",
            "get config": "读取配置",
            "get repo tree": "读取仓库目录树",
            "health": "返回健康检查结果",
            "lifespan": "管理应用生命周期",
            "list repos": "列出仓库",
            "load code map": "加载代码地图",
            "load repos": "加载仓库列表",
            "no store static assets": "禁用静态资源缓存",
            "read config files": "读取配置文件",
            "read file": "读取仓库文件",
            "read readme": "读取 README",
            "render code map": "渲染代码地图",
            "render file card": "渲染文件卡片",
            "retrieve context": "检索相关上下文",
            "safe read file": "安全读取文件",
            "save config": "保存配置",
            "search class or function": "搜索类或函数",
            "select repo": "选择仓库",
            "set tab": "切换页面页签",
            "update config": "更新配置",
            "validate config": "验证配置",
        }
        if normalized in exact:
            return exact[normalized]
        token_map = {
            "analyze": "分析",
            "build": "构建",
            "create": "创建",
            "delete": "删除",
            "detect": "识别",
            "find": "查找",
            "generate": "生成",
            "get": "读取",
            "handle": "处理",
            "load": "加载",
            "read": "读取",
            "render": "渲染",
            "save": "保存",
            "search": "搜索",
            "select": "选择",
            "set": "设置",
            "update": "更新",
            "validate": "验证",
            "workflow": "工作流",
            "repo": "仓库",
            "file": "文件",
            "report": "报告",
            "config": "配置",
            "code": "代码",
            "map": "地图",
            "tree": "目录树",
            "index": "索引",
            "context": "上下文",
            "question": "问题",
        }
        translated = [token_map.get(token, token) for token in normalized.split()]
        return "".join(translated) if translated else value

    def reading_order(self, summaries: list[dict]) -> list[dict]:
        """读取函数：在安全边界内读取文件、配置或已持久化的分析产物。"""
        module_order = [
            "Entry",
            "API",
            "Frontend",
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
            "io_contract": self._build_io_contract(node, decorators, in_class),
        }

    def _build_io_contract(
        self,
        node: ast.FunctionDef | ast.AsyncFunctionDef,
        decorators: list[str],
        in_class: bool,
    ) -> dict:
        """Build a static input/process/output contract for a callable symbol."""
        trigger = self._function_trigger(node, decorators, in_class)
        calls = self._function_calls(node)
        outputs = self._function_outputs(node)
        side_effects = self._function_side_effects(calls)
        return {
            "feature": self._function_feature(node, trigger, calls),
            "trigger": trigger,
            "inputs": self._function_inputs(node, trigger),
            "process_steps": self._function_process_steps(node, calls),
            "calls": calls[:12],
            "outputs": outputs,
            "side_effects": side_effects,
            "confidence": self._contract_confidence(trigger, calls, outputs),
        }

    def _function_feature(
        self,
        node: ast.FunctionDef | ast.AsyncFunctionDef,
        trigger: dict,
        calls: list[str],
    ) -> dict:
        """Infer the user-facing feature domain owned by a callable."""
        name = node.name
        text = " ".join([name, str(trigger.get("path", "")), str(trigger.get("response_model", "")), *calls]).lower()
        rules = [
            ("分析工作流", ("workflow", "job", "run_analysis", "analysisworkflow", "create_analysis_job")),
            ("仓库分析", ("analyze", "repo_service", "reporecord", "tech_stack", "tree", "structure")),
            ("代码地图", ("code_map", "codemap", "symbols", "file_summary", "summarize_file")),
            ("项目逻辑", ("project_logic", "logic", "runtime_flow")),
            ("智能问答", ("chat", "question", "answer", "retrieve_context", "agent")),
            ("报告产物", ("report", "artifact", "manifest", "generate_report")),
            ("配置管理", ("config", "settings", "validate_config", "runtime_config")),
            ("监控追踪", ("trace", "llm_trace", "token", "usage")),
            ("文件检索", ("read_file", "search", "find_file", "repo_tree", "file_path")),
            ("系统入口", ("health", "lifespan", "middleware", "static")),
        ]
        domain = "通用支撑"
        for candidate, tokens in rules:
            if any(token in text for token in tokens):
                domain = candidate
                break
        return {
            "domain": domain,
            "label": self._specific_function_role(name) or self._humanize_name(name),
            "layer": self._feature_layer(trigger, calls),
        }

    def _feature_layer(self, trigger: dict, calls: list[str]) -> str:
        if trigger.get("kind") == "http_route":
            return "入口"
        joined = " ".join(calls)
        if "Service" in joined:
            return "服务编排"
        if any(token in joined.lower() for token in ("write", "save", "artifact", "record")):
            return "数据/产物"
        return "内部处理"

    def _function_trigger(
        self,
        node: ast.FunctionDef | ast.AsyncFunctionDef,
        decorators: list[str],
        in_class: bool,
    ) -> dict:
        route = self._route_from_decorators(node.decorator_list)
        if route:
            return route
        joined = " ".join(decorators)
        if "middleware" in joined:
            return {"kind": "middleware", "label": "HTTP 中间件触发"}
        if "exception_handler" in joined:
            return {"kind": "exception_handler", "label": "异常处理器触发"}
        if "asynccontextmanager" in joined:
            return {"kind": "lifecycle", "label": "应用生命周期触发"}
        if in_class:
            return {"kind": "method_call", "label": "类实例方法调用"}
        return {"kind": "function_call", "label": "模块函数调用"}

    def _route_from_decorators(self, decorators: list[ast.expr]) -> dict:
        for decorator in decorators:
            if not isinstance(decorator, ast.Call) or not isinstance(decorator.func, ast.Attribute):
                continue
            method = decorator.func.attr.upper()
            owner = self._expr_name(decorator.func.value)
            if method not in {"GET", "POST", "PUT", "DELETE", "PATCH"} or owner not in {"router", "app"}:
                continue
            path = ""
            if decorator.args and isinstance(decorator.args[0], ast.Constant):
                path = str(decorator.args[0].value)
            response_model = ""
            for keyword in decorator.keywords:
                if keyword.arg == "response_model":
                    response_model = self._expr_name(keyword.value)
            label = f"{method} {path}" if path else f"{method} route"
            return {
                "kind": "http_route",
                "label": label,
                "method": method,
                "path": path,
                "response_model": response_model,
            }
        return {}

    def _function_inputs(self, node: ast.FunctionDef | ast.AsyncFunctionDef, trigger: dict) -> list[dict]:
        inputs = []
        path_params = set(re.findall(r"\{([A-Za-z_][\w]*)\}", str(trigger.get("path", ""))))
        for arg in node.args.args:
            if arg.arg in {"self", "_"}:
                continue
            annotation = self._expr_name(arg.annotation) if arg.annotation else ""
            source = "argument"
            if arg.arg in path_params:
                source = "path"
            elif arg.arg == "payload":
                source = "body"
            elif arg.arg == "session" or annotation == "Session":
                source = "dependency"
            elif arg.arg == "request":
                source = "request"
            inputs.append(
                {
                    "name": arg.arg,
                    "source": source,
                    "type": annotation,
                    "description": self._input_description(arg.arg, source, annotation),
                }
            )
        return inputs

    def _input_description(self, name: str, source: str, annotation: str) -> str:
        if source == "path":
            return "路径参数，用于定位资源。"
        if source == "body":
            return f"请求体或任务参数，模型：{annotation or '未标注'}。"
        if source == "dependency":
            return "框架依赖注入提供的数据库会话或运行时依赖。"
        if name == "repo_id":
            return "已分析仓库标识。"
        if name == "question":
            return "用户输入的问题。"
        if name == "repo_path":
            return "本地仓库路径。"
        return "函数调用方传入的参数。"

    def _function_calls(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> list[str]:
        aliases = self._call_aliases(node)
        calls: list[str] = []
        ignored = {"dict", "list", "set", "len", "str", "int", "float", "bool", "json.loads", "json.dumps", "Depends"}
        for statement in node.body:
            for child in ast.walk(statement):
                if not isinstance(child, ast.Call):
                    continue
                name = self._expr_name(child.func)
                if not name or name in ignored or name.endswith(("Request", "Response", "Summary", "Item")):
                    continue
                for alias, target in aliases.items():
                    if name == alias or name.startswith(f"{alias}."):
                        name = name.replace(alias, target, 1)
                if name not in calls:
                    calls.append(name)
        return calls

    def _call_aliases(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> dict[str, str]:
        aliases: dict[str, str] = {}
        for child in ast.walk(node):
            target_name = ""
            value: ast.AST | None = None
            if isinstance(child, ast.Assign) and len(child.targets) == 1 and isinstance(child.targets[0], ast.Name):
                target_name = child.targets[0].id
                value = child.value
            elif isinstance(child, ast.AnnAssign) and isinstance(child.target, ast.Name):
                target_name = child.target.id
                value = child.value
            if not target_name or not isinstance(value, ast.Call):
                continue
            called = self._expr_name(value.func)
            if called and called[0].isupper():
                aliases[target_name] = called
        return aliases

    def _function_process_steps(self, node: ast.FunctionDef | ast.AsyncFunctionDef, calls: list[str]) -> list[str]:
        steps = []
        role = self._specific_function_role(node.name) or self._infer_function_role(
            node.name,
            [self._expr_name(item) for item in node.decorator_list],
            [arg.arg for arg in node.args.args],
            False,
        )
        if role:
            steps.append(role)
        service_calls = [call for call in calls if "Service" in call or call.endswith("_service")]
        if service_calls:
            steps.append(f"调用服务/组件：{'、'.join(service_calls[:5])}")
        if not steps:
            steps.append("执行函数体中的本地处理逻辑。")
        return steps

    def _function_outputs(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> list[dict]:
        outputs = []
        route = self._route_from_decorators(node.decorator_list)
        response_model = route.get("response_model", "")
        returns = self._expr_name(node.returns) if node.returns else ""
        output_type = response_model or returns
        if output_type:
            outputs.append({"type": output_type, "fields": self._response_fields(output_type)})
        for child in ast.walk(node):
            if isinstance(child, ast.Return):
                returned = self._return_summary(child.value)
                if returned and all(item.get("type") != returned.get("type") for item in outputs):
                    outputs.append(returned)
        if not outputs:
            outputs.append({"type": "unknown", "fields": [], "description": "未从静态代码中确认返回结构。"})
        return outputs[:3]

    def _return_summary(self, node: ast.AST | None) -> dict:
        if node is None:
            return {"type": "None", "fields": []}
        if isinstance(node, ast.Dict):
            fields = [str(key.value) for key in node.keys if isinstance(key, ast.Constant)]
            return {"type": "dict", "fields": fields}
        if isinstance(node, ast.List):
            return {"type": "list", "fields": []}
        if isinstance(node, ast.Call):
            call = self._expr_name(node.func)
            fields = [keyword.arg for keyword in node.keywords if keyword.arg]
            return {"type": call, "fields": fields or self._response_fields(call)}
        if isinstance(node, ast.Name):
            return {"type": node.id, "fields": [], "description": "返回局部变量，字段需结合赋值语句确认。"}
        return {"type": self._expr_name(node) or "expression", "fields": []}

    def _response_fields(self, model_name: str) -> list[str]:
        schema_modules = [
            "app.schemas.repo_schema",
            "app.schemas.chat_schema",
            "app.schemas.config_schema",
            "app.schemas.report_schema",
        ]
        for module_name in schema_modules:
            try:
                module = __import__(module_name, fromlist=[model_name])
                model = getattr(module, model_name, None)
            except Exception:
                model = None
            fields = getattr(model, "model_fields", None)
            if fields:
                return list(fields.keys())
        return []

    def _function_side_effects(self, calls: list[str]) -> list[str]:
        effects = []
        joined = " ".join(calls).lower()
        if any(token in joined for token in ["write", "save", "append", "persist", "record", "add"]):
            effects.append("可能写入文件、数据库或持久化记录。")
        if "job" in joined or "run_analysis" in joined:
            effects.append("可能创建或更新异步分析任务。")
        if "artifact" in joined or "report" in joined or "code_map" in joined:
            effects.append("可能生成或读取分析产物。")
        return effects

    def _contract_confidence(self, trigger: dict, calls: list[str], outputs: list[dict]) -> str:
        if trigger.get("kind") == "http_route" and outputs and outputs[0].get("type") != "unknown":
            return "high"
        if calls or outputs:
            return "medium"
        return "low"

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

    def _parse_regex(self, text: str) -> tuple[list[str], list[dict], list[dict]]:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        imports = []
        classes = []
        functions = []
        current_class: dict | None = None
        current_class_depth = 0
        brace_depth = 0
        import_re = re.compile(
            r"^\s*import\s+(?:[^;'\"]+\s+from\s+)?[\"']([^\"']+)[\"']|"
            r"^\s*(?:const|let|var)\s+[^=]+=\s*require\([\"']([^\"']+)[\"']\)|"
            r"^\s*import\s+([A-Za-z_][\w.]*)(?:\.\*)?;"
        )
        class_re = re.compile(r"\b(class|interface)\s+([A-Za-z_][\w$]*)")
        func_re = re.compile(
            r"\b(async\s+)?(?:function\s+)?([A-Za-z_][\w$]*)\s*\([^)]*\)\s*(?:\{|=>)|"
            r"^\s*(?:public|private|protected)?\s*(?:static\s+)?[A-Za-z_<>\[\], ?]+\s+([A-Za-z_][\w$]*)\s*\("
        )
        for idx, line in enumerate(text.splitlines(), start=1):
            import_match = import_re.search(line)
            if import_match:
                imports.append(next(group for group in import_match.groups() if group))
            class_match = class_re.search(line)
            if class_match:
                name = class_match.group(2)
                current_class = {
                    "name": name,
                    "line": idx,
                    "docstring": "",
                    "bases": [],
                    "decorators": [],
                    "methods": [],
                    "role": "",
                }
                classes.append(current_class)
                current_class_depth = brace_depth + line.count("{") - line.count("}")
            func_match = func_re.search(line)
            if func_match:
                name = func_match.group(2) or func_match.group(3)
                if name and name not in {"if", "for", "while", "switch", "catch"}:
                    in_class = current_class is not None and not class_match
                    summary = {
                        "name": name,
                        "line": idx,
                        "args": [],
                        "async": bool(func_match.group(1)),
                        "decorators": [],
                        "returns": "",
                        "docstring": "",
                        "role": self._infer_function_role(name, [], [], in_class),
                    }
                    if in_class:
                        current_class["methods"].append(summary)
                    else:
                        functions.append(summary)
            brace_depth += line.count("{") - line.count("}")
            if current_class is not None and brace_depth < current_class_depth:
                current_class = None
                current_class_depth = 0
        for item in classes:
            item["methods"] = item["methods"][:40]
            item["role"] = self._infer_class_role(item["name"], [], [], item["methods"])
        return sorted(set(imports))[:30], classes[:MAX_SYMBOLS_PER_FILE], functions[:MAX_SYMBOLS_PER_FILE]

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
        module_scores = self._module_scores(rel, classes or [], functions or [], imports or [])
        if rel == "app/main.py":
            return "Entry"
        if file_name in {"__main__.py", "main.py", "app.py", "server.py"} and module_scores["API"] >= 2:
            module_scores["Entry"] += 4
        if not module_scores:
            return "Other"
        top_module, top_score = module_scores.most_common(1)[0]
        return top_module if top_score > 0 else "Other"

    def _module_scores(self, rel: str, classes: list[dict], functions: list[dict], imports: list[str]) -> Counter:
        """根据路径、导入、类继承、装饰器和命名线索综合判断文件所属模块。"""
        scores: Counter = Counter()
        parts = rel.split("/")
        lowered = [part.lower() for part in parts]
        file_name = lowered[-1] if lowered else ""
        suffix = Path(rel).suffix.lower()
        path_tokens = set(lowered)
        decorators = self._function_decorators(classes, functions)
        class_names = [cls.get("name", "") for cls in classes]
        base_names = [base for cls in classes for base in cls.get("bases", [])]
        import_text = " ".join(imports).lower()

        if file_name.startswith(("test_", "spec_")) or file_name.endswith((".test.ts", ".spec.ts", ".test.tsx", ".spec.tsx")):
            scores["Test"] += 100
        if any(part in {"tests", "test", "testing", "__tests__", "app_testing"} or part.endswith("_testing") for part in lowered):
            scores["Test"] += 100
        if any(function.get("name", "").startswith("test_") for function in functions):
            scores["Test"] += 40

        if any(part in {"docs", "doc", "documentation", "docs_src", "examples", "example", "tutorial", "tutorials", "samples"} for part in lowered):
            scores["Example"] += 90

        if file_name in {"main.py", "app.py", "server.py", "index.ts", "index.tsx", "main.ts", "main.tsx"}:
            scores["Entry"] += 10

        if any(part in {"api", "apis", "route", "routes", "router", "routers", "endpoint", "endpoints", "controller", "controllers", "views"} for part in lowered):
            scores["API"] += 45
        if any("api" in part or "controller" in part or "route" in part for part in lowered):
            scores["API"] += 20
        if self._has_route_decorator(decorators) or any("apirouter" in item.lower() for item in imports):
            scores["API"] += 55
        if "fastapi" in import_text and any(token in rel.lower() for token in ("api", "route", "router", "server", "main", "app")):
            scores["API"] += 25

        if any(part in {"components", "pages", "views", "hooks", "stores", "frontend", "client", "web", "ui"} for part in lowered):
            scores["Frontend"] += 35
        if suffix in {".jsx", ".tsx"}:
            scores["Frontend"] += 35
        if any(item in import_text for item in ("react", "vue", "svelte", "@angular")):
            scores["Frontend"] += 35
        if file_name.endswith((".css", ".scss", ".html")) or any(part in {"static", "public", "assets"} for part in lowered):
            scores["Static"] += 35

        if path_tokens & {"services", "service", "domain", "usecases", "use_cases", "business"}:
            scores["Service"] += 45
        if any(name.endswith(("Service", "Manager", "Repository", "Provider")) for name in class_names):
            scores["Service"] += 35

        if "agent" in path_tokens or "agents" in path_tokens:
            scores["Agent"] += 45
        if "tools" in path_tokens or "tool" in path_tokens:
            scores["Tool"] += 45
        if "mcp" in path_tokens or "fastmcp" in import_text:
            scores["MCP"] += 45

        if path_tokens & {"schemas", "schema", "models", "dto", "contracts", "types"}:
            scores["Schema"] += 35
        if any(name.endswith(("Request", "Response", "Summary", "DTO", "Dto", "Payload")) for name in class_names):
            scores["Schema"] += 45
        if any("basemodel" in base.lower() for base in base_names) or "pydantic" in import_text:
            scores["Schema"] += 45

        if path_tokens & {"storage", "db", "database", "repositories", "repository", "migrations"}:
            scores["Storage"] += 40
        if any("sqlmodel" in base.lower() for base in base_names) or any(item in import_text for item in ("sqlalchemy", "sqlmodel")):
            scores["Storage"] += 45

        if path_tokens & {"core", "config", "settings", "logging", "logger", "exceptions"}:
            scores["Core"] += 35
        if any(token in file_name for token in ("config", "settings", "logger", "exceptions")):
            scores["Core"] += 25

        return scores

    def _function_decorators(self, classes: list[dict], functions: list[dict]) -> list[str]:
        """收集顶层函数和类方法的装饰器，供模块推断复用。"""
        decorators = []
        for function in functions:
            decorators.extend(function.get("decorators", []))
        for cls in classes:
            for method in cls.get("methods", []):
                decorators.extend(method.get("decorators", []))
        return decorators

    def _has_route_decorator(self, decorators: list[str]) -> bool:
        """判断装饰器是否表示 HTTP 或 MCP 入口。"""
        return any(
            token in " ".join(decorators)
            for token in (
                "router.get",
                "router.post",
                "router.put",
                "router.delete",
                "router.patch",
                "app.get",
                "app.post",
                "app.put",
                "app.delete",
                "app.patch",
                "mcp.tool",
            )
        )

    def _classification_confidence(
        self,
        module: str,
        rel: str,
        classes: list[dict],
        functions: list[dict],
        imports: list[str],
    ) -> float:
        """用第一名和第二名分差估算规则分类可信度。"""
        if module == "Other":
            return 0.58
        scores = self._module_scores(rel, classes, functions, imports)
        ordered = scores.most_common(2)
        if not ordered:
            return 0.58
        gap = ordered[0][1] - (ordered[1][1] if len(ordered) > 1 else 0)
        return min(0.95, 0.68 + gap / 160)

    def _classification_reason(
        self,
        rel: str,
        module: str,
        classes: list[dict],
        functions: list[dict],
        imports: list[str],
    ) -> str:
        """生成面向 UI 的简短分类依据。"""
        if module == "Other":
            return "No strong path, import, decorator, or symbol evidence matched a known module."
        scores = self._module_scores(rel, classes, functions, imports)
        top = ", ".join(f"{name}:{score}" for name, score in scores.most_common(3))
        return f"Rule evidence selected {module}; strongest scores: {top}."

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
            "Frontend": "Frontend application layer: renders user-facing screens, components, hooks, and browser state.",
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
        if module == "Frontend":
            return module_roles["Frontend"]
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
        if module == "Frontend":
            return "Shows how repository analysis results are presented and operated in the browser UI."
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
        if name.endswith(("Controller", "Handler")):
            return "Request handling object that coordinates an external interaction with domain behavior."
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
        lowered = name.lower()
        specific_role = self._specific_function_role(name)
        if specific_role:
            return specific_role
        if any(
            token in joined
            for token in (
                "router.get",
                "router.post",
                "router.put",
                "router.delete",
                "router.patch",
                "app.get",
                "app.post",
                "app.put",
                "app.delete",
                "app.patch",
                "mcp.tool",
            )
        ):
            return "Public callable endpoint/tool that exposes application behavior."
        if name in {"__init__", "constructor"}:
            return "Initializer that wires object state and dependencies."
        if name.startswith("test_"):
            return "Regression test that verifies expected behavior."
        if lowered.startswith(("handle_", "on_", "render_", "use_")):
            return "UI or event handling operation that connects user interaction to state changes."
        if lowered.startswith(("create_", "update_", "delete_", "remove_", "save_")):
            return "Mutation operation that changes stored or in-memory application state."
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

    def _specific_function_role(self, name: str) -> str:
        """根据常见函数名生成更具体的能力说明。"""
        exact = {
            "list_repos": "列出已分析仓库，供前端选择历史分析结果。",
            "analyze_repo": "执行仓库基础分析，返回目录摘要和技术栈结果。",
            "analyze_repo_workflow": "按完整工作流分析仓库，生成代码地图、项目逻辑、索引和报告产物。",
            "create_analyze_workflow_job": "创建异步分析任务，让前端可以轮询节点进度。",
            "get_analyze_workflow_job": "查询异步分析任务状态、当前节点、后续节点和执行结果。",
            "get_repo_tree": "读取仓库目录树，帮助前端展示项目文件结构。",
            "get_structure": "生成模块结构视图，展示目录、核心模块和模块关系。",
            "get_code_map": "读取或构建代码价值地图，展示文件、类、函数和方法职责。",
            "get_project_logic": "读取或生成项目逻辑档案，解释运行流程和文件职责。",
            "get_symbols": "返回可搜索的类、函数和方法索引。",
            "get_artifacts": "读取本次分析生成的本地产物清单。",
            "get_workflow_run": "读取指定工作流运行记录，方便排查每个节点的输入输出。",
            "get_file_summary": "读取单个文件的职责、符号和关键片段摘要。",
            "chat": "根据仓库证据回答用户问题，并返回智能体执行过程。",
            "generate_report": "汇总仓库结构、技术栈、代码地图和逻辑档案，生成 Markdown 分析报告。",
            "list_llm_traces": "读取 LLM 调用轨迹，帮助调试提示词、模型响应和错误。",
            "get_config": "读取当前运行时配置，包括模型、存储目录和文件大小限制。",
            "update_config": "更新本地运行配置并刷新后端运行时设置。",
            "validate_config": "验证聊天模型和向量模型配置是否可用。",
            "health": "返回服务健康状态、Python 版本和当前能力开关。",
            "build_repo_index": "为仓库构建向量索引，支持后续语义检索。",
            "retrieve_context": "根据问题从仓库索引中检索相关代码上下文。",
            "read_file": "按相对路径安全读取仓库文件内容。",
            "read_readme": "读取仓库 README，获取项目说明和启动线索。",
            "read_config_files": "读取关键配置文件，用于识别依赖、框架和运行方式。",
            "detect_tech_stack": "识别仓库语言、框架、数据库、中间件和部署线索。",
            "search_keyword": "按关键词搜索仓库文本内容。",
            "find_file_by_name": "按文件名定位仓库中的目标文件。",
            "search_class_or_function": "按类名或函数名查找代码符号位置。",
            "search_config_key": "在配置文件中查找指定配置项。",
        }
        if name in exact:
            return exact[name]
        if name.startswith("get_"):
            return f"读取{self._action_label_zh(name.removeprefix('get_'))}相关数据。"
        if name.startswith("list_"):
            return f"列出{self._action_label_zh(name.removeprefix('list_'))}数据集合。"
        if name.startswith("create_"):
            return f"创建{self._action_label_zh(name.removeprefix('create_'))}。"
        if name.startswith("build_"):
            return f"构建{self._action_label_zh(name.removeprefix('build_'))}。"
        return ""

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
                    token_usage=self.trace_service.usage_from_response(response),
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
            "可选模块：Entry, API, Frontend, Service, Agent, Tool, Schema, Storage, Core, MCP, Static, Example, Test, Other。"
            "优先级规则：测试文件/测试目录归 Test；docs_src/examples/tutorial/docs 归 Example，即使里面演示了 FastAPI；"
            "routes/controllers/endpoints/api 且暴露 HTTP 入口归 API；Pydantic 请求响应模型归 Schema；"
            "React/Vue/Svelte 组件、页面、hooks 归 Frontend；静态资源归 Static；业务逻辑类或 *Service 归 Service。"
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
            "Frontend": 78,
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
