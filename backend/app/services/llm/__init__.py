"""Módulo de IA desacoplado do restante da aplicação (RNF08 / RNF09).

Toda geração de texto passa por `get_llm()`, que devolve um provedor com a interface `LLMProvider`.
Trocar o modelo exige apenas alterar variáveis de ambiente (LLM_PROVIDER, ANTHROPIC_MODEL, OLLAMA_MODEL...).
"""
from functools import lru_cache

from ...config import get_settings
from .base import LLMProvider, Message


@lru_cache
def get_llm() -> LLMProvider:
    s = get_settings()
    if s.llm_provider == "ollama":
        from .ollama_provider import OllamaProvider

        return OllamaProvider(s)
    if s.llm_provider == "fake":
        from .fake_provider import FakeProvider

        return FakeProvider()
    from .anthropic_provider import AnthropicProvider

    return AnthropicProvider(s)


__all__ = ["LLMProvider", "Message", "get_llm"]
