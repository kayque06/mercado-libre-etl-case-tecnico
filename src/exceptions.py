"""
Exceções controladas do processo ETL.
"""


class ETLException(Exception):
    """Exceção base do processo ETL."""


class ConfigurationError(ETLException):
    """Erro de configuração."""


class MercadoLibreAPIError(ETLException):
    """Erro geral da API do Mercado Livre."""

    def __init__(
        self,
        message: str,
        status_code: int | None = None,
        endpoint_name: str | None = None,
    ) -> None:
        self.status_code = status_code
        self.endpoint_name = endpoint_name

        details = []

        if status_code is not None:
            details.append(
                f"status_code={status_code}"
            )

        if endpoint_name:
            details.append(
                f"endpoint={endpoint_name}"
            )

        suffix = (
            f" ({', '.join(details)})"
            if details
            else ""
        )

        super().__init__(
            f"{message}{suffix}"
        )


class MercadoLibreAuthenticationError(
    MercadoLibreAPIError
):
    """Erro HTTP 401 ou 403."""


class MercadoLibreRateLimitError(
    MercadoLibreAPIError
):
    """Erro HTTP 429."""


class MercadoLibreResourceNotFoundError(
    MercadoLibreAPIError
):
    """Erro HTTP 404."""


class DataExtractionError(ETLException):
    """Erro na etapa de extração."""


class DataTransformationError(ETLException):
    """Erro na etapa de transformação."""


class DataLoadError(ETLException):
    """Erro na etapa de carga."""