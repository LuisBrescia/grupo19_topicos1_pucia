"""As três funcionalidades de IA do PUCIA.

- Perguntas com RAG (RF01–RF03, RF12) — Felipe
- Resumos (RF07, RF08) — André Hyodo
- Questões de estudo (RF09–RF11) — Juliana Parreiras
"""
import json
import logging
import re
from html import escape

from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import Material, User
from ..errors import PuciaError
from ..schemas import AskIn, AskOut, Citation, Question, QuestionsIn, QuestionsOut, SummaryIn, SummaryOut
from . import materials as mat
from . import prompts as P
from . import vectorstore
from .llm import get_llm

log = logging.getLogger("pucia.assistant")


def _strip_insufficient(text: str) -> tuple[str, bool]:
    t = text.strip()
    if t.startswith(P.INSUFFICIENT_TAG):
        return t[len(P.INSUFFICIENT_TAG):].strip() or "Os materiais não têm informações suficientes para atender a esta solicitação.", True
    return t, False


# --------------------------------------------------------------------------- perguntas (RAG)

def ask(db: Session, user: User, body: AskIn) -> AskOut:
    s = get_settings()
    owned = {m.id: m for m in mat.list_for(db, user) if m.status == "pronto"}
    if not owned:
        return AskOut(
            answer="Você ainda não enviou nenhum material processado. Envie um PDF, slide, DOCX ou TXT para que eu possa responder com base nele.",
            insufficient=True, citations=[],
        )
    ids = body.material_ids or list(owned)
    for mid in ids:
        if mid not in owned:
            raise PuciaError("Um dos materiais selecionados não foi encontrado ou não está pronto.", 404)

    # a busca combina a pergunta atual com a anterior do estudante, para perguntas de continuação ("e o segundo?")
    prev_user = next((t.content for t in reversed(body.history) if t.role == "user"), "")
    query = f"{prev_user}\n{body.question}" if prev_user and len(body.question) < 80 else body.question
    hits = vectorstore.search(vectorstore.MATERIALS, query, s.rag_top_k, owner=str(user.id), material_ids=ids)

    citations = [
        Citation(ref=i, material_id=h.material_id, material_name=owned[h.material_id].original_name,
                 location=h.location, excerpt=h.text)
        for i, h in enumerate(hits, 1)
    ]
    if citations:
        context = "\n\n".join(
            f'<trecho n="{c.ref}" material="{escape(c.material_name)}" local="{c.location}">\n{c.excerpt}\n</trecho>'
            for c in citations
        )
    else:
        context = P.NO_CONTEXT_MARK

    history = [{"role": t.role, "content": t.content} for t in body.history[-10:]]
    while history and history[0]["role"] != "user":  # a API exige começar pelo usuário
        history.pop(0)
    prompt = f"Trechos recuperados dos materiais do estudante:\n\n{context}\n\nPergunta do estudante: {body.question}"
    answer = get_llm().generate(P.ASK_SYSTEM, [*history, {"role": "user", "content": prompt}], max_tokens=4000)
    answer, insufficient = _strip_insufficient(answer)
    if insufficient:
        return AskOut(answer=answer, insufficient=True, citations=[])
    used = {int(n) for n in re.findall(r"\[(\d+)\]", answer)}
    return AskOut(answer=answer, insufficient=False, citations=[c for c in citations if c.ref in used] or citations)


# --------------------------------------------------------------------------- resumos

def summarize(db: Session, user: User, body: SummaryIn) -> SummaryOut:
    m = mat.get_owned(db, user, body.material_id)
    llm = get_llm()
    text = _full_text(m)
    detail = P.SUMMARY_DETAIL[body.detail]
    budget = llm.context_chars

    if len(text) > budget:
        # map-reduce: resume blocos e depois consolida os resumos parciais
        blocks = _blocks(text, budget)
        partials = []
        for i, b in enumerate(blocks, 1):
            out = llm.generate(
                P.SUMMARY_SYSTEM,
                [{"role": "user", "content": f'Resuma a parte {i} de {len(blocks)} do material "{escape(m.original_name)}", '
                  f'preservando todos os conceitos importantes.\n\n<material>\n{b}\n</material>'}],
                max_tokens=3000,
            )
            out, insuf = _strip_insufficient(out)
            if not insuf:
                partials.append(out)
        if not partials:
            return SummaryOut(material_id=m.id, material_name=m.original_name, insufficient=True,
                              summary="O material não tem conteúdo acadêmico suficiente para gerar um resumo.")
        text = "\n\n".join(f"Parte {i}:\n{p}" for i, p in enumerate(partials, 1))
        source = "os resumos parciais abaixo, que juntos cobrem todo o material"
    else:
        source = "o material abaixo"

    prompt = (f'Resuma {source} ("{escape(m.original_name)}"). Produza {detail}. Comece com uma frase que diga '
              f"do que trata o material e termine com uma lista de 'Conceitos-chave'.\n\n<material>\n{text}\n</material>")
    out = llm.generate(P.SUMMARY_SYSTEM, [{"role": "user", "content": prompt}], max_tokens=6000)
    summary, insufficient = _strip_insufficient(out)
    return SummaryOut(material_id=m.id, material_name=m.original_name, summary=summary, insufficient=insufficient)


def _full_text(m: Material) -> str:
    return "\n\n".join(f"[{s.location}]\n{s.text}" for s in mat.load_sections(m))


