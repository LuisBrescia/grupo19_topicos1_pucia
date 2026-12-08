"""Banco vetorial (ChromaDB) com isolamento dos trechos por usuário (RNF03)."""
from dataclasses import dataclass
from functools import lru_cache

import chromadb

from ..config import get_settings
from .chunking import Chunk
from .embeddings import get_embedder

MATERIALS = "materiais"
ENEM = "enem"


@dataclass
class Hit:
    material_id: str
    location: str
    text: str
    distance: float


@lru_cache
def _client():
    return chromadb.PersistentClient(path=str(get_settings().chroma_dir))


def _collection(name: str):
    emb = get_embedder()
    # o nome da coleção inclui o embedder para nunca misturar espaços vetoriais diferentes
    return _client().get_or_create_collection(
        f"{name}__{emb.name}".replace(":", "-").replace("/", "-")[:60],
        embedding_function=None,
        metadata={"hnsw:space": "cosine"},
    )


def add_chunks(collection: str, owner: str, material_id: str, chunks: list[Chunk], batch: int = 64) -> None:
    col = _collection(collection)
    emb = get_embedder()
    for i in range(0, len(chunks), batch):
        part = chunks[i : i + batch]
        col.add(
            ids=[f"{material_id}:{c.index}" for c in part],
            documents=[c.text for c in part],
            embeddings=emb.embed([c.text for c in part]),
            metadatas=[{"owner": owner, "material_id": material_id, "location": c.location, "idx": c.index} for c in part],
        )


def delete_material(collection: str, material_id: str) -> None:
    _collection(collection).delete(where={"material_id": material_id})


def search(collection: str, query: str, k: int, owner: str | None = None, material_ids: list[str] | None = None) -> list[Hit]:
    col = _collection(collection)
    conds = []
    if owner is not None:
        conds.append({"owner": owner})
    if material_ids:
        conds.append({"material_id": {"$in": material_ids}})
    where = None if not conds else conds[0] if len(conds) == 1 else {"$and": conds}
    if col.count() == 0:
        return []
    res = col.query(
        query_embeddings=get_embedder().embed([query]), n_results=k, where=where,
        include=["documents", "metadatas", "distances"],
    )
    hits = []
    for doc, meta, dist in zip(res["documents"][0], res["metadatas"][0], res["distances"][0]):
        hits.append(Hit(meta["material_id"], meta.get("location", ""), doc, float(dist)))
    max_d = get_settings().rag_max_distance
    if max_d is not None:
        hits = [h for h in hits if h.distance <= max_d]
    return hits


def count(collection: str) -> int:
    return _collection(collection).count()
