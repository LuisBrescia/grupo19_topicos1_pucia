"""Modelos de entrada/saída da API."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field


class RegisterIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    id: int
    name: str
    email: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class MaterialOut(BaseModel):
    id: str
    original_name: str
    extension: str
    size_bytes: int
    status: str
    error: str | None
    n_chunks: int
    created_at: datetime


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=20_000)


class AskIn(BaseModel):
    question: str = Field(min_length=2, max_length=4000)
    material_ids: list[str] = Field(default_factory=list, description="Vazio => todos os materiais do estudante")
    history: list[ChatTurn] = Field(default_factory=list, max_length=20)


class Citation(BaseModel):
    ref: int
    material_id: str
    material_name: str
    location: str | None = None
    excerpt: str


class AskOut(BaseModel):
    answer: str
    insufficient: bool
    citations: list[Citation]


class SummaryIn(BaseModel):
    material_id: str
    detail: Literal["curto", "medio", "detalhado"] = "medio"


class SummaryOut(BaseModel):
    material_id: str
    material_name: str
    summary: str
    insufficient: bool


class QuestionsIn(BaseModel):
    material_ids: list[str] = Field(min_length=1)
    quantity: int = Field(default=5, ge=1, le=15)
    kind: Literal["multipla_escolha", "discursiva", "mista"] = "multipla_escolha"
    difficulty: Literal["facil", "media", "dificil"] = "media"
    topic: str | None = Field(default=None, max_length=300)


class Question(BaseModel):
    kind: Literal["multipla_escolha", "discursiva"]
    statement: str
    options: list[str] = Field(default_factory=list)
    answer: str
    explanation: str
    source_excerpt: str = ""


class QuestionsOut(BaseModel):
    questions: list[Question]
    insufficient: bool
    message: str | None = None
    discarded: int = 0
