"""
Ejecuta la autorización inicial de Mercado Libre.

Este script abre la página de autorización, recibe la URL
de redirección informada por el usuario, valida el parámetro
state y cambia el authorization code por tokens OAuth.

El authorization code no es almacenado.
"""

import os
import sys
import webbrowser
from pathlib import Path
from urllib.parse import (
    parse_qs,
    urlparse,
)

from dotenv import load_dotenv


PROJECT_ROOT = (
    Path(__file__)
    .resolve()
    .parent
    .parent
)

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(
        0,
        str(PROJECT_ROOT),
    )


from src.exceptions import (  # noqa: E402
    ETLException,
    MercadoLibreOAuthError,
)
from src.mercado_libre_auth import (  # noqa: E402
    MercadoLibreAuth,
)
from src.token_store import TokenStore  # noqa: E402


def get_required_environment_variable(
    variable_name: str,
) -> str:
    """
    Obtiene una variable de entorno obligatoria.
    """

    value = os.getenv(
        variable_name
    )

    if (
        not isinstance(value, str)
        or not value.strip()
    ):
        raise MercadoLibreOAuthError(
            f"La variable {variable_name} "
            "no está configurada."
        )

    return value.strip()


def extract_callback_parameters(
    callback_value: str,
) -> tuple[str, str]:
    """
    Extrae code y state desde una URL de callback.

    También acepta solamente el authorization code,
    pero en ese caso el state deberá ser informado
    por separado en el flujo interactivo.
    """

    normalized_value = (
        callback_value.strip()
    )

    if not normalized_value:
        raise MercadoLibreOAuthError(
            "No se recibió la URL de redirección."
        )

    parsed_url = urlparse(
        normalized_value
    )

    query_parameters = parse_qs(
        parsed_url.query
    )

    authorization_code = (
        query_parameters.get(
            "code",
            [None],
        )[0]
    )

    received_state = (
        query_parameters.get(
            "state",
            [None],
        )[0]
    )

    if not authorization_code:
        raise MercadoLibreOAuthError(
            "La URL informada no contiene "
            "el parámetro code."
        )

    if not received_state:
        raise MercadoLibreOAuthError(
            "La URL informada no contiene "
            "el parámetro state."
        )

    return (
        authorization_code,
        received_state,
    )


def main() -> int:
    """
    Ejecuta la autorización inicial.
    """

    load_dotenv(
        dotenv_path=(
            PROJECT_ROOT / ".env"
        ),
        override=True,
    )

    try:
        client_id = (
            get_required_environment_variable(
                "MERCADO_LIBRE_CLIENT_ID"
            )
        )

        client_secret = (
            get_required_environment_variable(
                "MERCADO_LIBRE_CLIENT_SECRET"
            )
        )

        redirect_uri = (
            get_required_environment_variable(
                "MERCADO_LIBRE_REDIRECT_URI"
            )
        )

        token_store = TokenStore()

        with MercadoLibreAuth(
            client_id=client_id,
            client_secret=client_secret,
            redirect_uri=redirect_uri,
            token_store=token_store,
        ) as auth:
            state = auth.generate_state()

            authorization_url = (
                auth.build_authorization_url(
                    state=state
                )
            )

            print()
            print("=" * 60)
            print("AUTORIZACIÓN DE MERCADO LIBRE")
            print("=" * 60)
            print()
            print(
                "Se abrirá la página de autorización "
                "en el navegador."
            )
            print()
            print(
                "Después de autorizar la aplicación, "
                "copie la URL completa de redirección."
            )
            print()
            print(
                "No comparta el authorization code, "
                "los tokens o el Client Secret."
            )
            print()

            browser_opened = (
                webbrowser.open(
                    authorization_url
                )
            )

            if not browser_opened:
                print(
                    "No fue posible abrir el navegador "
                    "automáticamente."
                )
                print()
                print(
                    "Abra manualmente la siguiente URL:"
                )
                print()
                print(
                    authorization_url
                )

            print()

            callback_url = input(
                "Pegue la URL completa de "
                "redirección: "
            )

            (
                authorization_code,
                received_state,
            ) = extract_callback_parameters(
                callback_url
            )

            auth.validate_state(
                expected_state=state,
                received_state=received_state,
            )

            token_data = (
                auth.exchange_code_for_tokens(
                    authorization_code=(
                        authorization_code
                    )
                )
            )

        print()
        print("=" * 60)
        print("AUTORIZACIÓN FINALIZADA")
        print("=" * 60)
        print()
        print(
            "Los tokens fueron almacenados "
            "localmente con éxito."
        )
        print(
            "El authorization code fue utilizado "
            "y no fue almacenado."
        )
        print(
            "Usuario autorizado:",
            token_data.get(
                "user_id",
                "no informado",
            ),
        )
        print(
            "Expiración registrada:",
            token_data.get(
                "expires_at",
                "no informada",
            ),
        )
        print()
        print(
            "Ahora puede ejecutar:"
        )
        print()
        print(
            "python main.py"
        )

        return 0

    except KeyboardInterrupt:
        print()
        print(
            "Autorización cancelada por el usuario."
        )

        return 1

    except ETLException as error:
        print()
        print(
            f"Error controlado: {error}"
        )

        return 1

    except Exception as error:
        print()
        print(
            "Ocurrió un error inesperado durante "
            "la autorización."
        )
        print(
            f"Tipo: {type(error).__name__}"
        )

        return 1


if __name__ == "__main__":
    sys.exit(
        main()
    )