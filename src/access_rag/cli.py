"""Command line: index the documents, log in, then ask a question."""

import argparse
import os
from pathlib import Path

import jwt

from .agent import answer_question
from .demo_login import AUDIENCE, ISSUER, PEOPLE, DemoLogin
from .ingest import read_corpus
from .llm import OpenAICompatibleLLM
from .setup import make_search
from .sso import Sso, online_keys


def main() -> None:
    parser = argparse.ArgumentParser(prog="access-rag")
    commands = parser.add_subparsers(dest="command", required=True)
    index = commands.add_parser("index", help="index a folder of Markdown files")
    index.add_argument("folder", nargs="?", default="corpus", type=Path)
    login = commands.add_parser("login", help="print a demo token")
    login.add_argument("name", choices=PEOPLE)
    ask = commands.add_parser("ask", help="ask a question")
    ask.add_argument("question")
    ask.add_argument(
        "--token",
        default=os.getenv("ACCESS_RAG_TOKEN"),
        help="the token from the company login. ACCESS_RAG_TOKEN keeps it out of the history",
    )
    args = parser.parse_args()

    if args.command == "login":
        print(DemoLogin(Path("runtime")).token(args.name))
        return
    if args.command == "index":
        try:
            nodes = read_corpus(args.folder)
            make_search().rebuild(nodes)
        except ValueError as error:
            parser.error(str(error))
        print(f"{len(nodes)} sections indexed")
        return

    if not args.token:
        parser.error("no token: use --token or ACCESS_RAG_TOKEN")
    jwks_url = os.getenv("SSO_JWKS_URL")
    if not jwks_url and (os.getenv("SSO_ISSUER") or os.getenv("SSO_AUDIENCE")):
        parser.error("SSO_JWKS_URL is missing: refusing to fall back to the demo login")
    sso = Sso(
        online_keys(jwks_url) if jwks_url else DemoLogin(Path("runtime")).find_key,
        os.getenv("SSO_ISSUER") or ISSUER,
        os.getenv("SSO_AUDIENCE") or AUDIENCE,
    )
    try:
        user = sso.user(args.token)
    except jwt.PyJWTError as error:
        parser.error(f"token refused: {error}")
    answer = answer_question(args.question, user, make_search(), OpenAICompatibleLLM())
    print(answer.text)
    for citation in answer.citations:
        print(f'  [{citation.source}] "{citation.quote}"')


if __name__ == "__main__":
    main()
