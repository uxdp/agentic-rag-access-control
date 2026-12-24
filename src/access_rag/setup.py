"""Build the search engine from the environment variables."""

import os
from pathlib import Path

from llama_index.embeddings.openai_like import OpenAILikeEmbedding
from qdrant_client import QdrantClient

from .search import DocumentSearch


def make_search(storage: str | None = None) -> DocumentSearch:
    url = os.getenv("QDRANT_URL")
    if storage == ":memory:":  # First, so the evaluation can never empty a real server.
        client = QdrantClient(":memory:")
    elif url:
        client = QdrantClient(url=url, api_key=os.getenv("QDRANT_API_KEY") or None)
    else:
        Path("runtime").mkdir(exist_ok=True)
        client = QdrantClient(path="runtime/qdrant")
    embed_model = OpenAILikeEmbedding(
        model_name=os.getenv("EMBED_MODEL", "embeddinggemma-300m"),
        api_base=os.getenv("EMBED_BASE_URL", "http://localhost:8081/v1"),
        api_key=os.getenv("EMBED_API_KEY", "not-needed-locally"),
        embed_batch_size=8,
    )
    return DocumentSearch(client, embed_model)
