"""Erros de domínio com mensagens claras ao estudante (RF13 / RNF11)."""


class PuciaError(Exception):
    """Erro com mensagem segura para exibição ao usuário (sem detalhes internos)."""

    status_code = 400

    def __init__(self, message: str, status_code: int | None = None):
        super().__init__(message)
        self.message = message
        if status_code is not None:
            self.status_code = status_code


class InvalidFileError(PuciaError):
    status_code = 422


class ExtractionError(PuciaError):
    status_code = 422


class AIUnavailableError(PuciaError):
    status_code = 503

    def __init__(self, message: str = "O serviço de IA está indisponível no momento. Tente novamente em instantes."):
        super().__init__(message)
