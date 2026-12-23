"""Search in Qdrant through LlamaIndex. The access filter lives here."""

from dataclasses import dataclass

from langsmith import traceable
from llama_index.core import StorageContext, VectorStoreIndex
from llama_index.core.base.embeddings.base import BaseEmbedding
from llama_index.core.schema import TextNode
from llama_index.core.vector_stores import FilterOperator, MetadataFilter, MetadataFilters
from llama_index.vector_stores.qdrant import QdrantVectorStore
from qdrant_client import QdrantClient

from .ingest import EVERYONE

COLLECTION = "documents"


@dataclass(frozen=True)
class User:
    """Comes from the company login (SSO), never from the question."""

    name: str
    roles: tuple[str, ...]


@dataclass(frozen=True)
class Passage:
    source: str
    text: str
    score: float


class DocumentSearch:
    def __init__(self, client: QdrantClient, embed_model: BaseEmbedding) -> None:
        self.client = client
        self.embed_model = embed_model
        self.store = QdrantVectorStore(client=client, collection_name=COLLECTION)

    def rebuild(self, nodes: list[TextNode]) -> None:
        """Start from an empty collection, so a deleted document really disappears."""
        if self.client.collection_exists(COLLECTION):
            self.client.delete_collection(COLLECTION)
        self.store = QdrantVectorStore(client=self.client, collection_name=COLLECTION)
        storage = StorageContext.from_defaults(vector_store=self.store)
        VectorStoreIndex(nodes, storage_context=storage, embed_model=self.embed_model)

    @traceable(name="search", run_type="retriever")
    def search(self, question: str, user: User, limit: int = 4) -> list[Passage]:
        # Qdrant applies this filter during the search. A passage the user may not read
        # is never returned, so it never reaches the prompt and the model cannot leak it.
        allowed = MetadataFilter(
            key="roles", value=[EVERYONE, *user.roles], operator=FilterOperator.IN
        )
        index = VectorStoreIndex.from_vector_store(self.store, embed_model=self.embed_model)
        retriever = index.as_retriever(
            similarity_top_k=limit, filters=MetadataFilters(filters=[allowed])
        )
        return [
            Passage(hit.node.metadata["source"], hit.node.get_content(), hit.score or 0.0)
            for hit in retriever.retrieve(question)
        ]
