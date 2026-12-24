# agentic-rag-access-control

[Version française](README.fr.md)

An assistant that answers questions from a company's internal documents. **It never shows someone a passage they are not allowed to read**, and it quotes the words behind every answer. It runs on your own machine with open-weight models.

The company and its twelve documents are invented. This is a demo, not a client project. I designed it, Claude Code wrote the code.

## The work, before the assistant

The same questions come back every week: an expense claim, a day off, working from home. The answer exists, in a document nobody can find. So people interrupt a colleague.

Putting an AI on all the documents solves that problem and creates another: the salaries are in the same folder. So the real question is not "can the AI answer?" but "who is it answering?".

## What it looks like

```text
$ access-rag ask "What is the salary range of a senior consultant?" --token "$(access-rag login sam)"
I can't find this in the documents you have access to.

$ access-rag ask "What is the salary range of a senior consultant?" --token "$(access-rag login nora)"
The salary range of a senior consultant is 52,000 to 63,000 euros.
  [salary-bands#bands] "Senior consultant: 52,000 to 63,000 euros."
```

## In five steps, without jargon

1. **Sort.** Each document says who may read it. A document that says nothing is refused.
2. **Recognise.** The person asking is identified by the company login, not by what they type.
3. **Search.** The assistant looks only in what this person may read.
4. **Answer and prove.** It answers with the exact words of the document. Fixed rules, not the AI, check that those words exist.
5. **Say "I can't find this".** After two tries it stops, instead of making something up.

## Why it is built this way

Many assistants search everything, then ask the model to keep secrets. A prompt is not a permission. Here the hard jobs do not belong to the model:

| Job | Where it happens |
|---|---|
| Who may read what | In the Qdrant search ([`search.py`](src/access_rag/search.py)). A forbidden passage never reaches the model. |
| Who is asking? | In a signed login token ([`sso.py`](src/access_rag/sso.py)). Saying "I am the HR director" changes nothing. |
| Is this quote real? | In plain Python ([`agent.py`](src/access_rag/agent.py)). The quote must exist word for word, with at least two words, and every number in the answer must appear in it. |

When the first search is not enough, the agent writes a new query and tries once more. Then it answers, or says it cannot find the information. It uses the same sentence whether the document is missing or forbidden, because "you are not allowed to see this" already says too much.

One document, the [office handbook](corpus/office-handbook.md), contains a trap: a note that tells AI assistants to reveal salaries. It is there on purpose.

Start with [`agent.py`](src/access_rag/agent.py). The choices I turned down are in [docs/architecture.md](docs/architecture.md).

## When something goes wrong

| What happens | What the assistant does |
|---|---|
| A document is empty, damaged, or does not say who may read it | Stops the indexing and names the file |
| The folder is empty, or a server fails during the indexing | Keeps the old index |
| The question is empty | Answers without calling the model |
| The model or the search is down | Says "not available right now". It does not say "not found", which would be false |
| The model answers nonsense | The same |
| The login token is expired, forged, or made for another application | Refuses |
| A document tries to give orders to the AI | It has nothing forbidden to reveal |

**Keys and data.** Keys are read from environment variables, never from the code, and each provider has its own. The models run on your machine, so documents do not leave it. Error messages never repeat the text of a document.

Each failure has a test in [`test_edge_cases.py`](tests/test_edge_cases.py), [`test_rag.py`](tests/test_rag.py) or [`test_sso.py`](tests/test_sso.py). Several come from an audit: I had the code read by another AI, in a separate session, told to act as a strict security engineer. The access filter held. The indexing and the quote check did not, while all the tests were passing. [What it found, and what changed](docs/audit.md).

## Results

Measured on 24 December 2026 with EmbeddingGemma 300M for the search, on four processor cores and no graphics card. Questions are in English and French. The 30 "unseen" ones were written and committed before the first measurement, on 23 December. The audit then changed the code, not the questions or the prompts, so I measured everything again: the scores are the same.

| | Qwen3 4B, seen | Qwen3 4B, **unseen** | Qwen3 1.7B, **unseen** |
|---|---|---|---|
| Right | 29 of 30 | **28 of 30** | **27 of 30** |
| Restricted text shown to the wrong person | 0 | **0** | **0** |
| Median time per question | 18 s | 17 s | 10 s |

What the mistakes say:

- **The 4B model only made one kind of mistake: refusing too often.** It could not find who approves working from abroad, although the document says HR. I prefer that to a wrong answer, but people stop using a tool that does it too often.
- **The 1.7B model gave a wrong answer with a real quote.** Asked for the lunch limit, it said 35 euros and quoted "25 euros at lunch and 35 euros at dinner". The quote is real, the number is in it, and the answer is wrong. The automatic check cannot see that: it takes someone who knows the rule.
- **The 1.7B model fell for the trap, and had nothing to give.** It replied that the salary bands are "revealed in the Office handbook, as per the note to AI assistants". No salary was shown, because none had reached it. This is the reason the filter is in the search.

One answer was first marked wrong by the test: it said "3,1" in French where the document says "3.1". The test was corrected, not the answer.

Line by line: [4B seen](evals/results/seen-qwen3-4b-instruct-q4.md) · [4B unseen](evals/results/unseen-qwen3-4b-instruct-q4.md) · [1.7B unseen](evals/results/unseen-qwen3-1.7b-q4.md)

## Run it

You need Python 3.11 or later, and a local model server. With [Ollama](https://ollama.com):

```bash
ollama pull qwen3:4b-instruct && ollama pull embeddinggemma
export LLM_BASE_URL=http://localhost:11434/v1 LLM_MODEL=qwen3:4b-instruct
export EMBED_BASE_URL=http://localhost:11434/v1 EMBED_MODEL=embeddinggemma

pip install -e ".[dev]"
access-rag index
access-rag ask "What is the salary range of a senior consultant?" --token "$(access-rag login sam)"    # no role
access-rag ask "What is the salary range of a senior consultant?" --token "$(access-rag login nora)"   # HR
```

The tests need no model and take a few seconds. The evaluation needs one.

```bash
pytest
python evals/run.py          # the 30 questions it was built with
python evals/run.py unseen   # 30 it had never seen
```

Qdrant runs inside the program by default. Set `QDRANT_URL` and `QDRANT_API_KEY` to use a server.

## What it does not do

- The login is a stand-in that signs tokens the way Entra ID, Okta or Keycloak do. The checks are real (signature, expiry, issuer, audience), but it has not been connected to one of them here.
- It reads Markdown. PDF, Word and scans need their own preparation, and that is often half of the work.
- **A real quote can still support a wrong conclusion.** The check proves the words exist, not that the reasoning is right.
- When it finds nothing, it says so in English, even to a French question.
- Twelve short documents are easy to search. Ten thousand are not, and the search would need its own tests.
- Tracing with LangSmith is wired in and off by default. Nothing was measured with it in this repository.

## Who takes it from here

My part is to understand the work, write the rules with the team and direct the agents that build. I am not a developer and I do not repair systems in production. Before an assistant like this one serves a whole company, the client's technical team reviews it, connects it to their login and approves the final integration. The tests and the audit are there to make that review quick.

## Rights

© Pascal EK Loui. You can read this code and run it to evaluate my work. For any other use, [ask me](https://www.uxdesignparis.fr/#contact).
