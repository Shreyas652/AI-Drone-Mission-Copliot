"""FAISS-based vector store for military doctrine RAG.

Chunks knowledge base documents, embeds them using Nova multimodal embeddings,
and stores in a FAISS index for rapid nearest-neighbor retrieval.

Falls back to TF-IDF keyword matching when the embedding API is unavailable
(rate limited or offline), ensuring RAG always returns relevant context.
"""

import hashlib
import json
import logging
import os
import re
from pathlib import Path
from typing import Optional

import numpy as np

try:
    import faiss
except ImportError:
    faiss = None  # type: ignore[assignment]

from backend.ai_models.multimodal_analysis import (
    EMBEDDING_DIM,
    get_text_embedding,
)

logger = logging.getLogger(__name__)

# ── Paths ──────────────────────────────────────────────────────────────────
_KB_DIR = Path(__file__).resolve().parent.parent / "knowledge_base" / "doctrine"
_INDEX_DIR = Path(__file__).resolve().parent.parent / "knowledge_base" / ".index"

# ── Module-level singletons (populated by init()) ─────────────────────────
_faiss_index: Optional[object] = None
_chunks: list[dict] = []
_tfidf_ready = False
_doc_term_matrix: Optional[np.ndarray] = None
_vocabulary: list[str] = []


# ── Chunking ───────────────────────────────────────────────────────────────

def _split_markdown(text: str, source: str, chunk_size: int = 500, overlap: int = 80) -> list[dict]:
    """Split a markdown document into overlapping chunks, respecting headings."""
    chunks: list[dict] = []
    sections = re.split(r"(?=^#{1,3}\s)", text, flags=re.MULTILINE)

    for section in sections:
        section = section.strip()
        if not section:
            continue

        # Extract heading if present
        heading_match = re.match(r"^(#{1,3})\s+(.*)", section)
        heading = heading_match.group(2).strip() if heading_match else ""

        words = section.split()
        if len(words) <= chunk_size:
            chunks.append({
                "text": section,
                "source": source,
                "heading": heading,
                "id": _chunk_id(source, section),
            })
        else:
            # Sliding window for long sections
            start = 0
            while start < len(words):
                end = start + chunk_size
                chunk_text = " ".join(words[start:end])
                chunks.append({
                    "text": chunk_text,
                    "source": source,
                    "heading": heading,
                    "id": _chunk_id(source, chunk_text),
                })
                start += chunk_size - overlap

    return chunks


def _chunk_id(source: str, text: str) -> str:
    return hashlib.md5(f"{source}:{text[:120]}".encode()).hexdigest()[:12]


# ── TF-IDF Fallback ───────────────────────────────────────────────────────

def _tokenize(text: str) -> list[str]:
    """Simple word tokenizer for TF-IDF."""
    return re.findall(r"[a-z0-9]+(?:[-/][a-z0-9]+)*", text.lower())


def _build_tfidf():
    """Build a TF-IDF term-document matrix from the loaded chunks."""
    global _doc_term_matrix, _vocabulary, _tfidf_ready

    if not _chunks:
        return

    # Build vocabulary
    vocab: dict[str, int] = {}
    doc_tokens: list[list[str]] = []
    for chunk in _chunks:
        tokens = _tokenize(chunk["text"])
        doc_tokens.append(tokens)
        for t in set(tokens):
            if t not in vocab:
                vocab[t] = len(vocab)

    _vocabulary = sorted(vocab, key=vocab.get)  # type: ignore[arg-type]
    vocab = {w: i for i, w in enumerate(_vocabulary)}

    n_docs = len(_chunks)
    n_terms = len(vocab)

    # TF matrix
    tf = np.zeros((n_docs, n_terms), dtype=np.float32)
    for d_idx, tokens in enumerate(doc_tokens):
        for t in tokens:
            tf[d_idx, vocab[t]] += 1
        # Normalize by doc length
        if tokens:
            tf[d_idx] /= len(tokens)

    # IDF
    df = np.sum(tf > 0, axis=0).astype(np.float32)
    idf = np.log((n_docs + 1) / (df + 1)) + 1  # smoothed IDF

    _doc_term_matrix = tf * idf
    _tfidf_ready = True
    logger.info("TF-IDF fallback built: %d docs × %d terms", n_docs, n_terms)


