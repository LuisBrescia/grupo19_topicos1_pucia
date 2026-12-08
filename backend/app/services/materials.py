"""Ingestão de materiais: validação, armazenamento seguro em disco e indexação (RF04–RF06, RNF12)."""
import hashlib
import json
import logging
import uuid
from pathlib import Path

from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import Material, User
from ..errors import PuciaError
from . import vectorstore
from .chunking import split_sections
from .extraction import Section, extract_sections, validate_file

log = logging.getLogger("pucia.materials")


def user_dir(user_id: int) -> Path:
    d = get_settings().uploads_dir / str(user_id)
    d.mkdir(parents=True, exist_ok=True)
    return d


def _paths(m: Material) -> tuple[Path, Path]:
    d = user_dir(m.user_id)
    # nome interno = uuid (nunca o nome enviado), evitando path traversal e colisões
    return d / f"{m.id}{m.extension}", d / f"{m.id}.sections.json"


def ingest(db: Session, user: User, filename: str, data: bytes) -> Material:
    ext = validate_file(filename, data)
    safe_name = Path(filename).name[:255] or f"material{ext}"
    m = Material(
        id=str(uuid.uuid4()), user_id=user.id, original_name=safe_name, extension=ext,
        size_bytes=len(data), sha256=hashlib.sha256(data).hexdigest(), status="processando",
    )
    raw_path, sec_path = _paths(m)
    raw_path.write_bytes(data)
    # integridade: confere o que foi gravado com o que foi recebido
    if hashlib.sha256(raw_path.read_bytes()).hexdigest() != m.sha256:
        raw_path.unlink(missing_ok=True)
        raise PuciaError("Falha ao salvar o arquivo. Tente enviar novamente.", 500)
    db.add(m)
    db.commit()

    try:
        sections = extract_sections(ext, data)
        s = get_settings()
        chunks = split_sections(sections, s.chunk_size, s.chunk_overlap)
        sec_path.write_text(json.dumps([sec.__dict__ for sec in sections], ensure_ascii=False), encoding="utf-8")
        vectorstore.add_chunks(vectorstore.MATERIALS, str(user.id), m.id, chunks)
        m.status, m.n_chunks, m.n_chars = "pronto", len(chunks), sum(len(x.text) for x in sections)
        db.commit()
    except PuciaError as exc:
        _mark_error(db, m, exc.message)
        raise
    except Exception as exc:
        log.exception("Falha ao processar material %s", m.id)
        _mark_error(db, m, "Falha inesperada ao processar o material.")
        raise PuciaError("Falha inesperada ao processar o material. Tente novamente.", 500) from exc
    return m


def _mark_error(db: Session, m: Material, msg: str) -> None:
    m.status, m.error = "erro", msg
    db.commit()
    try:
        vectorstore.delete_material(vectorstore.MATERIALS, m.id)
    except Exception:
        log.exception("Falha ao limpar vetores do material %s", m.id)


def list_for(db: Session, user: User) -> list[Material]:
    return db.query(Material).filter(Material.user_id == user.id).order_by(Material.created_at.desc()).all()


def get_owned(db: Session, user: User, material_id: str, require_ready: bool = True) -> Material:
    m = db.get(Material, material_id)
    if m is None or m.user_id != user.id:  # não revela a existência de materiais de outros usuários
        raise PuciaError("Material não encontrado.", 404)
    if require_ready and m.status != "pronto":
        raise PuciaError(f"O material \"{m.original_name}\" não está pronto para uso (situação: {m.status}).", 409)
    return m


def load_sections(m: Material) -> list[Section]:
    _, sec_path = _paths(m)
    if not sec_path.exists():
        raise PuciaError("O conteúdo processado deste material não foi encontrado. Envie-o novamente.", 410)
    return [Section(**d) for d in json.loads(sec_path.read_text(encoding="utf-8"))]


def delete(db: Session, m: Material) -> None:
    vectorstore.delete_material(vectorstore.MATERIALS, m.id)
    for p in _paths(m):
        p.unlink(missing_ok=True)
    db.delete(m)
    db.commit()
