"""服务层模块：承载仓库导入、扫描、检索、索引、报告和配置等核心业务。"""

import json
import re
from pathlib import Path

from app.services.scan_service import IGNORED_DIRS


class TechDetectService:
    """TechDetectService 类：封装与其名称对应的业务数据、状态或行为。"""
    def detect(self, repo_path: Path) -> dict:
        """检测函数：根据文件名、依赖、源码和配置线索推断目标信息。"""
        project_files = self._iter_project_files(repo_path)
        files: dict[str, Path] = {}
        for path in project_files:
            name = path.name.lower()
            if name not in files or path.parent == repo_path:
                files[name] = path
        tech = {
            "languages": [],
            "backend_frameworks": [],
            "frontend_frameworks": [],
            "databases": [],
            "middleware": [],
            "build_tools": [],
            "deployment": [],
            "evidence": [],
        }

        self._detect_by_files(project_files, files, tech)
        self._detect_python(files, tech)
        self._detect_node(files, tech)
        self._detect_java(files, tech)
        self._detect_config(files, tech)
        return {key: self._unique(value) if isinstance(value, list) else value for key, value in tech.items()}

    def _iter_project_files(self, repo_path: Path) -> list[Path]:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        return [
            path
            for path in repo_path.rglob("*")
            if path.is_file() and not any(part in IGNORED_DIRS for part in path.parts)
        ]

    def _detect_by_files(self, project_files: list[Path], files: dict[str, Path], tech: dict) -> None:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        suffix_counts: dict[str, int] = {}
        for path in project_files:
            suffix_counts[path.suffix.lower()] = suffix_counts.get(path.suffix.lower(), 0) + 1
        language_map = {
            ".py": "Python",
            ".java": "Java",
            ".js": "JavaScript",
            ".jsx": "JavaScript",
            ".ts": "TypeScript",
            ".tsx": "TypeScript",
            ".go": "Go",
            ".rs": "Rust",
            ".php": "PHP",
            ".rb": "Ruby",
            ".cs": "C#",
        }
        for suffix, language in language_map.items():
            if suffix_counts.get(suffix, 0):
                tech["languages"].append(language)

        if "dockerfile" in files:
            tech["deployment"].append("Docker")
            tech["evidence"].append("Dockerfile")
        if "docker-compose.yml" in files or "docker-compose.yaml" in files:
            tech["deployment"].append("Docker Compose")
            tech["evidence"].append("docker-compose.yml")

    def _detect_python(self, files: dict[str, Path], tech: dict) -> None:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        content = ""
        for name in ("requirements.txt", "pyproject.toml"):
            if name in files:
                content += self._read(files[name]).lower()
                tech["languages"].append("Python")
                tech["evidence"].append(name)
        package_rules = {
            "fastapi": ("backend_frameworks", "FastAPI"),
            "flask": ("backend_frameworks", "Flask"),
            "django": ("backend_frameworks", "Django"),
            "langchain": ("middleware", "LangChain"),
            "langgraph": ("middleware", "LangGraph"),
            "sqlalchemy": ("middleware", "SQLAlchemy"),
            "sqlmodel": ("middleware", "SQLModel"),
            "faiss": ("middleware", "FAISS"),
            "uvicorn": ("deployment", "Uvicorn"),
        }
        for token, (bucket, value) in package_rules.items():
            if token in content:
                tech[bucket].append(value)

    def _detect_node(self, files: dict[str, Path], tech: dict) -> None:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        package = files.get("package.json")
        if not package:
            return
        tech["languages"].append("Node.js")
        tech["evidence"].append("package.json")
        try:
            data = json.loads(self._read(package))
        except json.JSONDecodeError:
            data = {}
        deps = {**data.get("dependencies", {}), **data.get("devDependencies", {})}
        rules = {
            "react": ("frontend_frameworks", "React"),
            "vue": ("frontend_frameworks", "Vue"),
            "next": ("frontend_frameworks", "Next.js"),
            "vite": ("build_tools", "Vite"),
            "express": ("backend_frameworks", "Express"),
            "nestjs": ("backend_frameworks", "NestJS"),
            "typeorm": ("middleware", "TypeORM"),
            "prisma": ("middleware", "Prisma"),
        }
        for dep, (bucket, value) in rules.items():
            if dep in deps or f"@{dep}/" in " ".join(deps):
                tech[bucket].append(value)
        if "scripts" in data:
            tech["build_tools"].append("npm scripts")

    def _detect_java(self, files: dict[str, Path], tech: dict) -> None:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        for name in ("pom.xml", "build.gradle", "settings.gradle"):
            if name in files:
                text = self._read(files[name]).lower()
                tech["languages"].append("Java")
                tech["evidence"].append(name)
                if name == "pom.xml":
                    tech["build_tools"].append("Maven")
                if "gradle" in name:
                    tech["build_tools"].append("Gradle")
                if "spring-boot" in text:
                    tech["backend_frameworks"].append("Spring Boot")
                if "mybatis" in text:
                    tech["middleware"].append("MyBatis")
                if "spring-security" in text:
                    tech["middleware"].append("Spring Security")

    def _detect_config(self, files: dict[str, Path], tech: dict) -> None:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        config_names = [
            "application.yml",
            "application.yaml",
            "application.properties",
            ".env.example",
            "docker-compose.yml",
            "docker-compose.yaml",
        ]
        text = "\n".join(self._read(files[name]).lower() for name in config_names if name in files)
        if not text:
            return
        rules = {
            "mysql": ("databases", "MySQL"),
            "postgres": ("databases", "PostgreSQL"),
            "mongodb": ("databases", "MongoDB"),
            "redis": ("middleware", "Redis"),
            "rabbitmq": ("middleware", "RabbitMQ"),
            "kafka": ("middleware", "Kafka"),
            "elasticsearch": ("middleware", "Elasticsearch"),
            "spring.datasource": ("databases", "SQL datasource"),
        }
        for token, (bucket, value) in rules.items():
            if token in text:
                tech[bucket].append(value)

    def _read(self, path: Path) -> str:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        try:
            return path.read_text(encoding="utf-8", errors="replace")[:100_000]
        except OSError:
            return ""

    def _unique(self, values: list) -> list:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        seen = set()
        unique = []
        for value in values:
            key = json.dumps(value, ensure_ascii=False, sort_keys=True) if isinstance(value, dict) else value
            if key not in seen:
                seen.add(key)
                unique.append(value)
        return unique


def extract_dependency_names(text: str) -> list[str]:
    """函数：处理与其名称对应的业务逻辑，并返回结构化结果。"""
    return sorted(set(re.findall(r"^[a-zA-Z0-9_.-]+", text, flags=re.MULTILINE)))