def _tfidf_search(query: str, top_k: int = 5) -> list[dict]:
    """Search chunks using TF-IDF cosine similarity (no API needed)."""
    if not _tfidf_ready or _doc_term_matrix is None:
        return []

    vocab = {w: i for i, w in enumerate(_vocabulary)}
    tokens = _tokenize(query)
    q_vec = np.zeros(len(_vocabulary), dtype=np.float32)
    for t in tokens:
        if t in vocab:
            q_vec[vocab[t]] += 1
    if tokens:
        q_vec /= len(tokens)

    # Cosine similarity
    q_norm = np.linalg.norm(q_vec)
    if q_norm == 0:
        return []
    doc_norms = np.linalg.norm(_doc_term_matrix, axis=1)
    doc_norms[doc_norms == 0] = 1.0
    scores = (_doc_term_matrix @ q_vec) / (doc_norms * q_norm)

    top_indices = np.argsort(scores)[::-1][:top_k]
    results = []
    for idx in top_indices:
        if scores[idx] > 0.01:
            results.append({
                **_chunks[idx],
                "score": float(scores[idx]),
                "retrieval_method": "tfidf",
            })
    return results


# ── FAISS Index ────────────────────────────────────────────────────────────

def _embed_chunks(chunks: list[dict]) -> np.ndarray:
    """Embed all chunks using Nova multimodal embeddings. Returns matrix (N, EMBEDDING_DIM).

    Detects API unavailability after first failure and skips remaining calls.
    """
    vectors: list[list[float]] = []
    api_available = True

    for i, chunk in enumerate(chunks):
        if api_available:
            try:
                vec = get_text_embedding(chunk["text"])
                # Check if we got a zero vector (API returned fallback)
                if all(v == 0.0 for v in vec):
                    logger.warning("Embedding API returned zero vector — switching to TF-IDF only")
                    api_available = False
            except Exception as e:
                logger.warning("Embedding failed for chunk %d: %s — switching to TF-IDF only", i, e)
                vec = [0.0] * EMBEDDING_DIM
                api_available = False
        else:
            vec = [0.0] * EMBEDDING_DIM

        vectors.append(vec)
        if (i + 1) % 10 == 0:
            logger.info("Embedded %d / %d chunks", i + 1, len(chunks))

    mat = np.array(vectors, dtype=np.float32)
    # Check if all vectors are zero (API unavailable)
    if np.allclose(mat, 0):
        logger.warning("All embeddings are zero — Nova embedding API unavailable, using TF-IDF only")
        return mat
    return mat


def _save_index(embeddings: np.ndarray, chunks: list[dict]):
    """Persist FAISS index and chunk metadata to disk."""
    _INDEX_DIR.mkdir(parents=True, exist_ok=True)
    if faiss is not None and not np.allclose(embeddings, 0):
        faiss.write_index(
            faiss.IndexFlatIP(EMBEDDING_DIM),
            str(_INDEX_DIR / "faiss.index"),
        )
        # Write to a temporary index, normalize, then save
        index = faiss.IndexFlatIP(EMBEDDING_DIM)
        faiss.normalize_L2(embeddings)
        index.add(embeddings)
        faiss.write_index(index, str(_INDEX_DIR / "faiss.index"))

    with open(_INDEX_DIR / "chunks.json", "w", encoding="utf-8") as f:
        json.dump(chunks, f, ensure_ascii=False)


def _load_index() -> bool:
    """Load FAISS index and chunk metadata from disk. Returns True on success."""
    global _faiss_index, _chunks
    index_path = _INDEX_DIR / "faiss.index"
    chunks_path = _INDEX_DIR / "chunks.json"

    if not chunks_path.exists():
        return False
    with open(chunks_path, encoding="utf-8") as f:
        _chunks = json.load(f)

    if faiss is not None and index_path.exists():
        _faiss_index = faiss.read_index(str(index_path))
        logger.info("Loaded FAISS index: %d vectors", _faiss_index.ntotal)
        return True

    logger.info("Loaded %d chunks (no FAISS index)", len(_chunks))
    return True


# ── Public API ─────────────────────────────────────────────────────────────

