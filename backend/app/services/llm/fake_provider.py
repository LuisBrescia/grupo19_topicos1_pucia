"""Provedor determinístico para testes automatizados (não chama nenhum modelo real)."""
import json
import re

from ...errors import AIUnavailableError
from ..prompts import INSUFFICIENT_TAG, NO_CONTEXT_MARK


class FakeProvider:
    name = "fake"
    context_chars = 20_000
    fail = False  # usado no teste INT06 (simular falha da IA)

    def generate(self, system, messages, json_schema=None, max_tokens=8000):
        if self.fail:
            raise AIUnavailableError()
        prompt = messages[-1]["content"]
        no_context = NO_CONTEXT_MARK in prompt
        if json_schema is not None:
            props = json_schema.get("properties", {})
            if "avaliacoes" in props:
                n = len(re.findall(r'"enunciado"', prompt))
                return json.dumps({"avaliacoes": [{"indice": i, "aprovada": True, "motivo": "ok"} for i in range(n)]})
            if no_context:
                return json.dumps({"insuficiente": True, "questoes": []})
            qty = int(m.group(1)) if (m := re.search(r"Gere exatamente (\d+)", prompt)) else 3
            excerpt = _first_excerpt(prompt)
            qs = [
                {
                    "tipo": "multipla_escolha",
                    "enunciado": f"Questão {i + 1} sobre o material: {excerpt[:80]}",
                    "alternativas": ["A) opção 1", "B) opção 2", "C) opção 3", "D) opção 4"],
                    "resposta": "A",
                    "explicacao": "Conforme o material.",
                    "trecho_base": excerpt[:120],
                }
                for i in range(qty)
            ]
            return json.dumps({"insuficiente": False, "questoes": qs})
        if no_context:
            return f"{INSUFFICIENT_TAG} Os materiais não trazem informações sobre isso."
        if "Resuma" in prompt or "resumo" in prompt.lower():
            return "## Resumo\n\n- " + _first_excerpt(prompt)[:200]
        return f"Segundo o material [1]: {_first_excerpt(prompt)[:200]}"


def _first_excerpt(prompt: str) -> str:
    m = re.search(r"<trecho[^>]*>\s*(.*?)\s*</trecho>", prompt, re.S)
    if m:
        return m.group(1)
    m = re.search(r"<material[^>]*>\s*(.*?)\s*</material>", prompt, re.S)
    return m.group(1) if m else ""
