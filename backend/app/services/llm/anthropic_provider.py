"""Provedor Claude (Anthropic API). Padrão: Claude Opus 5.5 com esforço `medium`."""
import logging

import anthropic

from ...config import Settings
from ...errors import AIUnavailableError, PuciaError

log = logging.getLogger("pucia.llm")

FALLBACK_BETA = "server-side-fallback-2026-07-01"


class AnthropicProvider:
    def __init__(self, s: Settings):
        # Credenciais: ANTHROPIC_API_KEY ou perfil do `ant auth login` (resolvidos pelo próprio SDK).
        self.client = anthropic.Anthropic(timeout=s.llm_timeout_s, max_retries=2)
        self.model = s.anthropic_model
        self.effort = s.anthropic_effort
        self.fallbacks = s.anthropic_fallbacks
        self.name = f"anthropic:{self.model}:{self.effort}"
        self.context_chars = s.max_context_chars

    def generate(self, system, messages, json_schema=None, max_tokens=8000):
        output_config: dict = {"effort": self.effort}
        if json_schema is not None:
            output_config["format"] = {"type": "json_schema", "schema": json_schema}
        kwargs: dict = dict(
            model=self.model,
            max_tokens=max(max_tokens, 16000),  # margem para o raciocínio adaptativo
            system=system,
            messages=list(messages),
            output_config=output_config,
        )
        if self.fallbacks:
            # Se o modelo recusar por política, a própria API refaz a chamada em um modelo alternativo.
            kwargs.update(betas=[FALLBACK_BETA], fallbacks="default")
        try:
            resp = self.client.beta.messages.create(**kwargs)
        except anthropic.AuthenticationError as exc:
            log.error("Falha de autenticação na API da Anthropic: %s", exc)
            raise AIUnavailableError("O serviço de IA não está configurado corretamente (credenciais).") from exc
        except anthropic.RateLimitError as exc:
            log.warning("Limite de requisições atingido: %s", exc)
            raise AIUnavailableError("O serviço de IA está sobrecarregado. Aguarde alguns segundos e tente novamente.") from exc
        except anthropic.APIStatusError as exc:
            log.error("Erro da API da Anthropic (%s): %s", exc.status_code, exc)
            raise AIUnavailableError() from exc
        except anthropic.APIConnectionError as exc:
            log.error("Sem conexão com a API da Anthropic: %s", exc)
            raise AIUnavailableError() from exc

        if resp.stop_reason == "refusal":
            raise PuciaError("A IA não pôde atender a esta solicitação. Reformule o pedido com foco no conteúdo acadêmico.")
        text = "".join(b.text for b in resp.content if b.type == "text").strip()
        if resp.stop_reason == "max_tokens" and json_schema is not None:
            raise PuciaError("A resposta da IA ficou longa demais. Tente pedir menos questões.")
        if not text:
            raise AIUnavailableError("A IA retornou uma resposta vazia. Tente novamente.")
        return text
