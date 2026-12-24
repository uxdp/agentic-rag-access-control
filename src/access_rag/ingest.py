"""Read the documents, cut them by heading, and store each piece with its access roles."""

import re
from pathlib import Path

from llama_index.core.schema import TextNode

EVERYONE = "everyone"


def read_document(path: Path) -> tuple[dict[str, str], str]:
    """Split the header between the two '---' lines from the text."""
    try:
        _, header, text = path.read_text(encoding="utf-8").split("---\n", 2)
        fields = dict(line.split(": ", 1) for line in header.strip().splitlines())
    except ValueError as error:  # Includes files that are not text.
        raise ValueError(f"{path.name}: the header is missing or damaged") from error
    for name in ("title", "roles"):
        # No default: a document without roles stops the ingestion instead of being public.
        if not fields.get(name, "").strip():
            raise ValueError(f"{path.name}: no {name} in the header")
    return fields, text.strip()


def read_corpus(folder: Path) -> list[TextNode]:
    """One node per section: a section answers one question, a fixed-size cut may split it."""
    nodes = []
    for path in sorted(folder.glob("*.md")):
        fields, text = read_document(path)
        roles = [role.strip() for role in fields["roles"].split(",")]
        for section in re.split(r"^# ", text, flags=re.MULTILINE)[1:]:
            heading, _, body = section.partition("\n")
            node_id = f"{path.stem}#{heading.strip().lower().replace(' ', '-')}"
            if any(node.metadata["source"] == node_id for node in nodes):
                raise ValueError(f"{path.name}: two sections are called {heading.strip()}")
            nodes.append(
                TextNode(
                    text=f"{fields['title']} / {heading.strip()}\n{body.strip()}",
                    metadata={"source": node_id, "roles": roles},
                    excluded_embed_metadata_keys=["source", "roles"],
                )
            )
    return nodes
