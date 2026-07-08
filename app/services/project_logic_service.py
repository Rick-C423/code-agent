"""项目逻辑理解服务模块：逐文件建立阅读档案，并归纳项目运行脉络。"""

import json
import time
from pathlib import Path
from typing import Any

from openai import OpenAI

from app.core.config import get_settings
from app.services.artifact_service import SCHEMA_VERSION
from app.services.file_service import FileService
from app.services.llm_trace_service import LLMTraceService
from app.services.scan_service import ScanService


class ProjectLogicService:
    """项目逻辑理解服务：把代码地图进一步整理为运行逻辑、文件档案和关系图。"""

    def __init__(self) -> None:
        """初始化模型配置、文件读取器和 Trace 记录器。"""
        self.settings = get_settings()
        self.file_service = FileService()
        self.trace_service = LLMTraceService()
        self.scan_service = ScanService()

    def build_project_logic(self, repo_id: str, repo_path: Path, code_map: dict, tech_stack: dict) -> dict:
        """生成项目逻辑档案，优先使用 LLM 深度阅读，失败时保留规则版结果。"""
        files = self._select_files(code_map.get("files", []))
        file_notes = [self._rule_file_note(file_summary) for file_summary in files]
        logic = self._rule_project_logic(file_notes, tech_stack)
        llm_result = self._llm_understand_project(repo_id, file_notes, tech_stack)
        if llm_result:
            file_note_updates = {item.get("path"): item for item in llm_result.get("file_notes", [])}
            for note in file_notes:
                update = file_note_updates.get(note["path"])
                if update:
                    note.update(
                        {
                            "llm_summary": update.get("summary", note["llm_summary"]),
                            "runtime_role": update.get("runtime_role", note["runtime_role"]),
                            "key_evidence": update.get("evidence", note["key_evidence"]),
                            "confidence": update.get("confidence", note["confidence"]),
                            "source": "llm",
                        }
                    )
            logic.update(
                {
                    "source": "llm",
                    "overview": llm_result.get("overview", logic["overview"]),
                    "runtime_steps": llm_result.get("runtime_steps", logic["runtime_steps"]),
                    "risks_or_unknowns": llm_result.get("risks_or_unknowns", logic["risks_or_unknowns"]),
                    "recommended_reading_order": llm_result.get(
                        "recommended_reading_order",
                        logic["recommended_reading_order"],
                    ),
                }
            )
        return {
            "schema_version": SCHEMA_VERSION,
            "repo_id": repo_id,
            "source": logic["source"],
            "overview": logic["overview"],
            "runtime_steps": logic["runtime_steps"],
            "file_notes": file_notes,
            "edges": self._build_edges(file_notes),
            "recommended_reading_order": logic["recommended_reading_order"],
            "risks_or_unknowns": logic["risks_or_unknowns"],
        }

    def enrich_with_code_map(self, project_logic: dict, code_map: dict) -> dict:
        """用代码地图为已有项目逻辑档案补充类、函数和方法明细。"""
        files_by_path = {item.get("path"): item for item in code_map.get("files", [])}
        file_notes = []
        for note in project_logic.get("file_notes", []):
            file_summary = files_by_path.get(note.get("path"))
            if not file_summary:
                file_notes.append(note)
                continue
            enriched = dict(note)
            enriched["symbol_details"] = self._symbol_details(file_summary)
            if not enriched.get("symbols"):
                enriched["symbols"] = [item["name"] for item in enriched["symbol_details"][:12]]
            file_notes.append(enriched)
        return {**project_logic, "file_notes": file_notes}

    def exclude_generated_paths(self, project_logic: dict) -> dict:
        """过滤旧项目逻辑档案中误扫进来的本地缓存仓库或分析产物路径。"""
        file_notes = [
            note
            for note in project_logic.get("file_notes", [])
            if not self.scan_service.is_generated_relative_path(note.get("path", ""))
        ]
        valid_paths = {note.get("path") for note in file_notes}
        edges = [
            edge
            for edge in project_logic.get("edges", [])
            if edge.get("source") in valid_paths and edge.get("target") in valid_paths
        ]
        reading_order = [
            path
            for path in project_logic.get("recommended_reading_order", [])
            if not self.scan_service.is_generated_relative_path(path)
        ]
        runtime_steps = []
        for step in project_logic.get("runtime_steps", []):
            step_copy = dict(step)
            if isinstance(step_copy.get("evidence"), list):
                step_copy["evidence"] = [
                    path
                    for path in step_copy["evidence"]
                    if not self.scan_service.is_generated_relative_path(path)
                ]
            runtime_steps.append(step_copy)
        risks = [
            item
            for item in project_logic.get("risks_or_unknowns", [])
            if not self._mentions_generated_path(str(item))
        ]
        return {
            **project_logic,
            "runtime_steps": runtime_steps,
            "file_notes": file_notes,
            "edges": edges,
            "recommended_reading_order": reading_order,
            "risks_or_unknowns": risks,
        }

    def _mentions_generated_path(self, text: str) -> bool:
        """判断自由文本里是否提到了应排除的生成目录。"""
        normalized = text.replace("\\", "/").lower()
        return any(
            "/".join(prefix) in normalized
            for prefix in (
                ("data", "repos"),
                ("data", "artifacts"),
                ("data", "indexes"),
                ("data", "reports"),
            )
        )

    def _select_files(self, files: list[dict], limit: int = 40) -> list[dict]:
        """选择最适合阅读项目运行逻辑的核心文件。"""
        module_weight = {
            "Entry": 100,
            "API": 90,
            "Service": 85,
            "Agent": 80,
            "Tool": 70,
            "Storage": 65,
            "Core": 60,
            "Schema": 45,
            "MCP": 45,
            "Static": 35,
            "Example": 20,
            "Test": 15,
            "Other": 5,
        }
        return sorted(
            files,
            key=lambda item: (
                module_weight.get(item.get("module", "Other"), 0),
                item.get("symbol_count", 0),
                -len(item.get("path", "")),
            ),
            reverse=True,
        )[:limit]

    def _rule_file_note(self, file_summary: dict) -> dict:
        """根据代码地图生成文件级阅读档案。"""
        symbol_details = self._symbol_details(file_summary)
        symbols = [item["name"] for item in symbol_details[:12]]
        return {
            "path": file_summary["path"],
            "module": file_summary["module"],
            "runtime_role": file_summary.get("role", ""),
            "rule_summary": file_summary.get("value", ""),
            "llm_summary": file_summary.get("value", ""),
            "imports": file_summary.get("imports", [])[:16],
            "symbols": symbols,
            "symbol_details": symbol_details,
            "key_evidence": file_summary.get("key_snippets", [])[:8],
            "confidence": file_summary.get("classification_confidence", 0.7),
            "source": file_summary.get("classification_source", "rule"),
        }

    def _symbol_details(self, file_summary: dict) -> list[dict]:
        """从代码地图中提取面向阅读的关键类、函数和方法。"""
        details = []
        for cls in file_summary.get("classes", [])[:8]:
            details.append(
                {
                    "name": cls.get("name", ""),
                    "kind": "class",
                    "line": cls.get("line", 0),
                    "role": cls.get("role", ""),
                }
            )
            for method in cls.get("methods", [])[:12]:
                details.append(
                    {
                        "name": f"{cls.get('name', '')}.{method.get('name', '')}",
                        "kind": "method",
                        "line": method.get("line", 0),
                        "role": method.get("role", ""),
                    }
                )
        for function in file_summary.get("functions", [])[:16]:
            details.append(
                {
                    "name": function.get("name", ""),
                    "kind": "function",
                    "line": function.get("line", 0),
                    "role": function.get("role", ""),
                }
            )
        return [item for item in details if item["name"]][:24]

    def _rule_project_logic(self, file_notes: list[dict], tech_stack: dict) -> dict:
        """在没有 LLM 时生成可用的规则版项目运行逻辑。"""
        modules = sorted({note["module"] for note in file_notes})
        overview = (
            "项目逻辑档案基于静态代码地图生成：先从入口文件进入 API 层，再委托服务层完成仓库分析、"
            "索引、报告和智能体问答；前端通过静态页面调用后端接口。"
        )
        runtime_steps = []
        if "Entry" in modules:
            runtime_steps.append({"step": "应用启动", "description": "入口文件初始化 Web 应用、生命周期和路由。"})
        if "API" in modules:
            runtime_steps.append({"step": "请求进入", "description": "API 路由接收前端或外部调用，并转交服务层。"})
        if "Service" in modules:
            runtime_steps.append({"step": "业务分析", "description": "服务层执行仓库扫描、技术栈识别、代码地图、索引和报告生成。"})
        if "Agent" in modules:
            runtime_steps.append({"step": "智能问答", "description": "Agent 规划问题、选择工具、收集证据并生成回答。"})
        if "Storage" in modules:
            runtime_steps.append({"step": "状态持久化", "description": "数据库和 artifact 文件保存仓库记录、运行记录和分析产物。"})
        return {
            "source": "rule",
            "overview": overview,
            "runtime_steps": runtime_steps,
            "recommended_reading_order": [note["path"] for note in file_notes[:15]],
            "risks_or_unknowns": ["未配置 LLM 时只能生成静态规则版项目逻辑，复杂动态调用可能遗漏。"],
        }

    def _build_edges(self, file_notes: list[dict]) -> list[dict]:
        """根据模块职责生成粗粒度文件关系。"""
        first_by_module: dict[str, str] = {}
        for note in file_notes:
            first_by_module.setdefault(note["module"], note["path"])
        module_edges = [
            ("Entry", "API", "入口注册 API 路由"),
            ("Entry", "Static", "入口托管前端静态页面"),
            ("API", "Service", "API 调用服务层完成业务"),
            ("Service", "Storage", "服务层读写数据库状态"),
            ("Service", "Agent", "分析产物进入智能体问答流程"),
            ("Agent", "Tool", "智能体通过工具访问服务能力"),
            ("Tool", "Service", "工具封装服务层能力"),
            ("Service", "Core", "服务层依赖配置和异常定义"),
        ]
        edges = []
        for source_module, target_module, reason in module_edges:
            if source_module in first_by_module and target_module in first_by_module:
                edges.append(
                    {
                        "source": first_by_module[source_module],
                        "target": first_by_module[target_module],
                        "reason": reason,
                    }
                )
        return edges

    def _llm_understand_project(
        self,
        repo_id: str,
        file_notes: list[dict],
        tech_stack: dict,
    ) -> dict[str, Any] | None:
        """调用 LLM 阅读核心文件档案，生成项目运行逻辑。"""
        if not self.settings.llm_api_key:
            return None
        compact_notes = [
            {
                "path": note["path"],
                "module": note["module"],
                "runtime_role": note["runtime_role"],
                "symbols": note["symbols"][:12],
                "symbol_details": note.get("symbol_details", [])[:12],
                "imports": note["imports"][:12],
                "evidence": note["key_evidence"][:6],
            }
            for note in file_notes[:35]
        ]
        messages = [
            {
                "role": "system",
                "content": (
                    "你是资深代码架构分析师。请基于给定文件档案理解项目运行逻辑，"
                    "不要编造不存在的文件或调用。请描述具体能力，例如“创建异步分析任务”、"
                    "“读取代码地图”、“生成报告”，不要只写“暴露应用能力”或“处理请求”。"
                    "返回严格 JSON。"
                ),
            },
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "repo_id": repo_id,
                        "tech_stack": tech_stack,
                        "file_notes": compact_notes,
                        "required_json_shape": {
                            "overview": "项目整体运行逻辑中文总结",
                            "runtime_steps": [{"step": "阶段名", "description": "该阶段做什么", "evidence": ["path"]}],
                            "file_notes": [
                                {
                                    "path": "文件路径",
                                    "summary": "该文件提供的具体能力，点名关键接口/方法做什么",
                                    "runtime_role": "运行职责，写成具体能力短语",
                                    "evidence": ["证据片段"],
                                    "confidence": 0.0,
                                }
                            ],
                            "recommended_reading_order": ["path"],
                            "risks_or_unknowns": ["仍不确定的点"],
                        },
                    },
                    ensure_ascii=False,
                ),
            },
        ]
        started = time.perf_counter()
        try:
            client = OpenAI(api_key=self.settings.llm_api_key, base_url=self.settings.llm_base_url, timeout=90)
            response = client.chat.completions.create(
                model=self.settings.llm_model,
                messages=messages,
                temperature=0,
            )
            content = response.choices[0].message.content or ""
            self.trace_service.record(
                trace_type="project_logic_understanding",
                provider="openai-compatible",
                model=self.settings.llm_model,
                base_url=self.settings.llm_base_url,
                messages=messages,
                response={"content": content},
                token_usage=self.trace_service.usage_from_response(response),
                repo_id=repo_id,
                task_type="project_logic",
                started_at=started,
            )
            return self._parse_json(content)
        except Exception as exc:
            self.trace_service.record(
                trace_type="project_logic_understanding",
                provider="openai-compatible",
                model=self.settings.llm_model,
                base_url=self.settings.llm_base_url,
                messages=messages,
                error=str(exc),
                repo_id=repo_id,
                task_type="project_logic",
                started_at=started,
            )
            return None

    def _parse_json(self, content: str) -> dict[str, Any] | None:
        """解析模型返回 JSON，兼容少量额外包裹文本。"""
        try:
            data = json.loads(content)
        except json.JSONDecodeError:
            start = content.find("{")
            end = content.rfind("}")
            if start == -1 or end == -1 or end <= start:
                return None
            try:
                data = json.loads(content[start : end + 1])
            except json.JSONDecodeError:
                return None
        return data if isinstance(data, dict) else None
