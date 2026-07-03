"""服务层模块：承载仓库导入、扫描、检索、索引、报告和配置等核心业务。"""

import json
from pathlib import Path

from app.core.config import get_settings
from app.core.exceptions import ConfigurationError, NotFoundError
from app.services.embedding_service import EmbeddingService
from app.services.file_service import FileService
from app.services.scan_service import ScanService


class IndexService:
    """向量索引服务：构建 FAISS 索引并按问题召回相关代码片段。"""
    def __init__(self) -> None:
        """初始化对象依赖和运行时状态。"""
        self.settings = get_settings()
        self.scan_service = ScanService()
        self.file_service = FileService()
        self.embedding_service = EmbeddingService()

    def build_repo_index(self, repo_id: str, repo_path: Path) -> dict:
        """构建函数：把原始输入转换为后续可复用的结构、图或索引。"""
        faiss, np = self._vector_deps()
        chunks = self._collect_chunks(repo_path)
        if not chunks:
            raise NotFoundError("No supported text files found to index.")
        embeddings = self.embedding_service.embed_texts([chunk["text"] for chunk in chunks])
        vectors = np.array(embeddings, dtype="float32")
        faiss.normalize_L2(vectors)
        index = faiss.IndexFlatIP(vectors.shape[1])
        index.add(vectors)

        index_dir = self.settings.vector_base_dir / repo_id
        index_dir.mkdir(parents=True, exist_ok=True)
        faiss.write_index(index, str(index_dir / "index.faiss"))
        (index_dir / "chunks.json").write_text(json.dumps(chunks, ensure_ascii=False), encoding="utf-8")
        return {"repo_id": repo_id, "chunks": len(chunks), "index_path": str(index_dir / "index.faiss")}

    def retrieve_context(self, repo_id: str, repo_path: Path, question: str, top_k: int = 5) -> list[dict]:
        """搜索函数：在已过滤的仓库文本中查找关键字、符号或配置项。"""
        faiss, np = self._vector_deps()
        index_dir = self.settings.vector_base_dir / repo_id
        index_path = index_dir / "index.faiss"
        chunk_path = index_dir / "chunks.json"
        if not index_path.exists() or not chunk_path.exists():
            self.build_repo_index(repo_id, repo_path)
        index = faiss.read_index(str(index_path))
        chunks = json.loads(chunk_path.read_text(encoding="utf-8"))
        query = np.array(self.embedding_service.embed_texts([question]), dtype="float32")
        faiss.normalize_L2(query)
        scores, indexes = index.search(query, min(top_k, len(chunks)))
        results = []
        for score, idx in zip(scores[0], indexes[0], strict=False):
            if idx == -1:
                continue
            chunk = chunks[int(idx)]
            results.append(
                {
                    "path": chunk["path"],
                    "start_line": chunk["start_line"],
                    "end_line": chunk["end_line"],
                    "score": float(score),
                    "snippet": chunk["text"][:700],
                }
            )
        return results

    def _vector_deps(self):
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        try:
            import faiss
            import numpy as np
        except ImportError as exc:
            raise ConfigurationError("faiss-cpu and numpy are required for RAG indexing.") from exc
        return faiss, np

    def _collect_chunks(self, repo_path: Path) -> list[dict]:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        chunks = []
        for path in self.scan_service.iter_files(repo_path):
            rel = path.relative_to(repo_path).as_posix()
            try:
                text = self.file_service.safe_read_file(repo_path, rel, max_chars=80_000)
            except Exception:
                continue
            chunks.extend(self._split_text(rel, text))
        return chunks

    def _split_text(self, rel_path: str, text: str, max_lines: int = 80, overlap: int = 12) -> list[dict]:
        """内部辅助函数：拆分复杂流程中的单一步骤，避免主流程过于臃肿。"""
        lines = text.splitlines()
        chunks = []
        step = max(1, max_lines - overlap)
        for start in range(0, len(lines), step):
            window = lines[start : start + max_lines]
            content = "\n".join(window).strip()
            if len(content) < 40:
                continue
            chunks.append(
                {
                    "path": rel_path,
                    "start_line": start + 1,
                    "end_line": start + len(window),
                    "text": content[:4_000],
                }
            )
        return chunks
