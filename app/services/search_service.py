"""服务层模块：承载仓库导入、扫描、检索、索引、报告和配置等核心业务。"""

import ast
import re
from pathlib import Path

from app.services.file_service import FileService
from app.services.scan_service import ScanService


class SearchService:
    """SearchService 类：封装与其名称对应的业务数据、状态或行为。"""
    def __init__(self) -> None:
        """初始化对象依赖和运行时状态。"""
        self.scan_service = ScanService()
        self.file_service = FileService()

    def find_file_by_name(self, repo_path: Path, name: str, limit: int = 20) -> list[dict]:
        """搜索函数：在已过滤的仓库文本中查找关键字、符号或配置项。"""
        needle = name.lower()
        results = []
        for path in self.scan_service.iter_files(repo_path):
            if needle in path.name.lower():
                results.append({"path": path.relative_to(repo_path).as_posix(), "match": path.name})
            if len(results) >= limit:
                break
        return results

    def search_keyword(self, repo_path: Path, keyword: str, limit: int = 20) -> list[dict]:
        """搜索函数：在已过滤的仓库文本中查找关键字、符号或配置项。"""
        if not keyword:
            return []
        pattern = re.compile(re.escape(keyword), re.IGNORECASE)
        results = []
        for path in self.scan_service.iter_files(repo_path):
            rel = path.relative_to(repo_path).as_posix()
            try:
                text = self.file_service.safe_read_file(repo_path, rel, max_chars=120_000)
            except Exception:
                continue
            for idx, line in enumerate(text.splitlines(), start=1):
                if pattern.search(line):
                    results.append(
                        {
                            "path": rel,
                            "line": idx,
                            "snippet": line.strip()[:240],
                        }
                    )
                    break
            if len(results) >= limit:
                break
        return results

    def search_class_or_function(self, repo_path: Path, name: str, limit: int = 20) -> list[dict]:
        """搜索函数：在已过滤的仓库文本中查找关键字、符号或配置项。"""
        results = []
        lowered = name.lower()
        for path in self.scan_service.iter_files(repo_path):
            if path.suffix.lower() == ".py":
                results.extend(self._search_python_symbols(repo_path, path, lowered))
            else:
                results.extend(self._search_regex_symbols(repo_path, path, lowered))
            if len(results) >= limit:
                return results[:limit]
        return results[:limit]

    def search_config_key(self, repo_path: Path, key: str, limit: int = 20) -> list[dict]:
        """搜索函数：在已过滤的仓库文本中查找关键字、符号或配置项。"""
        config_suffixes = {".env", ".yml", ".yaml", ".properties", ".toml", ".json", ".xml", ".ini", ".cfg"}
        results = []
        for path in self.scan_service.iter_files(repo_path):
            if path.suffix.lower() not in config_suffixes and "config" not in path.name.lower():
                continue
            rel = path.relative_to(repo_path).as_posix()
            try:
                text = self.file_service.safe_read_file(repo_path, rel, max_chars=80_000)
            except Exception:
                continue
            for idx, line in enumerate(text.splitlines(), start=1):
                if key.lower() in line.lower():
                    results.append({"path": rel, "line": idx, "snippet": line.strip()[:240]})
                    break
            if len(results) >= limit:
                break
        return results

    def _search_python_symbols(self, repo_path: Path, path: Path, lowered: str) -> list[dict]:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        rel = path.relative_to(repo_path).as_posix()
        try:
            text = self.file_service.safe_read_file(repo_path, rel, max_chars=120_000)
            tree = ast.parse(text)
        except Exception:
            return self._search_regex_symbols(repo_path, path, lowered)
        results = []
        for node in ast.walk(tree):
            if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and lowered in node.name.lower():
                results.append(
                    {
                        "path": rel,
                        "line": node.lineno,
                        "symbol": node.name,
                        "kind": node.__class__.__name__.replace("Def", "").lower(),
                    }
                )
        return results

    def _search_regex_symbols(self, repo_path: Path, path: Path, lowered: str) -> list[dict]:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        rel = path.relative_to(repo_path).as_posix()
        try:
            text = self.file_service.safe_read_file(repo_path, rel, max_chars=120_000)
        except Exception:
            return []
        results = []
        symbol_re = re.compile(r"\b(class|def|function|interface|type|const|public|private)\s+([A-Za-z_][\w$]*)")
        for idx, line in enumerate(text.splitlines(), start=1):
            match = symbol_re.search(line)
            if match and lowered in match.group(2).lower():
                results.append(
                    {
                        "path": rel,
                        "line": idx,
                        "symbol": match.group(2),
                        "kind": match.group(1),
                    }
                )
        return results
