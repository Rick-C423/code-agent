"""工作流配置服务模块：管理可编辑的提示词、工具路由和调试展示配置。"""

import json
from copy import deepcopy
from pathlib import Path
from typing import Any

from app.core.config import get_settings


DEFAULT_WORKFLOW_CONFIG: dict[str, Any] = {
    "system_prompt": "你是代码仓库分析助手，请严格基于工具结果回答，并引用文件路径。说明结论对当前工作流的影响：是否证据足够、是否需要继续检索、是否存在配置或仓库分析阻塞。",
    "temperature": 0.2,
    "task_routes": {
        "report": ["report"],
        "tech_stack": ["tech_stack", "config_files"],
        "startup": ["readme", "config_files", "search"],
        "module_location": ["search", "rag"],
        "code_qa": ["rag", "search"],
    },
    "disabled_tools": [],
    "tool_descriptions": {
        "tech_stack": "读取或重新检测仓库技术栈。",
        "config_files": "读取依赖、配置和环境示例文件。",
        "readme": "读取 README 作为启动和项目说明证据。",
        "search": "按关键字、类、函数或配置键搜索代码。",
        "rag": "使用 Embedding/FAISS 召回相关代码片段。",
        "report": "生成或读取仓库 Markdown 分析报告。",
    },
}


class WorkflowConfigService:
    """工作流配置服务：读写可由界面修改的提示词和工具路由。"""

    def __init__(self, config_path: Path | None = None) -> None:
        """初始化配置文件路径。"""
        settings = get_settings()
        self.config_path = config_path or settings.artifact_base_dir / "workflow_config.json"

    def get_config(self) -> dict[str, Any]:
        """读取当前工作流配置，不存在时返回默认配置。"""
        if not self.config_path.exists():
            return deepcopy(DEFAULT_WORKFLOW_CONFIG)
        try:
            data = json.loads(self.config_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            data = {}
        return self._merge_defaults(data)

    def update_config(self, payload: dict[str, Any]) -> dict[str, Any]:
        """保存新的工作流配置，并用默认值补齐缺失字段。"""
        config = self._merge_defaults(payload)
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        self.config_path.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
        return config

    def _merge_defaults(self, data: dict[str, Any]) -> dict[str, Any]:
        """将用户配置与默认配置合并，避免配置文件缺字段导致工作流不可用。"""
        config = deepcopy(DEFAULT_WORKFLOW_CONFIG)
        for key, value in data.items():
            if key == "task_routes" and isinstance(value, dict):
                config["task_routes"].update(value)
            elif key == "tool_descriptions" and isinstance(value, dict):
                config["tool_descriptions"].update(value)
            elif key in config:
                config[key] = value
        if not isinstance(config["disabled_tools"], list):
            config["disabled_tools"] = []
        if not isinstance(config["temperature"], (int, float)):
            config["temperature"] = DEFAULT_WORKFLOW_CONFIG["temperature"]
        return config
