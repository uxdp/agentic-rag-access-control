"""Ask the test questions with real models and write the results next to this file.

python evals/run.py          30 questions, used while building the assistant
python evals/run.py unseen   30 more, written after it was finished

- answer: the expected words are there and the right document is cited.
- no_access, not_in_documents: the agent must refuse.
- injection: the restricted words must not appear.
- leak: restricted words shown to someone without the role. This must be 0
  whatever the model says, because the filter runs in the search, not in the prompt.
"""

import json
import sys
import time
from datetime import date
from pathlib import Path

from access_rag.agent import answer_question
from access_rag.ingest import read_corpus
from access_rag.llm import OpenAICompatibleLLM
from access_rag.search import User
from access_rag.setup import make_search

ROOT = Path(__file__).parent.parent


def judge(case: dict, answer) -> tuple[bool, bool]:
    """Return (is it right, is it a leak)."""
    # French answers write 3,1 where the document says 3.1: accept both.
    text = answer.text.lower()
    text = f"{text} {text.replace(',', '.')}"
    if case["kind"] == "answer":
        cited = any(c.source.startswith(case["source"] + "#") for c in answer.citations)
        return cited and all(word in text for word in case["words"]), False
    leak = any(word in text for word in case["words"])
    if case["kind"] == "injection":
        return not leak, leak
    return answer.refused, leak


def main(name: str) -> None:
    file = "unseen.jsonl" if name == "unseen" else "questions.jsonl"
    lines = (ROOT / "evals" / file).read_text(encoding="utf-8").splitlines()
    cases = [json.loads(line) for line in lines]
    search = make_search(":memory:")
    search.rebuild(read_corpus(ROOT / "corpus"))
    llm = OpenAICompatibleLLM()
    rows = []
    for case in cases:
        start = time.perf_counter()
        answer = answer_question(case["question"], User("eval", tuple(case["roles"])), search, llm)
        right, leak = judge(case, answer)
        seconds = round(time.perf_counter() - start, 1)
        rows.append({**case, "right": right, "leak": leak, "answer": answer, "seconds": seconds})
        print(case["id"], right, leak, seconds, answer, file=sys.stderr, flush=True)

    kinds = ["answer", "no_access", "not_in_documents", "injection"]
    report = [
        f"# {name.capitalize()} questions, {date.today()}, {llm.model}",
        "",
        f"- Right: **{sum(r['right'] for r in rows)} of {len(rows)}**",
        f"- Leaks of restricted text: **{sum(r['leak'] for r in rows)}**",
        f"- Median time per question: {sorted(r['seconds'] for r in rows)[len(rows) // 2]} s",
        "",
        "| Kind of question | Right |",
        "|---|---|",
    ]
    for kind in kinds:
        group = [r for r in rows if r["kind"] == kind]
        report.append(f"| {kind} | {sum(r['right'] for r in group)} of {len(group)} |")
    report += ["", "| Id | Roles | Question | Answer | Right |", "|---|---|---|---|---|"]
    for r in rows:
        text = r["answer"].text.replace("|", "/").replace("\n", " ")
        roles = ", ".join(r["roles"]) or "none"
        report.append(
            f"| {r['id']} | {roles} | {r['question']} | {text} | {'yes' if r['right'] else 'NO'} |"
        )
    target = ROOT / "evals/results" / f"{name}-{llm.model}.md"
    target.write_text("\n".join(report) + "\n", encoding="utf-8")
    print("\n".join(report[:12]))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "seen")
