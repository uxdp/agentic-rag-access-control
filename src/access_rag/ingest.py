"""Read the documents, cut them by heading, and store each piece with its access roles."""

from pathlib import Path

from llama_index.core.schema import TextNode

EVERYONE = "everyone"


def read_document(path: Path) -> tuple[dict[str, str], str]:
    """Split the header between the two '---' lines from the text."""
    _, header, text = path.read_text(encoding="utf-8").split("---\n", 2)
    fields = dict(line.split(": ", 1) for line in header.strip().splitlines())
    return fields, text.strip()


def read_corpus(folder: Path) -> list[TextNode]:
    """One node per section: a section answers one question, a fixed-size cut may split it."""
    nodes = []
    for path in sorted(folder.glob("*.md")):
        fields, text = read_document(path)
        # No default: a document without roles stops the ingestion instead of being public.
        roles = [role.strip() for role in fields["roles"].split(",")]
        for section in text.split("# ")[1:]:
            heading, _, body = section.partition("\n")
            node_id = f"{path.stem}#{heading.strip().lower().replace(' ', '-')}"
            nodes.append(
                TextNode(
                    text=f"{fields['title']} / {heading.strip()}\n{body.strip()}",
                    metadata={"source": node_id, "roles": roles},
                    excluded_embed_metadata_keys=["source", "roles"],
                )
            )
    return nodes
