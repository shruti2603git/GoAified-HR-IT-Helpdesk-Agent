"""Lightweight local embeddings via fastembed (ONNX, 100% free, zero API key)."""

from functools import lru_cache
from typing import Sequence

import numpy as np

from app.config import get_settings


@lru_cache(maxsize=1)
def _get_model():
    from fastembed import TextEmbedding

    settings = get_settings()
    return TextEmbedding(model_name=settings.embedding_model)


def embed_texts(texts: Sequence[str]) -> list[np.ndarray]:
    """Generate normalized float32 embedding vectors for a batch of texts."""
    if not texts:
        return []
    model = _get_model()
    return [np.asarray(vec, dtype=np.float32) for vec in model.embed(list(texts))]


def embed_query(text: str) -> np.ndarray:
    """Generate a single embedding vector for a search query."""
    return embed_texts([text])[0]
