"""PUCIA — Assistente Acadêmico Inteligente (API FastAPI)."""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from .config import get_settings
from .db import init_db
from .errors import PuciaError
from .routers import ai, auth, materials
from .services.llm import get_llm

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("pucia")

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    log.info("PUCIA iniciado — modelo de IA: %s", get_llm().name)
    yield


app = FastAPI(title="PUCIA — Assistente Acadêmico Inteligente", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware, allow_origins=settings.cors_list, allow_methods=["*"], allow_headers=["*"],
)


# ---- Tratamento de erros: mensagens claras e sem detalhes internos (RF13, RNF05, RNF11)

@app.exception_handler(PuciaError)
async def _pucia_error(_: Request, exc: PuciaError):
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})


@app.exception_handler(StarletteHTTPException)
async def _http_error(_: Request, exc: StarletteHTTPException):
    detail = exc.detail if isinstance(exc.detail, str) else "Requisição inválida."
    if exc.status_code == 404 and detail == "Not Found":
        detail = "Recurso não encontrado."
    return JSONResponse(status_code=exc.status_code, content={"detail": detail})


_FIELD = {"email": "e-mail", "password": "senha", "name": "nome", "question": "pergunta", "quantity": "quantidade",
          "material_ids": "materiais", "file": "arquivo"}


@app.exception_handler(RequestValidationError)
async def _validation_error(_: Request, exc: RequestValidationError):
    err = exc.errors()[0] if exc.errors() else {}
    field = _FIELD.get(str(err.get("loc", ["", ""])[-1]), str(err.get("loc", ["", "campo"])[-1]))
    t = err.get("type", "")
    if t == "missing":
        msg = f"O campo {field} é obrigatório."
    elif "email" in str(err.get("msg", "")).lower() or field == "e-mail":
        msg = "Informe um e-mail válido."
    elif t == "string_too_short":
        msg = f"O campo {field} deve ter pelo menos {err.get('ctx', {}).get('min_length')} caracteres."
    elif t == "too_short":
        msg = f"Selecione pelo menos um item em {field}."
    elif t in ("less_than_equal", "greater_than_equal"):
        msg = f"Valor fora do intervalo permitido para {field}."
    else:
        msg = f"Dados inválidos no campo {field}."
    return JSONResponse(status_code=422, content={"detail": msg})


@app.exception_handler(Exception)
async def _unexpected(_: Request, exc: Exception):
    log.exception("Erro inesperado", exc_info=exc)
    return JSONResponse(status_code=500, content={"detail": "Ocorreu um erro inesperado. Tente novamente."})


app.include_router(auth.router)
app.include_router(materials.router)
app.include_router(ai.router)


@app.get("/api/health")
def health():
    return {"status": "ok", "model": get_llm().name}
