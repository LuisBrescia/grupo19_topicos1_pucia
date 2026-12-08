"""Carga inicial da base do ENEM (Portal de Dados Abertos / INEP).

As provas do ENEM servem apenas como referência de estilo e dificuldade na geração de questões.
Baixe os cadernos de prova (PDF) em https://www.gov.br/inep/pt-br/areas-de-atuacao/avaliacao-e-exames-educacionais/enem/provas-e-gabaritos
e coloque-os em uma pasta. Depois rode, a partir de `backend/`:

    python -m scripts.load_enem caminho/da/pasta

Os arquivos passam pelo mesmo processo dos materiais: extração, divisão em trechos e embeddings (ChromaDB).
"""
import sys
from pathlib import Path

from app.config import get_settings
from app.services import vectorstore
from app.services.chunking import split_sections
from app.services.extraction import extract_sections


def main(folder: str) -> None:
    files = sorted(p for p in Path(folder).iterdir() if p.suffix.lower() in {".pdf", ".txt", ".docx"})
    if not files:
        sys.exit(f"Nenhum PDF/TXT/DOCX encontrado em {folder}")
    s = get_settings()
    for f in files:
        mid = f"enem-{f.stem}"
        vectorstore.delete_material(vectorstore.ENEM, mid)
        sections = extract_sections(f.suffix.lower(), f.read_bytes())
        # trechos maiores preservam enunciado + alternativas juntos
        chunks = split_sections(sections, s.chunk_size * 2, s.chunk_overlap)
        vectorstore.add_chunks(vectorstore.ENEM, "enem", mid, chunks)
        print(f"{f.name}: {len(chunks)} trechos indexados")
    print(f"Total na base ENEM: {vectorstore.count(vectorstore.ENEM)} trechos")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