def init(force_rebuild: bool = False):
    """Load or build the vector store from knowledge base documents.

    Called once at application startup.
    """
    global _faiss_index, _chunks

    if not force_rebuild and _load_index():
        _build_tfidf()
        return

    logger.info("Building RAG knowledge base from %s", _KB_DIR)
    if not _KB_DIR.exists():
        logger.warning("Knowledge base directory does not exist: %s", _KB_DIR)
        return

    # Chunk all documents
    _chunks = []
    for md_file in sorted(_KB_DIR.glob("*.md")):
        text = md_file.read_text(encoding="utf-8")
        file_chunks = _split_markdown(text, source=md_file.stem)
        _chunks.extend(file_chunks)
        logger.info("Chunked %s → %d chunks", md_file.name, len(file_chunks))

    if not _chunks:
        logger.warning("No chunks created from knowledge base")
        return

    logger.info("Total chunks: %d", len(_chunks))

    # Build TF-IDF first (always works)
    _build_tfidf()

    # Attempt FAISS with Nova embeddings
    embeddings = _embed_chunks(_chunks)
    if faiss is not None and not np.allclose(embeddings, 0):
        faiss.normalize_L2(embeddings)
        _faiss_index = faiss.IndexFlatIP(EMBEDDING_DIM)
        _faiss_index.add(embeddings)
        _save_index(embeddings, _chunks)
        logger.info("FAISS index built: %d vectors", _faiss_index.ntotal)
    else:
        # Save chunks anyway for TF-IDF
        _INDEX_DIR.mkdir(parents=True, exist_ok=True)
        with open(_INDEX_DIR / "chunks.json", "w", encoding="utf-8") as f:
            json.dump(_chunks, f, ensure_ascii=False)
        logger.info("Saved chunks for TF-IDF retrieval (FAISS unavailable)")


def search(query: str, top_k: int = 5) -> list[dict]:
    """Search the knowledge base for chunks relevant to the query.

    Tries FAISS (semantic) first, falls back to TF-IDF (keyword).
    Returns list of dicts with keys: text, source, heading, score, retrieval_method.
    """
    # Try FAISS semantic search first
    if _faiss_index is not None and faiss is not None:
        try:
            q_vec = get_text_embedding(query)
            if not all(v == 0 for v in q_vec):
                q_arr = np.array([q_vec], dtype=np.float32)
                faiss.normalize_L2(q_arr)
                scores, indices = _faiss_index.search(q_arr, min(top_k, len(_chunks)))
                results = []
                for score, idx in zip(scores[0], indices[0]):
                    if idx >= 0 and score > 0.1:
                        results.append({
                            **_chunks[idx],
                            "score": float(score),
                            "retrieval_method": "faiss_semantic",
                        })
                if results:
                    return results
        except Exception as e:
            logger.warning("FAISS search failed, falling back to TF-IDF: %s", e)

    # Fallback to TF-IDF
    return _tfidf_search(query, top_k)


def get_context_for_prompt(query: str, top_k: int = 4, max_tokens: int = 2000) -> str:
    """Retrieve relevant knowledge base context and format it for injection into a Nova prompt.

    Returns a formatted string ready to be appended to a user message.
    """
    results = search(query, top_k=top_k)
    if not results:
        return ""

    parts = ["\n--- REFERENCE DOCTRINE (Knowledge Base) ---"]
    token_estimate = 0
    for r in results:
        chunk_text = r["text"]
        # Rough token estimate: ~4 chars per token
        chunk_tokens = len(chunk_text) // 4
        if token_estimate + chunk_tokens > max_tokens:
            break
        source_label = r["source"].replace("_", " ").title()
        parts.append(f"\n[Source: {source_label} | Section: {r.get('heading', 'General')}]")
        parts.append(chunk_text)
        token_estimate += chunk_tokens

    parts.append("\n--- END REFERENCE DOCTRINE ---")
    return "\n".join(parts)


def get_stats() -> dict:
    """Return statistics about the knowledge base for diagnostics."""
    return {
        "total_chunks": len(_chunks),
        "faiss_available": faiss is not None,
        "faiss_index_loaded": _faiss_index is not None,
        "faiss_vectors": _faiss_index.ntotal if _faiss_index is not None else 0,
        "tfidf_ready": _tfidf_ready,
        "vocabulary_size": len(_vocabulary),
        "knowledge_base_dir": str(_KB_DIR),
        "sources": list(set(c["source"] for c in _chunks)),
    }
