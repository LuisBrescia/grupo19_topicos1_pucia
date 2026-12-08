from typing import Any, Protocol, TypedDict


class Message(TypedDict):
    role: str  # "user" | "assistant"
    content: str


class LLMProvider(Protocol):
    name: str
    context_chars: int  # quantidade aproximada de texto de material que cabe com folga em uma chamada

    def generate(
        self, system: str, messages: list[Message], json_schema: dict[str, Any] | None = None, max_tokens: int = 8000
    ) -> str:
        """Gera uma resposta. Com `json_schema`, devolve um JSON (string) que respeita o esquema.

        Deve lançar `AIUnavailableError` (ou `PuciaError`) em caso de falha, nunca exceções do SDK.
        """
        ...
