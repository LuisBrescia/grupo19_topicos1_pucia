"""Provedor local via Ollama (ex.: qwen2.5:7b), conforme a arquitetura original do projeto."""
import logging

import httpx

from ...config import Settings
from ...errors import AIUnavailableError

log = logging.getLogger("pucia.llm")


class OllamaProvider:
    def __init__(self, s: Settings):
        self.url = s.ollama_url.rstrip("/")
        self.model = s.ollama_model
        self.timeout = s.llm_timeout_s
        self.num_ctx = 16384
        self.name = f"ollama:{self.model}"
        # ~3,5 caracteres por token em português; deixa espaço para prompt e resposta
        self.context_chars = min(s.max_context_chars, 28_000)

    def generate(self, system, messages, json_schema=None, max_tokens=8000):
        body = {
            "model": self.model,
            "stream": False,
            "messages": [{"role": "system", "content": system}, *messages],
            "options": {"temperature": 0.2, "num_ctx": self.num_ctx, "num_predict": max_tokens},
        }
        if json_schema is not None:
            body["format"] = json_schema
        try:
            r = httpx.post(f"{self.url}/api/chat", json=body, timeout=self.timeout)
            r.raise_for_status()
            text = r.json()["message"]["content"].strip()
        except (httpx.HTTPError, KeyError, ValueError) as exc:
            log.error("Falha ao chamar o Ollama: %s", exc)
            raise AIUnavailableError() from exc
        if not text:
            raise AIUnavailableError("A IA retornou uma resposta vazia. Tente novamente.")
        return text
