"""LangGraph 智能体模块：组织规划、路由、工具执行、反思和回答流程。"""

import json
import re
import time
from pathlib import Path

from openai import OpenAI
from sqlmodel import Session

from app.agent.router import classify_task, route_tools
from app.agent.state import AgentState
from app.core.config import get_settings
from app.core.exceptions import AppError
from app.services.file_service import FileService
from app.services.index_service import IndexService
from app.services.llm_trace_service import LLMTraceService
from app.services.report_service import ReportService
from app.services.repo_service import RepoService
from app.services.search_service import SearchService
from app.services.tech_detect_service import TechDetectService
from app.services.workflow_config_service import WorkflowConfigService
from app.storage.models import ChatHistory


class AgentNodes:
    """LangGraph 节点集合：封装智能问答流程中每一步的状态转换。"""
    def __init__(self, session: Session) -> None:
        """初始化对象依赖和运行时状态。"""
        self.session = session
        self.settings = get_settings()
        self.repo_service = RepoService(session)
        self.file_service = FileService()
        self.search_service = SearchService()
        self.tech_service = TechDetectService()
        self.index_service = IndexService()
        self.report_service = ReportService(session)
        self.trace_service = LLMTraceService()
        self.workflow_config_service = WorkflowConfigService()
        self.workflow_config = self.workflow_config_service.get_config()

    def planner_node(self, state: AgentState) -> AgentState:
        """函数：处理与其名称对应的业务逻辑，并返回结构化结果。"""
        task_type = classify_task(state["question"])
        next_state = {**state, "task_type": task_type}
        return self._append_debug(
            next_state,
            node="planner",
            status="completed",
            input={"question": state["question"]},
            output={"task_type": task_type},
            impact=f"问题被归类为 {task_type}，后续路由会据此选择工具。",
        )

    def router_node(self, state: AgentState) -> AgentState:
        """函数：处理与其名称对应的业务逻辑，并返回结构化结果。"""
        selected_tools = route_tools(state["task_type"], self.workflow_config)
        next_state = {**state, "selected_tools": selected_tools}
        return self._append_debug(
            next_state,
            node="router",
            status="completed",
            input={
                "task_type": state["task_type"],
                "task_routes": self.workflow_config.get("task_routes", {}),
                "disabled_tools": self.workflow_config.get("disabled_tools", []),
            },
            output={"selected_tools": selected_tools},
            impact="工具选择会直接决定后续可用证据；如果这里为空，回答阶段只能提示证据不足。",
        )

    def tool_executor_node(self, state: AgentState) -> AgentState:
        """函数：处理与其名称对应的业务逻辑，并返回结构化结果。"""
        record = self.repo_service.get_record(state["repo_id"])
        repo_path = Path(record.path)
        question = state["question"]
        results: dict = {}
        references: list[dict] = []
        tool_calls: list[dict] = []
        preflight_errors = self._preflight_repo(record, repo_path)
        if preflight_errors:
            next_state = {
                **state,
                "tool_results": {"preflight": {"errors": preflight_errors}},
                "references": [],
                "evidence_ready": False,
            }
            return self._append_debug(
                next_state,
                node="tool_executor",
                status="failed",
                input={"repo_id": state["repo_id"], "selected_tools": state.get("selected_tools", [])},
                output={"preflight_errors": preflight_errors, "evidence_ready": False},
                impact="仓库预检失败，后续回答节点会返回阻塞原因，不会调用 LLM。",
            )

        for tool in state.get("selected_tools", []):
            tool_call = {"tool": tool, "status": "ok", "input": {"question": question}}
            try:
                if tool == "tech_stack":
                    results[tool] = json.loads(record.tech_stack_json or "{}") or self.tech_service.detect(repo_path)
                elif tool == "config_files":
                    results[tool] = self.file_service.read_important_files(repo_path, max_files=12)
                    references.extend({"path": item["path"], "source": "config"} for item in results[tool])
                elif tool == "readme":
                    results[tool] = self.file_service.read_readme(repo_path)
                    if results[tool]:
                        references.append({"path": results[tool]["path"], "source": "readme"})
                elif tool == "search":
                    keyword = self._extract_keyword(question)
                    search_hits = self.search_service.search_keyword(repo_path, keyword)
                    if not search_hits:
                        search_hits = self.search_service.search_class_or_function(repo_path, keyword)
                    if "配置" in question or "config" in question.lower():
                        search_hits.extend(self.search_service.search_config_key(repo_path, keyword))
                    results[tool] = search_hits[:20]
                    references.extend({"path": hit["path"], "source": "search"} for hit in results[tool])
                elif tool == "rag":
                    results[tool] = self.index_service.retrieve_context(record.repo_id, repo_path, question)
                    references.extend({"path": hit["path"], "source": "rag"} for hit in results[tool])
                elif tool == "report":
                    report = self.report_service.generate_full_report(record)
                    results[tool] = {"report_path": report.report_path, "content": report.content[:2_000]}
                    references.append({"path": report.report_path, "source": "report"})
                tool_call["output_summary"] = self._summarize_value(results.get(tool))
            except AppError as exc:
                results[tool] = {"error": exc.message}
                tool_call.update({"status": "failed", "error": exc.message})
            except Exception as exc:
                results[tool] = {"error": str(exc)}
                tool_call.update({"status": "failed", "error": str(exc)})
            tool_calls.append(tool_call)

        evidence_ready = self._has_effective_evidence(results, references)
        next_state = {
            **state,
            "tool_results": results,
            "references": self._dedupe_refs(references),
            "evidence_ready": evidence_ready,
        }
        return self._append_debug(
            next_state,
            node="tool_executor",
            status="completed" if evidence_ready else "warning",
            input={"repo_id": state["repo_id"], "selected_tools": state.get("selected_tools", [])},
            output={
                "tool_calls": tool_calls,
                "references": next_state["references"],
                "evidence_ready": evidence_ready,
            },
            impact="工具结果会成为回答依据；evidence_ready 为 false 时，回答阶段不会调用 LLM 猜测。",
        )

    def reflector_node(self, state: AgentState) -> AgentState:
        """函数：处理与其名称对应的业务逻辑，并返回结构化结果。"""
        enough = bool(state.get("evidence_ready"))
        reflection = "信息足够，可以回答。" if enough else "信息不足：没有有效仓库分析证据，禁止直接调用 LLM 猜测。"
        next_state = {**state, "reflection": reflection}
        return self._append_debug(
            next_state,
            node="reflector",
            status="completed" if enough else "warning",
            input={"evidence_ready": enough, "references": state.get("references", [])},
            output={"reflection": reflection},
            impact="反思结果决定回答节点是调用 LLM、使用本地确定性回答，还是返回证据不足提示。",
        )

    def answer_node(self, state: AgentState) -> AgentState:
        """函数：处理与其名称对应的业务逻辑，并返回结构化结果。"""
        trace_ids = list(state.get("llm_trace_ids", []))
        llm_messages = []
        if not state.get("evidence_ready"):
            answer = self._insufficient_evidence_answer(state)
            answer_mode = "insufficient_evidence"
        else:
            if self.settings.llm_api_key:
                answer, trace = self._llm_answer(state)
                answer_mode = "llm"
                if trace:
                    trace_ids.append(trace["trace_id"])
                    llm_messages = trace.get("messages", [])
            else:
                answer = self._deterministic_answer(state)
                answer_mode = "deterministic"
        record = ChatHistory(
            repo_id=state["repo_id"],
            question=state["question"],
            answer=answer,
            tools_json=json.dumps(state.get("selected_tools", []), ensure_ascii=False),
            references_json=json.dumps(state.get("references", []), ensure_ascii=False),
        )
        self.session.add(record)
        self.session.commit()
        next_state = {**state, "final_answer": answer, "llm_trace_ids": trace_ids}
        return self._append_debug(
            next_state,
            node="answer_generator",
            status="completed",
            input={
                "answer_mode": answer_mode,
                "reflection": state.get("reflection"),
                "llm_messages": llm_messages,
            },
            output={"answer_preview": answer[:1200], "llm_trace_ids": trace_ids},
            impact="最终回答会写入聊天历史；如果 trace_id 存在，可在 Monitor 的 LLM Trace 中查看完整提示词、响应和错误。",
        )

    def _preflight_repo(self, record, repo_path: Path) -> list[str]:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        errors = []
        if record.analysis_status != "completed":
            errors.append(f"Repository analysis status is `{record.analysis_status or 'unknown'}`, not `completed`.")
        if not repo_path.exists():
            errors.append(f"Repository path does not exist: {repo_path}")
            return errors
        if not any(path.name != ".git" for path in repo_path.iterdir()):
            errors.append(f"Repository path has no working files: {repo_path}")
        return errors

    def _has_effective_evidence(self, results: dict, references: list[dict]) -> bool:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        if references:
            return True
        for value in results.values():
            if self._value_has_evidence(value):
                return True
        return False

    def _value_has_evidence(self, value) -> bool:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        if isinstance(value, dict):
            if value.get("error"):
                return False
            for nested in value.values():
                if self._value_has_evidence(nested):
                    return True
            return False
        if isinstance(value, list):
            return any(self._value_has_evidence(item) for item in value)
        if isinstance(value, str):
            return bool(value.strip())
        return value is not None

    def _insufficient_evidence_answer(self, state: AgentState) -> str:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        results = state.get("tool_results", {})
        preflight_errors = results.get("preflight", {}).get("errors", [])
        lines = [
            "当前不能回答这个问题，因为还没有拿到有效的仓库分析证据。",
            "",
            "原因：",
        ]
        if preflight_errors:
            lines.extend(f"- {error}" for error in preflight_errors)
        else:
            lines.append("- 已调用工具，但工具结果为空，不能把空上下文直接交给 LLM 猜测。")
        lines.extend(
            [
                "",
                "请先完成以下任一步骤：",
                "- 在 Repository 中输入有效 Local Path 并点击 Analyze。",
                "- 或等待 GitHub URL 导入完成后再提问。",
                "- 如果 GitHub 导入失败，建议先手动 clone 到本地，再用 Local Path 分析。",
            ]
        )
        return "\n".join(lines)

    def _llm_answer(self, state: AgentState) -> tuple[str, dict | None]:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        client = OpenAI(api_key=self.settings.llm_api_key, base_url=self.settings.llm_base_url)
        content = json.dumps(
            {
                "question": state["question"],
                "task_type": state.get("task_type"),
                "tool_results": state.get("tool_results", {}),
                "reflection": state.get("reflection"),
            },
            ensure_ascii=False,
        )
        messages = [
            {"role": "system", "content": self.workflow_config.get("system_prompt", "")},
            {"role": "user", "content": content},
        ]
        started = time.perf_counter()
        try:
            response = client.chat.completions.create(
                model=self.settings.llm_model,
                messages=messages,
                temperature=float(self.workflow_config.get("temperature", 0.2)),
            )
            answer = response.choices[0].message.content or ""
            trace = self.trace_service.record(
                trace_type="chat_answer",
                provider="openai-compatible",
                model=self.settings.llm_model,
                base_url=self.settings.llm_base_url,
                messages=messages,
                response={"content": answer},
                token_usage=self.trace_service.usage_from_response(response),
                repo_id=state.get("repo_id", ""),
                task_type=state.get("task_type", ""),
                tools=state.get("selected_tools", []),
                started_at=started,
            )
            return answer, trace
        except Exception as exc:
            self.trace_service.record(
                trace_type="chat_answer",
                provider="openai-compatible",
                model=self.settings.llm_model,
                base_url=self.settings.llm_base_url,
                messages=messages,
                error=str(exc),
                repo_id=state.get("repo_id", ""),
                task_type=state.get("task_type", ""),
                tools=state.get("selected_tools", []),
                started_at=started,
            )
            raise

    def _deterministic_answer(self, state: AgentState) -> str:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        lines = [
            f"问题：{state['question']}",
            f"任务类型：{state.get('task_type', 'unknown')}",
            f"调用工具：{', '.join(state.get('selected_tools', [])) or '无'}",
            "",
        ]
        results = state.get("tool_results", {})
        if "tech_stack" in results:
            lines.append("技术栈识别结果：")
            for key, value in results["tech_stack"].items():
                if key != "evidence":
                    lines.append(f"- {key}: {', '.join(value) if value else '未识别'}")
        if "readme" in results and results["readme"]:
            lines.append(f"README：`{results['readme']['path']}` 中包含启动或项目说明线索。")
        if "config_files" in results and isinstance(results["config_files"], list):
            lines.append("关键配置/依赖文件：")
            for item in results["config_files"][:8]:
                lines.append(f"- `{item['path']}`")
        if "search" in results and isinstance(results["search"], list):
            lines.append("搜索命中：")
            for hit in results["search"][:8]:
                line = f":{hit.get('line')}" if hit.get("line") else ""
                snippet = hit.get("snippet") or hit.get("symbol") or hit.get("match") or ""
                lines.append(f"- `{hit['path']}{line}` {snippet}")
        if "rag" in results:
            if isinstance(results["rag"], list):
                lines.append("RAG 召回：")
                for hit in results["rag"][:5]:
                    lines.append(f"- `{hit['path']}:{hit.get('start_line')}` score={hit.get('score', 0):.3f}")
            elif isinstance(results["rag"], dict) and results["rag"].get("error"):
                lines.append(f"RAG 暂不可用：{results['rag']['error']}")
        if "report" in results:
            lines.append(f"报告已生成：`{results['report'].get('report_path')}`")
        lines.append("")
        lines.append("说明：当前未配置 `LLM_API_KEY`，以上为基于本地工具结果的确定性回答。")
        return "\n".join(lines)

    def _extract_keyword(self, question: str) -> str:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        tokens = re.findall(r"[A-Za-z_][\w_]{2,}|[\u4e00-\u9fff]{2,}", question)
        stop = {"这个项目", "在哪里", "怎么启动", "哪些技术", "实现", "配置", "接口", "核心"}
        for token in tokens:
            if token not in stop:
                return token
        return question.strip()[:40]

    def _dedupe_refs(self, refs: list[dict]) -> list[dict]:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        seen = set()
        result = []
        for ref in refs:
            key = (ref.get("path"), ref.get("source"))
            if key not in seen:
                seen.add(key)
                result.append(ref)
        return result[:20]

    def _append_debug(
        self,
        state: AgentState,
        *,
        node: str,
        status: str,
        input: dict,
        output: dict,
        impact: str,
    ) -> AgentState:
        """把节点输入、输出和影响说明追加到前端可展示的调试链路。"""
        workflow_debug = list(state.get("workflow_debug", []))
        workflow_debug.append(
            {
                "node": node,
                "status": status,
                "input": input,
                "output": output,
                "impact": impact,
            }
        )
        return {**state, "workflow_debug": workflow_debug}

    def _summarize_value(self, value) -> dict:
        """生成工具结果摘要，避免把过大的完整结果塞进工作流节点卡片。"""
        if isinstance(value, list):
            sample = value[:3]
            return {"type": "list", "count": len(value), "sample": sample}
        if isinstance(value, dict):
            if value.get("error"):
                return {"type": "error", "error": value["error"]}
            keys = list(value.keys())
            return {"type": "dict", "keys": keys[:12], "size": len(keys)}
        if isinstance(value, str):
            return {"type": "text", "length": len(value), "preview": value[:300]}
        return {"type": type(value).__name__, "value": value}
