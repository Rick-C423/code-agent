"""服务层模块：承载仓库导入、扫描、检索、索引、报告和配置等核心业务。"""

import json
from datetime import datetime
from pathlib import Path

from sqlmodel import Session

from app.core.config import get_settings
from app.services.code_map_service import CodeMapService
from app.services.file_service import FileService
from app.services.scan_service import ScanService
from app.services.search_service import SearchService
from app.storage.models import ReportRecord, RepoRecord


class ReportService:
    """报告服务：把目录树、技术栈、代码地图和符号渲染为 Markdown 报告。"""
    def __init__(self, session: Session) -> None:
        """初始化对象依赖和运行时状态。"""
        self.session = session
        self.settings = get_settings()
        self.code_map_service = CodeMapService()
        self.scan_service = ScanService()
        self.file_service = FileService()
        self.search_service = SearchService()

    def generate_full_report(self, record: RepoRecord) -> ReportRecord:
        """函数：处理与其名称对应的业务逻辑，并返回结构化结果。"""
        repo_path = Path(record.path)
        tech_stack = json.loads(record.tech_stack_json or "{}")
        tree = json.loads(record.tree_json or "{}")
        core_dirs = self.scan_service.core_directories(repo_path)
        architecture = self.scan_service.detect_architecture(repo_path)
        readme = self.file_service.read_readme(repo_path)
        startup = self._startup_hints(repo_path, readme["content"] if readme else "")
        code_map = self.code_map_service.build_code_map(repo_path, top_files=12)

        content = self._render_markdown(record, tech_stack, tree, core_dirs, architecture, startup, readme, code_map)
        report_dir = self.settings.report_base_dir / record.repo_id
        report_dir.mkdir(parents=True, exist_ok=True)
        report_path = report_dir / "analysis.md"
        report_path.write_text(content, encoding="utf-8")

        report = ReportRecord(repo_id=record.repo_id, report_path=str(report_path), content=content)
        self.session.add(report)
        self.session.commit()
        self.session.refresh(report)
        return report

    def _render_markdown(
        self,
        record: RepoRecord,
        tech_stack: dict,
        tree: dict,
        core_dirs: list[dict],
        architecture: list[str],
        startup: list[str],
        readme: dict | None,
        code_map: dict,
    ) -> str:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        tree_lines = "\n".join(self.scan_service.tree_lines(tree, limit=90))
        core_lines = "\n".join(f"- `{item['path']}`: {item['role']}" for item in core_dirs) or "- 暂未识别明显核心目录"
        tech_lines = "\n".join(
            f"- {key}: {', '.join(value) if value else '未识别'}"
            for key, value in tech_stack.items()
            if key != "evidence"
        )
        startup_lines = "\n".join(f"- {item}" for item in startup) or "- 暂未发现明确启动方式"
        readme_summary = (readme["content"][:800] if readme else "未找到 README。").strip()
        code_map_lines = self._render_code_map_section(code_map)
        symbol_lines = self._render_symbol_section(code_map)
        reading_order_lines = self._render_reading_order_section(code_map)

        return f"""# {record.name} 项目分析报告

生成时间：{datetime.now().isoformat(timespec="seconds")}

## 项目简介

来源：`{record.source}`

README 摘要：

```text
{readme_summary}
```

## 技术栈分析

{tech_lines}

证据文件：{", ".join(tech_stack.get("evidence", [])) or "暂无"}

## 目录结构说明

```text
{tree_lines}
```

## 核心模块说明

{core_lines}

## 代码价值地图

{code_map_lines}

## 核心类与方法说明

{symbol_lines}

## 阅读顺序建议

{reading_order_lines}

## 架构模式判断

{", ".join(architecture)}

## 启动方式

{startup_lines}

## 配置说明

优先查看 `.env.example`、`application.yml`、`application.properties`、`docker-compose.yml`、`pyproject.toml`、`package.json`、`pom.xml` 等配置或依赖文件。

## 主要业务流程

第一版基于目录、README 和代码搜索做静态分析。建议进一步围绕 controller/api、service、repository/model 目录追踪入口到数据访问链路。

## 代码亮点

- 已识别核心目录和技术栈，可快速定位项目结构。
- 可结合 `/chat` 对具体功能进行检索式追问。

## 潜在问题

- 静态规则无法完全替代人工架构判断。
- 未配置 LLM/Embedding 时，RAG 和生成式分析能力会受限。

## 二次开发建议

- 先从启动方式、配置文件和核心 API 入口入手。
- 对认证、数据库、中间件和部署配置建立专项索引。
- 为高频问题沉淀项目知识库和固定分析模板。
"""

    def _render_code_map_section(self, code_map: dict) -> str:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        lines = [
            f"- 文件数：{code_map['summary']['total_files']}",
            f"- 类数量：{code_map['summary']['total_classes']}",
            f"- 函数/方法数量：{code_map['summary']['total_functions']}",
            f"- 分析模式：{code_map['summary']['explanation']}",
            "",
        ]
        for item in code_map["top_files"][:12]:
            lines.append(f"- `{item['path']}` [{item['module']}]: {item['value']}")
        return "\n".join(lines)

    def _render_symbol_section(self, code_map: dict) -> str:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        lines = []
        for file_summary in code_map["top_files"][:8]:
            file_symbols = []
            for cls in file_summary["classes"][:3]:
                file_symbols.append(f"{cls['name']} - {cls['role']}")
                for method in cls.get("methods", [])[:3]:
                    file_symbols.append(f"{cls['name']}.{method['name']} - {method['role']}")
            for function in file_summary["functions"][:4]:
                file_symbols.append(f"{function['name']} - {function['role']}")
            if file_symbols:
                lines.append(f"### `{file_summary['path']}`")
                lines.extend(f"- {symbol}" for symbol in file_symbols[:10])
                lines.append("")
        return "\n".join(lines).strip() or "- 暂未识别核心类与方法"

    def _render_reading_order_section(self, code_map: dict) -> str:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        order = self.code_map_service.reading_order(code_map["files"])
        if not order:
            return "- 暂未生成阅读顺序"
        return "\n".join(f"{idx}. `{item['path']}`：{item['reason']}" for idx, item in enumerate(order, start=1))

    def _startup_hints(self, repo_path: Path, readme_text: str) -> list[str]:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        hints = []
        lower_readme = readme_text.lower()
        if "uvicorn" in lower_readme or (repo_path / "app" / "main.py").exists():
            hints.append("Python/FastAPI 项目通常可尝试 `uvicorn app.main:app --reload`。")
        if (repo_path / "package.json").exists():
            hints.append("Node 项目可先查看 `package.json` scripts，常见命令是 `npm install` 后 `npm run dev`。")
        if (repo_path / "pom.xml").exists():
            hints.append("Maven 项目可尝试 `mvn spring-boot:run` 或查看 README 中的启动命令。")
        if (repo_path / "build.gradle").exists():
            hints.append("Gradle 项目可尝试 `./gradlew bootRun` 或 `gradle bootRun`。")
        if (repo_path / "docker-compose.yml").exists() or (repo_path / "docker-compose.yaml").exists():
            hints.append("存在 Docker Compose 配置，可尝试 `docker compose up`。")
        for line in readme_text.splitlines():
            if any(token in line.lower() for token in ("run", "start", "启动", "安装", "install")):
                hints.append(f"README 线索：{line.strip()[:180]}")
                if len(hints) >= 8:
                    break
        return hints[:10]
