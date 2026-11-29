"""
Excepciones personalizadas de la aplicación.

Estas excepciones permiten diferenciar errores de configuración,
comunicación con la API, transformación y carga de datos.
"""


class ETLException(Exception):
    """
    Excepción base del proceso ETL.
    """


class ConfigurationError(ETLException):
    """
    Error relacionado con configuraciones inválidas o incompletas.
    """


class MercadoLibreAPIError(ETLException):
    """
    Error general durante la comunicación con la API de Mercado Libre.
    """

    def __init__(
        self,
        message: str,
        status_code: int | None = None,
        endpoint_name: str | None = None
    ):
        self.status_code = status_code
        self.endpoint_name = endpoint_name

        error_details = []

        if status_code is not None:
            error_details.append(
                f"status_code={status_code}"
            )

        if endpoint_name:
            error_details.append(
                f"endpoint={endpoint_name}"
            )

        if error_details:
            formatted_message = (
                f"{message} "
                f"({', '.join(error_details)})"
            )
        else:
            formatted_message = message

        super().__init__(
            formatted_message
        )


class MercadoLibreAuthenticationError(
    MercadoLibreAPIError
):
    """
    Error de autenticación o autorización en Mercado Libre.
    """


class MercadoLibreRateLimitError(
    MercadoLibreAPIError
):
    """
    Error producido por exceso de solicitudes a la API.
    """


class MercadoLibreResourceNotFoundError(
    MercadoLibreAPIError
):
    """
    Error producido cuando un recurso no fue encontrado.
    """


class DataExtractionError(ETLException):
    """
    Error producido durante la etapa de extracción.
    """


class DataTransformationError(ETLException):
    """
    Error producido durante la etapa de transformación.
    """


class DataLoadError(ETLException):
    """
    Error producido durante la carga de datos.
    """

class TokenStoreError(ETLException):
    """
    Error relacionado con la lectura o escritura
    de credenciales OAuth.
    """


class MercadoLibreOAuthError(ETLException):
    """
    Error producido durante el proceso OAuth
    de Mercado Libre.
    """


class MercadoLibreAuthorizationRequiredError(
    MercadoLibreOAuthError
):
    """
    Indica que todavía es necesaria la autorización
    inicial del usuario.
    """