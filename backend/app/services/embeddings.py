"""Geração de embeddings — independente do banco vetorial (RNF08 / RNF09)."""
import hashlib
import math
import re
from functools import lru_cache
from typing import Protocol

import httpx

from ..config import get_settings
from ..errors import AIUnavailableError


class Embedder(Protocol):
    name: str

    def embed(self, texts: list[str]) -> list[list[float]]: ...


class ChromaDefaultEmbedder:
    """Modelo ONNX local all-MiniLM-L6-v2 distribuído com o ChromaDB (sem custo, sem rede após o 1º download)."""

    name = "chroma-default"

    def __init__(self):
        from chromadb.utils.embedding_functions import DefaultEmbeddingFunction

        self._fn = DefaultEmbeddingFunction()

    def embed(self, texts):
        return [list(map(float, v)) for v in self._fn(texts)]


class OllamaEmbedder:
    """Embeddings via Ollama local (ex.: nomic-embed-text, bge-m3)."""

    def __init__(self, url: str, model: str):
        self.url, self.model, self.name = url.rstrip("/"), model, f"ollama-{model}"

    def embed(self, texts):
        try:
            r = httpx.post(f"{self.url}/api/embed", json={"model": self.model, "input": texts}, timeout=120)
            r.raise_for_status()
            return r.json()["embeddings"]
        except (httpx.HTTPError, KeyError) as exc:
            raise AIUnavailableError("O serviço de embeddings (Ollama) está indisponível.") from exc


class HashEmbedder:
    """Embedding léxico determinístico (bag of words com hashing). Usado em testes, sem dependências externas."""

    name = "hash"
    dim = 512

    def embed(self, texts):
        out = []
        for t in texts:
            v = [0.0] * self.dim
            for tok in re.findall(r"\w+", t.lower()):
                if len(tok) < 3:
                    continue
                h = int(hashlib.md5(tok.encode()).hexdigest(), 16)
                v[h % self.dim] += 1.0
            norm = math.sqrt(sum(x * x for x in v)) or 1.0
            out.append([x / norm for x in v])
        return out


@lru_cache
def get_embedder() -> Embedder:
    s = get_settings()
    if s.embedding_provider == "ollama":
        return OllamaEmbedder(s.ollama_url, s.ollama_embedding_model)
    if s.embedding_provider == "hash":
        return HashEmbedder()
    return ChromaDefaultEmbedder()
