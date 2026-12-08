import io
import os
import tempfile

import pytest

_tmp = tempfile.mkdtemp(prefix="pucia-test-")
os.environ.update(LLM_PROVIDER="fake", EMBEDDING_PROVIDER="hash", DATA_DIR=_tmp, SECRET_KEY="chave-de-teste-com-pelo-menos-32-bytes!!")

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

TEXT = (
    "Fotossíntese é o processo pelo qual plantas convertem energia luminosa em energia química. "
    "Ocorre nos cloroplastos, que contêm clorofila. A fase clara produz ATP e NADPH; "
    "o ciclo de Calvin fixa o carbono do CO2 em glicose."
)


def make_pdf(text: str) -> bytes:
    """PDF mínimo válido com uma página de texto."""
    content = f"BT /F1 12 Tf 50 750 Td ({text}) Tj ET".encode("latin-1", "replace")
    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n" % len(content) + content + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out, offsets = io.BytesIO(), []
    out.write(b"%PDF-1.4\n")
    for i, o in enumerate(objs, 1):
        offsets.append(out.tell())
        out.write(b"%d 0 obj\n" % i + o + b"\nendobj\n")
    xref = out.tell()
    out.write(b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1))
    for off in offsets:
        out.write(b"%010d 00000 n \n" % off)
    out.write(b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, xref))
    return out.getvalue()


def make_docx(text: str) -> bytes:
    from docx import Document

    d = Document()
    d.add_paragraph(text)
    b = io.BytesIO()
    d.save(b)
    return b.getvalue()


def make_pptx(text: str) -> bytes:
    from pptx import Presentation

    p = Presentation()
    s = p.slides.add_slide(p.slide_layouts[1])
    s.shapes.title.text = "Fotossíntese"
    s.placeholders[1].text = text
    b = io.BytesIO()
    p.save(b)
    return b.getvalue()


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


_n = 0


@pytest.fixture
def auth(client):
    global _n
    _n += 1
    r = client.post("/api/auth/register", json={"name": "Estudante", "email": f"aluno{_n}@pucminas.br", "password": "senha1234"})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def material(client, auth):
    r = client.post("/api/materials", headers=auth, files={"file": ("aula.pdf", make_pdf(TEXT), "application/pdf")})
    assert r.status_code == 201, r.text
    return r.json()
