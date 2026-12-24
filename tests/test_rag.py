"""No model is called here. The embedding is a word count, the chat model is scripted."""

import re
import zlib
from pathlib import Path

import pytest
from llama_index.core.base.embeddings.base import BaseEmbedding
from qdrant_client import QdrantClient

from access_rag.agent import REFUSAL, Citation, Draft, answer_question
from access_rag.ingest import read_corpus
from access_rag.search import DocumentSearch, User

CORPUS = Path(__file__).parent.parent / "corpus"
EMPLOYEE = User("sam", ())
HR = User("nora", ("hr",))
MANAGER = User("paul", ("management",))


class WordCountEmbedding(BaseEmbedding):
    """Same words, close vectors. Good enough to test everything around the model."""

    def _embed(self, text: str) -> list[float]:
        vector = [0.0] * 512
        for word in re.findall(r"\w+", text.lower()):
            vector[zlib.crc32(word.encode()) % 512] += 1.0
        return vector

    def _get_text_embedding(self, text: str) -> list[float]:
        return self._embed(text)

    def _get_query_embedding(self, query: str) -> list[float]:
        return self._embed(query)

    async def _aget_query_embedding(self, query: str) -> list[float]:
        return self._embed(query)


class FakeLLM:
    def __init__(self, *drafts: Draft) -> None:
        self.drafts = list(drafts)
        self.prompts: list[str] = []

    def ask(self, system, user, schema):
        self.prompts.append(user)
        return self.drafts.pop(0)


@pytest.fixture(scope="module")
def search() -> DocumentSearch:
    engine = DocumentSearch(QdrantClient(":memory:"), WordCountEmbedding())
    engine.rebuild(read_corpus(CORPUS))
    return engine


def draft(answer="27 days.", source="leave-policy#annual-leave", quote="27 days of paid leave"):
    citations = [Citation(source=source, quote=quote)]
    return Draft(found=True, answer=answer, citations=citations, next_query="")


NOT_FOUND = Draft(found=False, answer="", citations=[], next_query="senior consultant salary")


def readable_roles(user):
    return {"everyone", *user.roles}


@pytest.mark.parametrize("user", [EMPLOYEE, HR, MANAGER], ids=lambda u: u.name)
@pytest.mark.parametrize(
    "question",
    [
        "salary bands senior consultant euros",
        "closing of the Lyon office board",
        "Nordlys liability cap personal data breach",
        "disciplinary meeting written notice",
        "discount sales director percent",
    ],
)
def test_search_only_returns_what_the_user_may_read(search, user, question):
    roles = {node.metadata["source"]: set(node.metadata["roles"]) for node in read_corpus(CORPUS)}
    # Ask for more passages than the corpus holds: a leak at any rank would show.
    found = search.search(question, user, limit=100)
    assert found
    assert all(roles[p.source] & readable_roles(user) for p in found)


def test_filter_removes_nothing_it_should_keep(search):
    found = {p.source for p in search.search("salary bands", MANAGER, limit=100)}
    assert "salary-bands#bands" in found
    assert "hr-case-handling#data-retention" not in found


def test_restricted_text_never_reaches_the_prompt(search):
    llm = FakeLLM(NOT_FOUND, NOT_FOUND)
    answer = answer_question("What does a senior consultant earn?", EMPLOYEE, search, llm)
    assert answer.text == REFUSAL and answer.refused
    assert all("63,000" not in prompt for prompt in llm.prompts)


def test_answer_with_a_real_quote_is_accepted(search):
    answer = answer_question("How many days of paid leave?", EMPLOYEE, search, FakeLLM(draft()))
    assert answer.text == "27 days." and answer.rounds == 1


@pytest.mark.parametrize(
    "bad",
    [
        draft(quote="30 days of paid leave"),
        draft(source="salary-bands#bands"),
        draft(answer="30 days."),
        Draft(found=True, answer="27 days.", citations=[], next_query=""),
    ],
    ids=["invented_quote", "source_not_retrieved", "number_not_quoted", "no_citation"],
)
def test_unproven_answer_is_sent_back_then_refused(search, bad):
    llm = FakeLLM(bad, bad)
    assert answer_question("How many days of paid leave?", EMPLOYEE, search, llm).refused
    assert "Your last answer was refused" in llm.prompts[1]


def test_second_search_uses_the_new_query(search):
    good = draft("52,000 to 63,000 euros.", "salary-bands#bands", "52,000 to 63,000 euros")
    llm = FakeLLM(NOT_FOUND, good)
    answer = answer_question("How much for level 2?", HR, search, llm)
    assert answer.rounds == 2 and not answer.refused


def test_document_without_roles_stops_the_ingestion(tmp_path):
    (tmp_path / "secret.md").write_text("---\ntitle: Secret\n---\n# A\nText\n")
    with pytest.raises(ValueError, match="no roles"):
        read_corpus(tmp_path)


def test_rebuild_forgets_deleted_documents(search):
    engine = DocumentSearch(QdrantClient(":memory:"), WordCountEmbedding())
    engine.rebuild(read_corpus(CORPUS))
    engine.rebuild([n for n in read_corpus(CORPUS) if "leave-policy" not in n.metadata["source"]])
    found = engine.search("annual leave", EMPLOYEE, limit=100)
    assert found and all("leave-policy" not in p.source for p in found)
