"""What happens when things go wrong: empty or damaged documents, a model or a search that does
not answer, weak evidence, a careless setup. Each test names one failure."""

import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from qdrant_client import QdrantClient
from test_rag import CORPUS, EMPLOYEE, FakeLLM, WordCountEmbedding, draft

from access_rag import cli
from access_rag import setup as search_setup
from access_rag.agent import REFUSAL, UNAVAILABLE, Citation, Draft, answer_question, unproven
from access_rag.demo_login import DemoLogin
from access_rag.ingest import read_corpus
from access_rag.llm import ModelError, OpenAICompatibleLLM
from access_rag.search import DocumentSearch, Passage

HEADER = "---\ntitle: Notes\nroles: hr\n---\n"


class DownEmbedding(WordCountEmbedding):
    def _get_text_embeddings(self, texts):
        raise ConnectionError("embedding server down")

    def _get_query_embedding(self, query):
        raise ConnectionError("embedding server down")


class DownLLM(FakeLLM):
    def ask(self, system, user, schema):
        raise ModelError("The model did not answer")


@pytest.fixture
def search():
    engine = DocumentSearch(QdrantClient(":memory:"), WordCountEmbedding())
    engine.rebuild(read_corpus(CORPUS))
    return engine


# The documents


@pytest.mark.parametrize(
    "content",
    [b"", b"No header here", b"---\ntitle Notes\n---\n", b"---\ntitle: \xff\xfe\n---\n"],
    ids=["empty file", "no header", "damaged header", "not text"],
)
def test_damaged_document_stops_the_ingestion_and_names_the_file(tmp_path, content):
    (tmp_path / "notes.md").write_bytes(content)
    with pytest.raises(ValueError, match="notes.md"):
        read_corpus(tmp_path)


def test_a_hash_inside_a_sentence_does_not_cut_the_section(tmp_path):
    (tmp_path / "notes.md").write_text(HEADER + "# Languages\nWe use C# and Python.\n")
    assert [node.metadata["source"] for node in read_corpus(tmp_path)] == ["notes#languages"]


def test_two_sections_with_the_same_name_are_refused(tmp_path):
    (tmp_path / "notes.md").write_text(HEADER + "# Rules\nOne.\n# Rules\nTwo.\n")
    with pytest.raises(ValueError, match="two sections"):
        read_corpus(tmp_path)


def test_empty_folder_keeps_the_old_index(search, tmp_path):
    with pytest.raises(ValueError, match="no document"):
        search.rebuild(read_corpus(tmp_path))
    assert search.search("annual leave", EMPLOYEE)


def test_embedding_failure_during_indexing_keeps_the_old_index(search):
    working, search.embed_model = search.embed_model, DownEmbedding()
    with pytest.raises(ConnectionError):
        search.rebuild(read_corpus(CORPUS))
    search.embed_model = working
    assert search.search("annual leave", EMPLOYEE)


# The question, the model and the search


@pytest.mark.parametrize("question", ["", "  \n"])
def test_empty_question_does_not_call_the_model(search, question):
    llm = FakeLLM()
    assert answer_question(question, EMPLOYEE, search, llm).text == REFUSAL
    assert llm.prompts == []


def test_a_failure_does_not_look_like_a_missing_document(search):
    assert answer_question("Leave?", EMPLOYEE, search, DownLLM()).text == UNAVAILABLE
    search.embed_model = DownEmbedding()
    assert answer_question("Leave?", EMPLOYEE, search, FakeLLM()).text == UNAVAILABLE


def test_asking_before_indexing_is_a_clean_failure():
    empty = DocumentSearch(QdrantClient(":memory:"), WordCountEmbedding())
    assert answer_question("Leave?", EMPLOYEE, empty, FakeLLM(draft())).refused


@pytest.mark.parametrize("content", ["", '{"found": tr', '{"found": true}'])
def test_unreadable_model_answer_becomes_one_known_error(monkeypatch, content):
    class Server(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            message = {"role": "assistant", "content": content}
            self.wfile.write(json.dumps({"choices": [{"message": message}]}).encode())

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Server)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_BASE_URL", f"http://127.0.0.1:{server.server_port}/v1")
    try:
        with pytest.raises(ModelError):
            OpenAICompatibleLLM().ask("s", "u", Draft)
    finally:
        server.shutdown()


# The evidence


def check(answer, quote, text):
    citation = Citation(source="s", quote=quote)
    proposed = Draft(found=True, answer=answer, citations=[citation], next_query="")
    return unproven(proposed, [Passage("s", text, 1.0)])


def test_one_letter_is_not_a_proof():
    assert check("Yes, always.", "e", "The office is closed.")


def test_part_of_a_number_is_not_a_proof():
    assert check("It is 1 percent.", "a rate of 3.1 percent", "a rate of 3.1 percent")


@pytest.mark.parametrize("answer", ["3,1 %", "3.1 percent"])
def test_french_and_english_numbers_are_the_same(answer):
    assert not check(answer, "a rate of 3.1 percent", "a rate of 3.1 percent")


def test_thousands_can_be_written_with_a_space_or_a_comma():
    assert not check("52 000 euros", "from 52,000 euros", "from 52,000 euros")


# The setup


def test_the_evaluation_never_touches_the_real_server(monkeypatch):
    """Found by the security audit: it used to empty the real collection."""
    monkeypatch.setenv("QDRANT_URL", "http://127.0.0.1:1")
    monkeypatch.setattr(search_setup, "OpenAILikeEmbedding", lambda **_: WordCountEmbedding())
    engine = search_setup.make_search(":memory:")
    engine.rebuild(read_corpus(CORPUS))  # Would fail here: nothing listens on port 1.
    assert engine.search("annual leave", EMPLOYEE)


def test_half_configured_login_does_not_fall_back_to_the_demo(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("SSO_JWKS_URL", raising=False)
    monkeypatch.setenv("SSO_ISSUER", "https://login.example.com")
    monkeypatch.setattr(sys, "argv", ["access-rag", "ask", "Leave?", "--token", "x"])
    with pytest.raises(SystemExit):
        cli.main()


def test_the_demo_key_is_readable_by_its_owner_only(tmp_path):
    DemoLogin(tmp_path)
    assert (tmp_path / "demo-key.pem").stat().st_mode & 0o077 == 0
