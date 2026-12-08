"""Divisão do texto em trechos (chunks) para indexação vetorial."""
from dataclasses import dataclass

from .extraction import Section


@dataclass
class Chunk:
    index: int
    location: str
    text: str


def split_sections(sections: list[Section], size: int, overlap: int) -> list[Chunk]:
    chunks: list[Chunk] = []
    for sec in sections:
        for piece in _split_text(sec.text, size, overlap):
            chunks.append(Chunk(len(chunks), sec.location, piece))
    return chunks


def _split_text(text: str, size: int, overlap: int) -> list[str]:
    text = text.strip()
    if len(text) <= size:
        return [text] if text else []
    out, start = [], 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            # tenta cortar em fronteira natural (parágrafo, frase, espaço)
            window = text[start:end]
            for sep in ("\n\n", "\n", ". ", " "):
                cut = window.rfind(sep)
                if cut > size * 0.5:
                    end = start + cut + len(sep)
                    break
        piece = text[start:end].strip()
        if piece:
            out.append(piece)
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)
    return out
