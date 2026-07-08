"""服务层模块：承载仓库导入、扫描、检索、索引、报告和配置等核心业务。"""

from pathlib import Path

from app.core.config import get_settings

IGNORED_DIRS = {
    ".git",
    ".hg",
    ".svn",
    ".idea",
    ".vscode",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "node_modules",
    "dist",
    "build",
    "target",
    "venv",
    ".venv",
    "env",
    ".next",
    ".nuxt",
    "coverage",
}

GENERATED_RELATIVE_PREFIXES = {
    ("data", "repos"),
    ("data", "artifacts"),
    ("data", "indexes"),
    ("data", "reports"),
}

CORE_DIR_NAMES = {
    "src",
    "app",
    "api",
    "controller",
    "controllers",
    "service",
    "services",
    "repository",
    "repositories",
    "mapper",
    "model",
    "models",
    "entity",
    "entities",
    "config",
    "utils",
    "tests",
    "test",
    "docs",
}

TEXT_EXTENSIONS = {
    ".py",
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".java",
    ".kt",
    ".go",
    ".rs",
    ".php",
    ".rb",
    ".cs",
    ".c",
    ".cpp",
    ".h",
    ".hpp",
    ".md",
    ".txt",
    ".toml",
    ".yaml",
    ".yml",
    ".json",
    ".xml",
    ".properties",
    ".env",
    ".ini",
    ".cfg",
    ".sql",
    ".html",
    ".css",
    ".scss",
    ".sh",
    ".bat",
    ".ps1",
    ".dockerfile",
}

IMPORTANT_FILE_NAMES = {
    "readme.md",
    "readme",
    "requirements.txt",
    "pyproject.toml",
    "package.json",
    "pom.xml",
    "build.gradle",
    "settings.gradle",
    "dockerfile",
    "docker-compose.yml",
    "docker-compose.yaml",
    ".env.example",
    "application.yml",
    "application.yaml",
    "application.properties",
}


class ScanService:
    """扫描服务：过滤仓库目录和文件，生成目录树与架构线索。"""
    def __init__(self) -> None:
        """初始化对象依赖和运行时状态。"""
        self.settings = get_settings()

    def should_skip_dir(self, path: Path) -> bool:
        """函数：处理与其名称对应的业务逻辑，并返回结构化结果。"""
        return path.name in IGNORED_DIRS

    def is_generated_relative_path(self, relative_path: str | Path) -> bool:
        """判断相对仓库路径是否属于本工具生成的缓存或产物目录。"""
        parts = tuple(part.lower() for part in Path(relative_path).parts)
        return any(parts[: len(prefix)] == prefix for prefix in GENERATED_RELATIVE_PREFIXES)

    def should_skip_path(self, repo_path: Path, path: Path) -> bool:
        """判断路径是否应从当前仓库分析中排除。"""
        if any(part in IGNORED_DIRS for part in path.parts):
            return True
        try:
            relative = path.relative_to(repo_path)
        except ValueError:
            return False
        return self.is_generated_relative_path(relative)

    def is_probably_text(self, path: Path) -> bool:
        """函数：处理与其名称对应的业务逻辑，并返回结构化结果。"""
        suffix = path.suffix.lower()
        return suffix in TEXT_EXTENSIONS or path.name.lower() in IMPORTANT_FILE_NAMES

    def iter_files(self, repo_path: Path) -> list[Path]:
        """函数：处理与其名称对应的业务逻辑，并返回结构化结果。"""
        files: list[Path] = []
        repo_path = repo_path.resolve()
        for path in repo_path.rglob("*"):
            if self.should_skip_path(repo_path, path):
                continue
            if not path.is_file():
                continue
            if path.stat().st_size > self.settings.max_file_size_bytes:
                continue
            if self.is_probably_text(path):
                files.append(path)
        return sorted(files)

    def build_tree(self, repo_path: Path, max_depth: int = 4, max_entries: int = 300) -> dict:
        """构建函数：把原始输入转换为后续可复用的结构、图或索引。"""
        repo_path = repo_path.resolve()
        count = 0

        def walk(path: Path, depth: int) -> dict:
            """函数：处理与其名称对应的业务逻辑，并返回结构化结果。"""
            nonlocal count
            node = {
                "name": path.name,
                "path": path.relative_to(repo_path).as_posix() if path != repo_path else ".",
                "type": "directory" if path.is_dir() else "file",
            }
            if not path.is_dir() or depth >= max_depth or count >= max_entries:
                return node
            children = []
            for child in sorted(path.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower())):
                if count >= max_entries:
                    break
                if child.is_dir() and self.should_skip_path(repo_path, child):
                    continue
                count += 1
                children.append(walk(child, depth + 1))
            node["children"] = children
            return node

        return walk(repo_path, 0)

    def tree_lines(self, tree: dict, limit: int = 80) -> list[str]:
        """函数：处理与其名称对应的业务逻辑，并返回结构化结果。"""
        lines: list[str] = []

        def visit(node: dict, prefix: str = "") -> None:
            """函数：处理与其名称对应的业务逻辑，并返回结构化结果。"""
            if len(lines) >= limit:
                return
            marker = "/" if node.get("type") == "directory" else ""
            lines.append(f"{prefix}{node['name']}{marker}")
            children = node.get("children", [])
            for child in children:
                visit(child, prefix + "  ")

        visit(tree)
        return lines

    def core_directories(self, repo_path: Path) -> list[dict]:
        """函数：处理与其名称对应的业务逻辑，并返回结构化结果。"""
        results: list[dict] = []
        seen: set[str] = set()
        repo_path = repo_path.resolve()
        for path in repo_path.rglob("*"):
            if self.should_skip_path(repo_path, path):
                continue
            if not path.is_dir():
                continue
            lowered = path.name.lower()
            if lowered in CORE_DIR_NAMES:
                relative = path.relative_to(repo_path).as_posix()
                if relative not in seen:
                    seen.add(relative)
                    results.append({"name": path.name, "path": relative, "role": self._describe_core_dir(lowered)})
        return sorted(results, key=lambda item: item["path"])

    def _describe_core_dir(self, name: str) -> str:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        descriptions = {
            "api": "API routes or external interfaces",
            "controller": "request handling layer",
            "controllers": "request handling layer",
            "service": "business service layer",
            "services": "business service layer",
            "repository": "data access layer",
            "repositories": "data access layer",
            "model": "domain or data models",
            "models": "domain or data models",
            "entity": "database/domain entities",
            "entities": "database/domain entities",
            "config": "configuration",
            "utils": "shared utilities",
            "tests": "test suite",
            "test": "test suite",
            "docs": "documentation",
            "src": "source root",
            "app": "application root",
        }
        return descriptions.get(name, "core project directory")

    def detect_architecture(self, repo_path: Path) -> list[str]:
        """检测函数：根据文件名、依赖、源码和配置线索推断目标信息。"""
        repo_path = repo_path.resolve()
        dirs = {p.name.lower() for p in repo_path.rglob("*") if p.is_dir() and not self.should_skip_path(repo_path, p)}
        patterns: list[str] = []
        if {"controller", "service", "repository"} & dirs and ("model" in dirs or "entity" in dirs):
            patterns.append("layered architecture")
        if {"controllers", "models"} <= dirs:
            patterns.append("MVC")
        if {"frontend", "backend"} <= dirs or {"client", "server"} <= dirs:
            patterns.append("frontend/backend split")
        if {"services", "apps", "packages"} & dirs and (repo_path / "docker-compose.yml").exists():
            patterns.append("possible microservice or monorepo structure")
        return patterns or ["not enough evidence for a named architecture pattern"]
