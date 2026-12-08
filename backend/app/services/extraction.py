"""Validação e extração de texto dos materiais (RF04, RF05, RF06 — Paulo Victor e Luís Brescia)."""
import io
from dataclasses import dataclass

from ..config import get_settings
from ..errors import ExtractionError, InvalidFileError

SUPPORTED = {
    ".pdf": "PDF",
    ".pptx": "Apresentação PowerPoint",
    ".docx": "Documento Word",
    ".txt": "Texto",
}

# Assinaturas mínimas para confirmar que o conteúdo corresponde à extensão.
_MAGIC = {".pdf": b"%PDF", ".pptx": b"PK\x03\x04", ".docx": b"PK\x03\x04"}


@dataclass
class Section:
    """Trecho do material com sua localização (página, slide...)."""

    location: str
    text: str


def max_size_for(ext: str) -> int:
    s = get_settings()
    return (s.max_txt_mb if ext == ".txt" else s.max_upload_mb) * 1024 * 1024


def validate_file(filename: str, data: bytes) -> str:
    """Valida formato e tamanho. Retorna a extensão normalizada."""
    ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in SUPPORTED:
        raise InvalidFileError(
            f"Formato de arquivo não suportado. Envie um destes formatos: {', '.join(e[1:].upper() for e in SUPPORTED)}."
        )
    if not data:
        raise InvalidFileError("O arquivo enviado está vazio.")
    limit = max_size_for(ext)
    if len(data) > limit:
        raise InvalidFileError(
            f"O arquivo excede o tamanho máximo de {limit // (1024 * 1024)} MB para arquivos {ext[1:].upper()}."
        )
    magic = _MAGIC.get(ext)
    if magic and not data.startswith(magic):
        raise InvalidFileError(f"O conteúdo do arquivo não corresponde a um {SUPPORTED[ext]} válido.")
    if ext == ".txt":
        _decode_txt(data)  # valida a codificação
    return ext


def _decode_txt(data: bytes) -> str:
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    raise InvalidFileError("Não foi possível ler o arquivo de texto. Salve-o com codificação UTF-8.")


def extract_sections(ext: str, data: bytes) -> list[Section]:
    try:
        sections = _EXTRACTORS[ext](data)
    except (InvalidFileError, ExtractionError):
        raise
    except Exception as exc:  # arquivo corrompido ou protegido
        raise ExtractionError("Não foi possível ler o conteúdo do arquivo. Ele pode estar corrompido ou protegido por senha.") from exc
    sections = [Section(s.location, _clean(s.text)) for s in sections]
    sections = [s for s in sections if s.text]
    if not sections:
        raise ExtractionError(
            "Nenhum texto foi encontrado no arquivo. Materiais compostos apenas por imagens (ex.: PDF escaneado) não são suportados."
        )
    return sections


def _clean(text: str) -> str:
    lines = [" ".join(line.split()) for line in text.replace("\x00", "").splitlines()]
    out, blank = [], False
    for line in lines:
        if line:
            out.append(line)
            blank = False
        elif not blank:
            out.append("")
            blank = True
    return "\n".join(out).strip()


def _pdf(data: bytes) -> list[Section]:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    if reader.is_encrypted:
        try:
            reader.decrypt("")
        except Exception as exc:
            raise ExtractionError("O PDF está protegido por senha e não pode ser processado.") from exc
    return [Section(f"página {i}", page.extract_text() or "") for i, page in enumerate(reader.pages, 1)]


def _pptx(data: bytes) -> list[Section]:
    from pptx import Presentation

    prs = Presentation(io.BytesIO(data))
    out = []
    for i, slide in enumerate(prs.slides, 1):
        parts = []
        for shape in slide.shapes:
            if shape.has_text_frame:
                parts.append(shape.text_frame.text)
            if getattr(shape, "has_table", False) and shape.has_table:
                for row in shape.table.rows:
                    parts.append(" | ".join(c.text for c in row.cells))
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame is not None:
            notes = slide.notes_slide.notes_text_frame.text.strip()
            if notes:
                parts.append(f"Notas: {notes}")
        out.append(Section(f"slide {i}", "\n".join(parts)))
    return out


def _docx(data: bytes) -> list[Section]:
    from docx import Document

    doc = Document(io.BytesIO(data))
    parts = [p.text for p in doc.paragraphs]
    for table in doc.tables:
        for row in table.rows:
            parts.append(" | ".join(c.text for c in row.cells))
    return [Section("documento", "\n".join(parts))]


def _txt(data: bytes) -> list[Section]:
    return [Section("texto", _decode_txt(data))]


_EXTRACTORS = {".pdf": _pdf, ".pptx": _pptx, ".docx": _docx, ".txt": _txt}
