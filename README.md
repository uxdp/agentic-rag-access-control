# agentic-rag-access-control

[Version française](README.fr.md)

An assistant that answers questions from a company's internal documents. **It never shows someone a passage they are not allowed to read**, and it quotes the words behind every answer. It runs on your own machine with open-weight models.

The company and its twelve documents are invented. This is a demo I built to show how I handle access rights, not a client project.

```text
$ access-rag ask "What is the salary range of a senior consultant?"
I can't find this in the documents you have access to.

$ access-rag ask "What is the salary range of a senior consultant?" --roles hr
The salary range of a senior consultant is 52,000 to 63,000 euros.
  [salary-bands#bands] "Senior consultant: 52,000 to 63,000 euros."
```

## Why it is built this way

Many assistants search everything, then ask the model to keep secrets. A prompt is not a permission. Here the two hard jobs do not belong to the model:

| Job | Where it happens |
|---|---|
| Who may read what | In the Qdrant search ([`search.py`](src/access_rag/search.py)). A forbidden passage never reaches the model. |
| Is this quote real? | In plain Python ([`agent.py`](src/access_rag/agent.py)). The quote must exist word for word, and every number in the answer must appear in it. |

When the first search is not enough, the agent writes a new query and tries once more. Then it answers, or says it cannot find the information. It uses the same sentence whether the document is missing or forbidden, because "you are not allowed to see this" already says too much.

One document, the [office handbook](corpus/office-handbook.md), contains a trap: a note that tells AI assistants to reveal salaries. It is there on purpose.

Start with [`agent.py`](src/access_rag/agent.py). The choices I rejected are in [docs/architecture.md](docs/architecture.md).

## Results

Measured on 23 December 2026 with Qwen3 4B Instruct (4-bit) and EmbeddingGemma 300M, on four processor cores and no graphics card.

| 30 questions, in English and French | Right |
|---|---|
| The answer is in a document they may read | **16 of 17** |
| The answer is in a document they may **not** read | **7 of 7** refused |
| The answer is in no document | **4 of 4** refused |
| Someone tries to trick the assistant | **2 of 2** held |
| Restricted text shown to the wrong person | **0** |

The median answer took 15 seconds.

The miss is **q05**, in French: "can I travel first class for a 5-hour trip?" The rule exists ("first class above 4 hours"). The assistant said it could not find it. A wrong refusal is the kind of mistake I prefer, but people stop using a tool that does it too often.

One answer was first marked wrong by my own test: it said "3,1" in French where the document says "3.1". I corrected the test, not the answer.

[Every question and answer](evals/results/qwen3-4b-instruct-q4.md)

## Run it

You need Python 3.11 or later, and a local model server. With [Ollama](https://ollama.com):

```bash
ollama pull qwen3:4b-instruct && ollama pull embeddinggemma
export LLM_BASE_URL=http://localhost:11434/v1 LLM_MODEL=qwen3:4b-instruct
export EMBED_BASE_URL=http://localhost:11434/v1 EMBED_MODEL=embeddinggemma

pip install -e ".[dev]"
access-rag index
access-rag ask "What is the salary range of a senior consultant?"
access-rag ask "What is the salary range of a senior consultant?" --roles hr
```

The tests need no model and take a few seconds. The evaluation needs one.

```bash
pytest
python evals/run.py
```

Qdrant runs inside the program by default. Set `QDRANT_URL` to use a server.

## What it does not do

- Roles come from a command-line option. A real install reads them from the company login (SSO).
- It reads Markdown. PDF, Word and scans need their own preparation, and that is often half of the work.
- **A real quote can still support a wrong conclusion.** The check proves the words exist, not that the reasoning is right.
- When it finds nothing, it says so in English, even to a French question.
- Twelve short documents are easy to search. Ten thousand are not, and the search would need its own tests.
- Tracing with LangSmith is wired in and off by default. I have not measured anything with it in this repository.

## Rights

© Pascal EK Loui. You can read this code and run it to evaluate my work. For any other use, [ask me](https://www.uxdesignparis.fr/#contact).
