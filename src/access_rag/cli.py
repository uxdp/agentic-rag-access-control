"""Command line: index the documents, then ask a question as someone."""

import argparse
from pathlib import Path

from .agent import answer_question
from .ingest import read_corpus
from .llm import OpenAICompatibleLLM
from .search import User
from .setup import make_search


def main() -> None:
    parser = argparse.ArgumentParser(prog="access-rag")
    commands = parser.add_subparsers(dest="command", required=True)
    index = commands.add_parser("index", help="index a folder of Markdown files")
    index.add_argument("folder", nargs="?", default="corpus", type=Path)
    ask = commands.add_parser("ask", help="ask a question")
    ask.add_argument("question")
    # A real project reads the roles from the SSO token. This option only exists for the demo.
    ask.add_argument("--roles", default="", help="comma-separated, for example hr,management")
    args = parser.parse_args()

    search = make_search()
    if args.command == "index":
        nodes = read_corpus(args.folder)
        search.rebuild(nodes)
        print(f"{len(nodes)} sections indexed")
        return

    roles = tuple(role.strip() for role in args.roles.split(",") if role.strip())
    answer = answer_question(args.question, User("demo", roles), search, OpenAICompatibleLLM())
    print(answer.text)
    for citation in answer.citations:
        print(f'  [{citation.source}] "{citation.quote}"')


if __name__ == "__main__":
    main()
