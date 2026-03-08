"""Amazon Nova Multimodal Embeddings integration.

Uses Nova multimodal embedding model to analyze drone imagery,
satellite images, and terrain maps for threat detection.
Falls back to zero vectors when Bedrock is unavailable.
"""

import base64
import json
import logging
import math
from pathlib import Path
from typing import Optional

from botocore.exceptions import ClientError

from backend.ai_models.bedrock_client import get_bedrock_client
from backend.config import config

logger = logging.getLogger(__name__)

# Dimension of the embedding vectors
EMBEDDING_DIM = 1024


def _get_client():
    return get_bedrock_client()


def _default_embedding() -> list[float]:
    """Return a zero vector as fallback when embedding API is unavailable."""
    return [0.0] * EMBEDDING_DIM


def get_text_embedding(text: str) -> list[float]:
    """Generate embedding for a text description using Nova multimodal embeddings."""
    client = _get_client()
    body = json.dumps({
        "inputText": text,
        "embeddingConfig": {"outputEmbeddingLength": EMBEDDING_DIM},
    })
    try:
        response = client.invoke_model(
            modelId=config.aws.embedding_model_id,
            body=body,
            contentType="application/json",
            accept="application/json",
        )
        result = json.loads(response["body"].read())
        return result["embedding"]
    except Exception as e:
        logger.error("Embedding API error: %s — returning default vector", e)
        return _default_embedding()


def get_image_embedding(image_bytes: bytes, media_type: str = "image/jpeg") -> list[float]:
    """Generate embedding for an image using Nova multimodal embeddings."""
    client = _get_client()
    encoded = base64.b64encode(image_bytes).decode("utf-8")
    body = json.dumps({
        "inputImage": encoded,
        "embeddingConfig": {"outputEmbeddingLength": EMBEDDING_DIM},
    })
    try:
        response = client.invoke_model(
            modelId=config.aws.embedding_model_id,
            body=body,
            contentType="application/json",
            accept="application/json",
        )
        result = json.loads(response["body"].read())
        return result["embedding"]
    except Exception as e:
        logger.error("Image embedding API error: %s — returning default vector", e)
        return _default_embedding()


def get_multimodal_embedding(text: str, image_bytes: bytes) -> list[float]:
    """Generate combined text+image embedding."""
    client = _get_client()
    encoded = base64.b64encode(image_bytes).decode("utf-8")
    body = json.dumps({
        "inputText": text,
        "inputImage": encoded,
        "embeddingConfig": {"outputEmbeddingLength": EMBEDDING_DIM},
    })
    try:
        response = client.invoke_model(
            modelId=config.aws.embedding_model_id,
            body=body,
            contentType="application/json",
            accept="application/json",
        )
        result = json.loads(response["body"].read())
        return result["embedding"]
    except Exception as e:
        logger.error("Multimodal embedding API error: %s — returning default vector", e)
        return _default_embedding()


def cosine_similarity(a: list[float], b: list[float]) -> float:
    """Compute cosine similarity between two embedding vectors."""
    import math
    dot = sum(x * y for x, y in zip(a, b))
    mag_a = math.sqrt(sum(x * x for x in a))
    mag_b = math.sqrt(sum(x * x for x in b))
    if mag_a == 0 or mag_b == 0:
        return 0.0
    return dot / (mag_a * mag_b)
