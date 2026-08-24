import re


def _clean_markdown(markdown: str) -> str:
    markdown = re.sub(r"```.*?```", " ", markdown, flags=re.DOTALL)
    markdown = re.sub(r"!\[[^]]*]\([^)]*\)", " ", markdown)
    markdown = re.sub(r"\[([^]]+)]\([^)]*\)", r"\1", markdown)
    markdown = re.sub(r"<[^>]+>", " ", markdown)
    markdown = re.sub(r"[ \t]+", " ", markdown)
    markdown = re.sub(r"\n{3,}", "\n\n", markdown)
    return markdown.strip()


def chunk_markdown(markdown: str, chunk_size: int, overlap: int) -> list[str]:
    text = _clean_markdown(markdown)
    if not text:
        return []

    paragraphs = [paragraph.strip() for paragraph in text.split("\n\n") if paragraph.strip()]
    chunks: list[str] = []
    current = ""

    for paragraph in paragraphs:
        pieces = [paragraph[i : i + chunk_size] for i in range(0, len(paragraph), chunk_size)]
        for piece in pieces:
            combined = f"{current}\n\n{piece}".strip() if current else piece
            if len(combined) <= chunk_size:
                current = combined
                continue
            if current:
                chunks.append(current)
                prefix = current[-overlap:] if overlap else ""
                current = f"{prefix}\n\n{piece}".strip()
            else:
                chunks.append(piece)

    if current:
        chunks.append(current)
    return chunks
