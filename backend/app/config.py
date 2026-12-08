"""Configuração central do PUCIA (lida de variáveis de ambiente / arquivo .env)."""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BASE_DIR / ".env", env_file_encoding="utf-8", extra="ignore")

    # Segurança / autenticação
    secret_key: str = ""  # vazio => chave aleatória a cada execução (logins expiram ao reiniciar)
    access_token_minutes: int = 60 * 8
    cors_origins: str = "http://localhost:5173"

    # Armazenamento
    data_dir: Path = BASE_DIR / "data"
    database_url: str = ""  # vazio => sqlite em data_dir/pucia.db

    # Limites de upload (RF05 / RNF06)
    max_upload_mb: int = 20
    max_txt_mb: int = 5

    # Modelo de IA (RNF09: troca do modelo apenas por configuração)
    llm_provider: str = "anthropic"  # anthropic | ollama | fake
    anthropic_model: str = "claude-opus-5-5"
    anthropic_effort: str = "medium"
    anthropic_fallbacks: bool = True
    ollama_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:7b"
    llm_timeout_s: float = 300.0

    # Embeddings / RAG
    embedding_provider: str = "default"  # default (ONNX local do Chroma) | ollama | hash
    ollama_embedding_model: str = "nomic-embed-text"
    chunk_size: int = 1200
    chunk_overlap: int = 200
    rag_top_k: int = 6
    rag_max_distance: float | None = None  # se definido, trechos mais distantes são descartados
    max_context_chars: int = 120_000  # acima disso, resumo usa map-reduce

    @property
    def cors_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def db_url(self) -> str:
        return self.database_url or f"sqlite:///{self.data_dir / 'pucia.db'}"

    @property
    def uploads_dir(self) -> Path:
        return self.data_dir / "uploads"

    @property
    def chroma_dir(self) -> Path:
        return self.data_dir / "chroma"


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    if not s.secret_key:
        import logging
        import secrets

        s.secret_key = secrets.token_urlsafe(48)
        logging.getLogger("pucia").warning("SECRET_KEY não definida: usando chave temporária. Defina-a no .env.")
    s.uploads_dir.mkdir(parents=True, exist_ok=True)
    s.chroma_dir.mkdir(parents=True, exist_ok=True)
    return s
