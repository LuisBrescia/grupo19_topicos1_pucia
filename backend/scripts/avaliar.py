"""Executa casos de teste de qualidade da IA (TIA01, TIA04, TIA05, TIA06, TIA07) e gera uma planilha para revisão humana.

Uso (a partir de backend/, com o .env configurado):

    python -m scripts.avaliar casos.json --repeticoes 1 --saida resultados.csv

Formato de casos.json:
{
  "materiais": ["materiais/aula1.pdf", "materiais/slides2.pptx"],
  "perguntas": [
    {"id": "P01", "pergunta": "O que é ...?", "gabarito": "resposta esperada", "tipo": "TIA01"},
    {"id": "P02", "pergunta": "Pergunta sem resposta no material", "gabarito": "INSUFICIENTE", "tipo": "TIA04"}
  ]
}

Os materiais são carregados em um usuário de avaliação isolado. A coluna `aprovado` deve ser preenchida pelos avaliadores
(comparando resposta e gabarito); para os casos TIA04 o script já indica se a IA reconheceu a falta de informação.
Para TIA07 (regressão), rode o mesmo arquivo antes e depois da mudança de prompt/modelo e compare os CSVs.
"""
import argparse
import csv
import json
import time
from pathlib import Path

from app.db import SessionLocal, User, init_db
from app.schemas import AskIn
from app.security import hash_password
from app.services import assistant, materials
from app.services.llm import get_llm


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("casos")
    ap.add_argument("--repeticoes", type=int, default=1, help="TIA06: repete cada pergunta N vezes")
    ap.add_argument("--saida", default="resultados.csv")
    args = ap.parse_args()

    casos = json.loads(Path(args.casos).read_text(encoding="utf-8"))
    base = Path(args.casos).parent
    init_db()
    db = SessionLocal()
    email = f"avaliacao-{int(time.time())}@pucia.local"
    user = User(name="Avaliação", email=email, password_hash=hash_password(email))
    db.add(user)
    db.commit()
    for f in casos["materiais"]:
        p = base / f
        materials.ingest(db, user, p.name, p.read_bytes())
        print(f"Material carregado: {p.name}")

    rows = []
    for c in casos["perguntas"]:
        for rep in range(1, args.repeticoes + 1):
            t0 = time.time()
            try:
                out = assistant.ask(db, user, AskIn(question=c["pergunta"]))
                resposta, insuf, erro = out.answer, out.insufficient, ""
            except Exception as exc:  # registra e segue
                resposta, insuf, erro = "", False, getattr(exc, "message", str(exc))
            esperado_insuf = c.get("gabarito", "").strip().upper() == "INSUFICIENTE"
            rows.append({
                "id": c["id"], "tipo": c.get("tipo", "TIA01"), "repeticao": rep, "modelo": get_llm().name,
                "pergunta": c["pergunta"], "gabarito": c.get("gabarito", ""), "resposta": resposta,
                "insuficiente": insuf, "segundos": round(time.time() - t0, 1), "erro": erro,
                "aprovado": ("sim" if insuf else "não") if esperado_insuf else "",
            })
            print(f"{c['id']} #{rep}: {'INSUFICIENTE' if insuf else 'ok'} ({rows[-1]['segundos']}s)")

    with open(args.saida, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), delimiter=";")
        w.writeheader()
        w.writerows(rows)
    print(f"Resultados salvos em {args.saida}")


if __name__ == "__main__":
    main()
