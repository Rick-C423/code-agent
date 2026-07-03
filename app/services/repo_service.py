"""服务层模块：承载仓库导入、扫描、检索、索引、报告和配置等核心业务。"""

import hashlib
import json
import re
import shutil
import subprocess
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from git import Repo
from sqlmodel import Session, select

from app.core.config import get_settings
from app.core.exceptions import NotFoundError, RepositoryError
from app.services.scan_service import ScanService
from app.services.tech_detect_service import TechDetectService
from app.storage.models import RepoRecord


class RepoService:
    """仓库服务：负责远程或本地仓库导入、元数据保存和路径校验。"""
    def __init__(self, session: Session) -> None:
        """初始化对象依赖和运行时状态。"""
        self.session = session
        self.settings = get_settings()
        self.scan_service = ScanService()
        self.tech_service = TechDetectService()

    def analyze(self, repo_url: str | None = None, local_path: str | None = None) -> RepoRecord:
        """函数：处理与其名称对应的业务逻辑，并返回结构化结果。"""
        if bool(repo_url) == bool(local_path):
            raise RepositoryError("Provide exactly one of repo_url or local_path.")
        if repo_url:
            repo_path, name, source = self._clone_repo(repo_url)
        else:
            repo_path, name, source = self._load_local_repo(local_path or "")

        repo_id = self.generate_repo_id(source)
        existing = self.session.get(RepoRecord, repo_id)
        tree = self.scan_service.build_tree(repo_path)
        tech_stack = self.tech_service.detect(repo_path)
        now = datetime.now(timezone.utc)

        if existing:
            existing.name = name
            existing.source = source
            existing.path = str(repo_path)
            existing.analyzed_at = now
            existing.tech_stack_json = json.dumps(tech_stack, ensure_ascii=False)
            existing.tree_json = json.dumps(tree, ensure_ascii=False)
            record = existing
        else:
            record = RepoRecord(
                repo_id=repo_id,
                name=name,
                source=source,
                path=str(repo_path),
                tech_stack_json=json.dumps(tech_stack, ensure_ascii=False),
                tree_json=json.dumps(tree, ensure_ascii=False),
            )
            self.session.add(record)
        self.session.commit()
        self.session.refresh(record)
        return record

    def get_record(self, repo_id: str) -> RepoRecord:
        """读取函数：在安全边界内读取文件、配置或已持久化的分析产物。"""
        record = self.session.get(RepoRecord, repo_id)
        if not record:
            raise NotFoundError(f"Repository not found: {repo_id}")
        return record

    def list_records(self) -> list[RepoRecord]:
        """读取函数：在安全边界内读取文件、配置或已持久化的分析产物。"""
        return list(self.session.exec(select(RepoRecord)).all())

    def get_repo_path(self, repo_id: str) -> Path:
        """读取函数：在安全边界内读取文件、配置或已持久化的分析产物。"""
        record = self.get_record(repo_id)
        path = Path(record.path)
        if not path.exists():
            raise NotFoundError(f"Repository path no longer exists: {record.path}")
        return path

    def generate_repo_id(self, source: str) -> str:
        """函数：处理与其名称对应的业务逻辑，并返回结构化结果。"""
        digest = hashlib.sha1(source.encode("utf-8")).hexdigest()[:10]
        slug = re.sub(r"[^a-zA-Z0-9]+", "-", Path(source.rstrip("/")).stem or "repo").strip("-")
        return f"{slug.lower()}-{digest}"

    def _clone_repo(self, repo_url: str) -> tuple[Path, str, str]:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        parsed = urlparse(repo_url)
        if parsed.scheme not in {"http", "https", "ssh", "git"} and not repo_url.startswith("git@"):
            raise RepositoryError("Unsupported Git URL.")
        name = Path(parsed.path.rstrip("/")).stem if parsed.path else "repo"
        repo_id = self.generate_repo_id(repo_url)
        target = (self.settings.repo_base_dir / repo_id).resolve()
        if target.exists():
            if (target / ".git").exists() and self._is_valid_checkout(target):
                return target, name, repo_url
            if not (target / ".git").exists() and self._has_working_files(target):
                return target, name, repo_url
            self._remove_invalid_clone(target)
        try:
            self._run_git_clone(repo_url, target)
        except RepositoryError as clone_error:
            if target.exists():
                self._remove_invalid_clone(target)
            if self._is_github_https_url(parsed):
                self._download_github_archive(parsed, target, clone_error.message)
            else:
                raise
        if not self._has_working_files(target):
            raise RepositoryError(
                f"Repository import completed but no working tree files were found: {target}. "
                "Check network access, repository URL, branch permissions, or use Local Path after cloning manually."
            )
        return target, name, repo_url

    def _load_local_repo(self, local_path: str) -> tuple[Path, str, str]:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        path = Path(local_path).expanduser().resolve()
        if not path.exists() or not path.is_dir():
            raise RepositoryError(f"Local path does not exist or is not a directory: {local_path}")
        return path, path.name, str(path)

    def _run_git_clone(self, repo_url: str, target: Path) -> None:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        command = [
            "git",
            "clone",
            "--depth=1",
            "--single-branch",
            repo_url,
            str(target),
        ]
        try:
            result = subprocess.run(
                command,
                check=False,
                capture_output=True,
                text=True,
                timeout=300,
            )
        except subprocess.TimeoutExpired as exc:
            raise RepositoryError(
                "Git clone timed out after 300 seconds. "
                "The repository may be too large or the network is slow. "
                "Try cloning it manually first and analyze the local path, or use a smaller demo repository."
            ) from exc
        except FileNotFoundError as exc:
            raise RepositoryError("Git is not installed or not available in PATH.") from exc
        if result.returncode != 0:
            detail = (result.stderr or result.stdout).strip()
            raise RepositoryError(f"Failed to clone repository: {detail}")

    def _download_github_archive(self, parsed_url, target: Path, clone_error: str) -> None:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        owner_repo = self._github_owner_repo(parsed_url)
        if not owner_repo:
            raise RepositoryError(clone_error)
        owner, repo = owner_repo
        branches = self._github_candidate_branches(owner, repo)
        errors = []
        for branch in branches:
            archive_url = f"https://codeload.github.com/{owner}/{repo}/zip/refs/heads/{branch}"
            try:
                self._download_and_extract_zip(archive_url, target)
                if self._has_working_files(target):
                    return
            except Exception as exc:
                if target.exists():
                    self._remove_invalid_clone(target)
                errors.append(f"{branch}: {exc}")
        raise RepositoryError(
            "Git clone failed, and GitHub ZIP fallback also failed. "
            f"Clone error: {clone_error}. ZIP errors: {'; '.join(errors) or 'none'}"
        )

    def _download_and_extract_zip(self, archive_url: str, target: Path) -> None:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        target.mkdir(parents=True, exist_ok=True)
        request = Request(archive_url, headers={"User-Agent": "AI-Repository-Copilot"})
        with tempfile.NamedTemporaryFile(delete=False, suffix=".zip") as temp_file:
            temp_path = Path(temp_file.name)
            with urlopen(request, timeout=120) as response:
                shutil.copyfileobj(response, temp_file)
        try:
            with zipfile.ZipFile(temp_path) as archive:
                for member in archive.infolist():
                    parts = Path(member.filename).parts
                    if len(parts) <= 1:
                        continue
                    relative = Path(*parts[1:])
                    destination = (target / relative).resolve()
                    if target.resolve() not in destination.parents and destination != target.resolve():
                        raise RepositoryError(f"Unsafe path in ZIP archive: {member.filename}")
                    if member.is_dir():
                        destination.mkdir(parents=True, exist_ok=True)
                        continue
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    with archive.open(member) as source, destination.open("wb") as output:
                        shutil.copyfileobj(source, output)
        finally:
            temp_path.unlink(missing_ok=True)

    def _github_candidate_branches(self, owner: str, repo: str) -> list[str]:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        candidates = []
        api_url = f"https://api.github.com/repos/{owner}/{repo}"
        try:
            request = Request(api_url, headers={"User-Agent": "AI-Repository-Copilot"})
            with urlopen(request, timeout=20) as response:
                data = json.loads(response.read().decode("utf-8"))
                default_branch = data.get("default_branch")
                if default_branch:
                    candidates.append(default_branch)
        except Exception:
            pass
        for branch in ("main", "master"):
            if branch not in candidates:
                candidates.append(branch)
        return candidates

    def _github_owner_repo(self, parsed_url) -> tuple[str, str] | None:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        parts = [part for part in parsed_url.path.strip("/").split("/") if part]
        if len(parts) < 2:
            return None
        owner, repo = parts[0], parts[1]
        if repo.endswith(".git"):
            repo = repo[:-4]
        return owner, repo

    def _is_github_https_url(self, parsed_url) -> bool:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        return parsed_url.scheme in {"http", "https"} and parsed_url.netloc.lower() == "github.com"

    def _is_valid_checkout(self, target: Path) -> bool:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        try:
            repo = Repo(target)
            if repo.bare or not repo.head.is_valid():
                return False
        except Exception:
            return False
        return self._has_working_files(target)

    def _has_working_files(self, target: Path) -> bool:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        return target.exists() and any(path.name != ".git" for path in target.iterdir())

    def _remove_invalid_clone(self, target: Path) -> None:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        base = self.settings.repo_base_dir.resolve()
        resolved = target.resolve()
        if base not in resolved.parents and resolved != base:
            raise RepositoryError(f"Refusing to remove clone outside repo base dir: {resolved}")
        try:
            shutil.rmtree(resolved)
        except OSError as exc:
            raise RepositoryError(f"Failed to remove invalid clone target: {resolved}") from exc
