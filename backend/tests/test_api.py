from app.services.llm import get_llm

from .conftest import TEXT, make_docx, make_pptx


def test_health(client):
    assert client.get("/api/health").json()["status"] == "ok"


# ---------------------------------------------------------------- autenticação (RNF03)

def test_login_and_wrong_password(client, auth):
    me = client.get("/api/auth/me", headers=auth).json()
    ok = client.post("/api/auth/login", json={"email": me["email"], "password": "senha1234"})
    assert ok.status_code == 200 and ok.json()["access_token"]
    bad = client.post("/api/auth/login", json={"email": me["email"], "password": "errada123"})
    assert bad.status_code == 401 and bad.json()["detail"] == "E-mail ou senha incorretos."


def test_requires_auth(client):
    assert client.get("/api/materials").status_code == 401
    assert client.post("/api/ask", json={"question": "oi?"}).status_code == 401


def test_duplicate_email(client, auth):
    email = client.get("/api/auth/me", headers=auth).json()["email"]
    r = client.post("/api/auth/register", json={"name": "Outro", "email": email, "password": "senha1234"})
    assert r.status_code == 409


# ---------------------------------------------------------------- upload (INT02, INT03, RF05)

def test_int02_upload_pdf(material):
    assert material["status"] == "pronto" and material["n_chunks"] >= 1


def test_upload_docx_pptx_txt(client, auth):
    for name, data in [("a.docx", make_docx(TEXT)), ("b.pptx", make_pptx(TEXT)), ("c.txt", TEXT.encode())]:
        r = client.post("/api/materials", headers=auth, files={"file": (name, data)})
        assert r.status_code == 201, (name, r.text)
        assert r.json()["status"] == "pronto"


def test_int03_unsupported_file(client, auth):
    r = client.post("/api/materials", headers=auth, files={"file": ("virus.exe", b"MZ...")})
    assert r.status_code == 422
    assert "Formato de arquivo não suportado" in r.json()["detail"]


def test_fake_pdf_rejected(client, auth):
    r = client.post("/api/materials", headers=auth, files={"file": ("x.pdf", b"nao sou um pdf")})
    assert r.status_code == 422 and "não corresponde" in r.json()["detail"]


def test_txt_size_limit(client, auth):
    r = client.post("/api/materials", headers=auth, files={"file": ("grande.txt", b"a" * (5 * 1024 * 1024 + 1))})
    assert r.status_code == 422 and "5 MB" in r.json()["detail"]


def test_empty_file(client, auth):
    r = client.post("/api/materials", headers=auth, files={"file": ("vazio.txt", b"")})
    assert r.status_code == 422


# ---------------------------------------------------------------- perguntas (INT01, RF12)

def test_int01_ask(client, auth, material):
    r = client.post("/api/ask", headers=auth, json={"question": "O que é fotossíntese?"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["answer"] and not body["insufficient"]
    assert body["citations"][0]["material_name"] == "aula.pdf"


def test_ask_without_materials(client, auth):
    body = client.post("/api/ask", headers=auth, json={"question": "O que é fotossíntese?"}).json()
    assert body["insufficient"] is True


# ---------------------------------------------------------------- resumo e questões (INT04, INT05)

def test_int04_summary(client, auth, material):
    r = client.post("/api/summaries", headers=auth, json={"material_id": material["id"]})
    assert r.status_code == 200, r.text
    assert r.json()["summary"]


def test_int05_questions(client, auth, material):
    r = client.post("/api/questions", headers=auth, json={"material_ids": [material["id"]], "quantity": 3})
    assert r.status_code == 200, r.text
    qs = r.json()["questions"]
    assert len(qs) == 3 and all(q["statement"] and q["answer"] for q in qs)


def test_questions_validation(client, auth):
    r = client.post("/api/questions", headers=auth, json={"material_ids": [], "quantity": 3})
    assert r.status_code == 422


# ---------------------------------------------------------------- falha da IA (INT06, RF13, RNF05)

def test_int06_ai_failure(client, auth, material):
    llm = get_llm()
    llm.fail = True
    try:
        r = client.post("/api/ask", headers=auth, json={"question": "O que é fotossíntese?"})
        assert r.status_code == 503
        assert "indisponível" in r.json()["detail"]
    finally:
        llm.fail = False
    # a aplicação continua funcionando depois da falha
    assert client.post("/api/ask", headers=auth, json={"question": "O que é fotossíntese?"}).status_code == 200


# ---------------------------------------------------------------- isolamento entre usuários (RNF03/RNF04)

def test_user_isolation(client, auth, material):
    r = client.post("/api/auth/register", json={"name": "Intruso", "email": "intruso@pucminas.br", "password": "senha1234"})
    other = {"Authorization": f"Bearer {r.json()['access_token']}"}
    assert client.get("/api/materials", headers=other).json() == []
    assert client.post("/api/summaries", headers=other, json={"material_id": material["id"]}).status_code == 404
    assert client.delete(f"/api/materials/{material['id']}", headers=other).status_code == 404
    body = client.post("/api/ask", headers=other, json={"question": "O que é fotossíntese?"}).json()
    assert body["insufficient"] and not body["citations"]


def test_delete_material(client, auth, material):
    assert client.delete(f"/api/materials/{material['id']}", headers=auth).status_code == 204
    assert client.get("/api/materials", headers=auth).json() == []
