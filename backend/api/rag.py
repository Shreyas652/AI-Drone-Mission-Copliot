"""RAG Knowledge Base API routes.

Provides endpoints to query the military doctrine knowledge base,
view statistics, and perform direct searches.
"""

import asyncio
import logging
from typing import Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from backend.ai_models import vector_store
from backend.ai_models.nova_reasoning import invoke_nova, parse_nova_json, get_rag_context
from backend.config import config

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/rag", tags=["rag"])


class QueryRequest(BaseModel):
    query: str
    top_k: int = 5
    use_nova: bool = True


class SearchRequest(BaseModel):
    query: str
    top_k: int = 5


@router.get("/stats")
async def rag_stats():
    """Return knowledge base statistics."""
    stats = vector_store.get_stats()
    return {
        "rag_enabled": config.rag.enabled,
        **stats,
    }


@router.post("/search")
async def rag_search(req: SearchRequest):
    """Search the knowledge base and return matching chunks."""
    results = vector_store.search(req.query, top_k=req.top_k)
    return {
        "query": req.query,
        "results": results,
        "count": len(results),
    }


@router.post("/query")
async def rag_query(req: QueryRequest):
    """Query the knowledge base with optional Nova AI synthesis.

    When use_nova=True, retrieves relevant doctrine and passes it to Nova
    to generate a synthesized intelligence answer. When Nova is unavailable,
    returns the raw retrieved context.
    """
    # Step 1: Retrieve relevant context
    results = vector_store.search(req.query, top_k=req.top_k)
    context = vector_store.get_context_for_prompt(
        req.query, top_k=req.top_k, max_tokens=config.rag.max_context_tokens
    )

    if not results:
        return {
            "query": req.query,
            "answer": "No relevant doctrine found in the knowledge base for this query.",
            "sources": [],
            "nova_used": False,
        }

    sources = [
        {"source": r["source"], "heading": r.get("heading", ""), "score": r["score"], "method": r["retrieval_method"]}
        for r in results
    ]

    # Step 2: Optionally synthesize with Nova
    if req.use_nova:
        system_prompt = """You are a Senior Military Intelligence Advisor with expertise in
UAS operations, air defense, electronic warfare, and mission planning doctrine.

Given the user's question and relevant doctrine excerpts from the knowledge base,
provide a precise, actionable answer grounded in the provided doctrine.
Cite specific doctrine sources when possible. Be direct and militarily precise."""

        user_msg = f"""INTELLIGENCE QUERY: {req.query}

{context}

Provide a concise, doctrine-informed answer to the query above.
Reference specific doctrine sections where applicable."""

        try:
            raw = await asyncio.to_thread(
                invoke_nova, system_prompt, user_msg,
                max_tokens=2048, temperature=0.2,
            )
            return {
                "query": req.query,
                "answer": raw,
                "sources": sources,
                "nova_used": True,
            }
        except Exception as e:
            logger.warning("Nova unavailable for RAG query: %s", e)

    # Fallback: return raw context
    answer_parts = []
    for r in results:
        answer_parts.append(f"**[{r['source'].replace('_', ' ').title()}]** — {r.get('heading', 'General')}\n{r['text']}")

    return {
        "query": req.query,
        "answer": "\n\n---\n\n".join(answer_parts),
        "sources": sources,
        "nova_used": False,
    }


@router.post("/rebuild")
async def rebuild_index(request: Request):
    """Rebuild the FAISS index from knowledge base documents.

    Requires API key authentication even in dev mode because this
    triggers expensive Bedrock embedding calls.
    """
    # Extra guard: always require API key for rebuild, even if global auth is off
    import hmac
    expected = config.security.api_key
    if not expected:
        raise HTTPException(
            status_code=403,
            detail="RAG rebuild requires API_KEY to be configured",
        )
    provided = request.headers.get("X-API-Key", "")
    if not hmac.compare_digest(provided, expected):
        raise HTTPException(status_code=401, detail="Invalid API key for rebuild")

    vector_store.init(force_rebuild=True)
    stats = vector_store.get_stats()
    return {"status": "rebuilt", **stats}