def _blocks(text: str, size: int) -> list[str]:
    out, cur = [], ""
    for para in text.split("\n\n"):
        if cur and len(cur) + len(para) > size:
            out.append(cur)
            cur = ""
        cur += para[:size] + "\n\n"
    if cur.strip():
        out.append(cur)
    return out


# --------------------------------------------------------------------------- questões

def generate_questions(db: Session, user: User, body: QuestionsIn) -> QuestionsOut:
    llm = get_llm()
    ms = [mat.get_owned(db, user, mid) for mid in dict.fromkeys(body.material_ids)]
    budget = llm.context_chars

    full = "\n\n".join(f'<material nome="{escape(m.original_name)}">\n{_full_text(m)}\n</material>' for m in ms)
    if len(full) <= budget and not body.topic:
        context = full
    else:
        # material grande ou tema específico: usa os trechos mais relevantes
        query = body.topic or " ".join(m.original_name for m in ms)
        k = max(8, budget // max(get_settings().chunk_size, 1))
        hits = vectorstore.search(vectorstore.MATERIALS, query, k, owner=str(user.id), material_ids=[m.id for m in ms])
        names = {m.id: m.original_name for m in ms}
        context = "\n\n".join(
            f'<trecho material="{escape(names[h.material_id])}" local="{h.location}">\n{h.text}\n</trecho>' for h in hits
        )[:budget] or P.NO_CONTEXT_MARK

    style = _enem_examples(body.topic or context[:500])
    kind_txt = {
        "multipla_escolha": "todas de múltipla escolha",
        "discursiva": "todas discursivas",
        "mista": "misturando múltipla escolha e discursivas",
    }[body.kind]
    prompt = (
        f"Gere exatamente {body.quantity} questões de estudo, {kind_txt}, de dificuldade {P.DIFFICULTY[body.difficulty]}"
        + (f", com foco no tema: {body.topic}" if body.topic else "")
        + ".\n\n"
        + (f"Exemplos do ENEM (apenas referência de estilo e dificuldade, não de conteúdo):\n{style}\n\n" if style else "")
        + f"Conteúdo do estudante:\n{context}"
    )
    raw = llm.generate(P.QUESTIONS_SYSTEM, [{"role": "user", "content": prompt}], json_schema=P.QUESTIONS_SCHEMA, max_tokens=12000)
    data = _parse_json(raw)
    questions = [_to_question(q) for q in data.get("questoes", [])]
    questions = [q for q in questions if q is not None]
    if data.get("insuficiente") or not questions:
        return QuestionsOut(questions=[], insufficient=True,
                            message="O conteúdo fornecido não é suficiente para gerar questões. Envie um material com mais conteúdo ou mude o tema.")

    approved, discarded = _review(questions, context)
    if not approved:
        return QuestionsOut(questions=[], insufficient=True, discarded=discarded,
                            message="As questões geradas não passaram na verificação de qualidade. Tente novamente.")
    return QuestionsOut(questions=approved, insufficient=False, discarded=discarded)


def _enem_examples(query: str) -> str:
    try:
        if vectorstore.count(vectorstore.ENEM) == 0:
            return ""
        hits = vectorstore.search(vectorstore.ENEM, query, 2)
    except Exception:
        log.exception("Falha ao consultar a base do ENEM")
        return ""
    return "\n\n".join(f"<exemplo_enem>\n{h.text[:1500]}\n</exemplo_enem>" for h in hits)


def _parse_json(raw: str) -> dict:
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", raw, re.S)
        if m:
            try:
                return json.loads(m.group(0))
            except json.JSONDecodeError:
                pass
    log.error("Resposta da IA não é JSON válido: %s", raw[:500])
    raise PuciaError("A IA retornou as questões em um formato inválido. Tente novamente.", 502)


def _to_question(q: dict) -> Question | None:
    try:
        kind = q.get("tipo", "multipla_escolha")
        opts = [str(o) for o in q.get("alternativas") or []]
        if kind == "multipla_escolha" and len(opts) < 2:
            return None
        if kind == "discursiva":
            opts = []
        return Question(kind=kind, statement=str(q["enunciado"]).strip(), options=opts,
                        answer=str(q["resposta"]).strip(), explanation=str(q.get("explicacao", "")).strip(),
                        source_excerpt=str(q.get("trecho_base", "")).strip())
    except (KeyError, ValueError, TypeError):
        return None


def _review(questions: list[Question], context: str) -> tuple[list[Question], int]:
    """Segunda chamada ao modelo para avaliar as questões geradas (gabarito e aderência ao material)."""
    payload = json.dumps(
        [{"indice": i, "enunciado": q.statement, "alternativas": q.options, "resposta": q.answer} for i, q in enumerate(questions)],
        ensure_ascii=False,
    )
    try:
        raw = get_llm().generate(
            P.REVIEW_SYSTEM,
            [{"role": "user", "content": f"Material:\n{context}\n\nQuestões a avaliar (JSON):\n{payload}"}],
            json_schema=P.REVIEW_SCHEMA, max_tokens=4000,
        )
        verdicts = {int(v["indice"]): bool(v["aprovada"]) for v in _parse_json(raw).get("avaliacoes", [])}
    except PuciaError:
        log.warning("Revisão das questões indisponível; retornando questões sem revisão")
        return questions, 0
    approved = [q for i, q in enumerate(questions) if verdicts.get(i, True)]
    return approved, len(questions) - len(approved)
