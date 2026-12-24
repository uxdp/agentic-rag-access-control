"""Search in Qdrant through LlamaIndex. The access filter lives here."""

from dataclasses import dataclass

from langsmith import traceable
from llama_index.core import StorageContext, VectorStoreIndex
from llama_index.core.base.embeddings.base import BaseEmbedding
from llama_index.core.schema import MetadataMode, TextNode
from llama_index.core.vector_stores import FilterOperator, MetadataFilter, MetadataFilters
from llama_index.vector_stores.qdrant import QdrantVectorStore
from qdrant_client import QdrantClient

from .ingest import EVERYONE

COLLECTION = "documents"


class SearchError(Exception):
    """The search engine or the embedding server did not answer."""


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
        if not nodes:
            raise ValueError("no document to index: the old index is kept")
        # The slow and fragile step comes first. If it fails, the old index is still there.
        texts = [node.get_content(metadata_mode=MetadataMode.EMBED) for node in nodes]
        for node, vector in zip(nodes, self.embed_model.get_text_embedding_batch(texts)):
            node.embedding = vector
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
        try:
            hits = retriever.retrieve(question)
        except Exception as error:  # No index, closed port, timeout: same for the person asking.
            raise SearchError(f"The search did not answer: {type(error).__name__}") from error
        return [
            Passage(hit.node.metadata["source"], hit.node.get_content(), hit.score or 0.0)
            for hit in hits
        ]
