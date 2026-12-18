from __future__ import annotations

import re
from typing import Any

HEAD = re.compile(r"^(#{1,4})\s+(.*)$", re.M)


def chunk_markdown(text: str, source: str, max_chars: int = 2800, overlap: int = 400) -> list[dict[str, Any]]:
    sections: list[tuple[str, str]] = []
    last = 0
    title = ""
    for m in HEAD.finditer(text):
        if m.start() > last:
            sections.append((title, text[last : m.start()]))
        title = m.group(2).strip()
        last = m.end()
    sections.append((title, text[last:]))
    chunks: list[dict[str, Any]] = []
    for title, body in sections:
        body = body.strip()
        if not body:
            continue
        start = 0
        while start < len(body):
            end = min(len(body), start + max_chars)
            if end < len(body):
                cut = body.rfind("\n\n", start + max_chars // 2, end)
                if cut == -1:
                    cut = body.rfind(". ", start + max_chars // 2, end)
                end = cut + 1 if cut != -1 else end
            piece = body[start:end].strip()
            if piece:
                chunks.append({"id": f"{source}#{len(chunks)}", "title": title, "source": source, "text": (f"{title}\n" if title else "") + piece})
            if end >= len(body):
                break
            start = max(end - overlap, start + 1)
    return chunks
