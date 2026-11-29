"""
Importa tokens OAuth fornecidos externamente.

Este script pode ser utilizado quando o access token
e o refresh token forem entregues já gerados, evitando
a necessidade de executar a autorização inicial.

Os valores secretos não são exibidos no terminal.
"""

import sys
from getpass import getpass
from pathlib import Path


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
    TokenStoreError,
)
from src.token_store import TokenStore  # noqa: E402


def get_required_secret(
    prompt_text: str,
) -> str:
    """
    Solicita um valor secreto sem exibi-lo.
    """

    value = getpass(
        prompt_text
    ).strip()

    if not value:
        raise TokenStoreError(
            "O valor secreto informado "
            "não pode estar vazio."
        )

    return value


def get_positive_integer(
    prompt_text: str,
) -> int:
    """
    Solicita um número inteiro positivo.
    """

    raw_value = input(
        prompt_text
    ).strip()

    try:
        value = int(
            raw_value
        )

    except ValueError as error:
        raise TokenStoreError(
            "A duração do token deve ser "
            "um número inteiro positivo."
        ) from error

    if value <= 0:
        raise TokenStoreError(
            "A duração do token deve ser "
            "um número inteiro positivo."
        )

    return value


def get_optional_value(
    prompt_text: str,
) -> str | None:
    """
    Solicita um valor opcional.
    """

    value = input(
        prompt_text
    ).strip()

    return value or None


def main() -> int:
    """
    Executa a importação interativa dos tokens.
    """

    print()
    print("=" * 60)
    print("IMPORTAÇÃO DE TOKENS DO MERCADO LIVRE")
    print("=" * 60)
    print()
    print(
        "Use este script somente quando os tokens "
        "já tiverem sido fornecidos."
    )
    print()
    print(
        "Os tokens não serão exibidos no terminal "
        "nem enviados ao Git."
    )
    print()

    try:
        access_token = get_required_secret(
            "Access Token: "
        )

        refresh_token = get_required_secret(
            "Refresh Token: "
        )

        expires_in = get_positive_integer(
            "Validade do Access Token em segundos: "
        )

        user_id = get_optional_value(
            "User ID, se fornecido "
            "(Enter para ignorar): "
        )

        scope = get_optional_value(
            "Scope, se fornecido "
            "(Enter para ignorar): "
        )

        confirmation = input(
            "Confirma a importação? [s/N]: "
        ).strip().lower()

        if confirmation not in {
            "s",
            "sim",
            "y",
            "yes",
        }:
            print()
            print(
                "Importação cancelada."
            )

            return 1

        token_store = TokenStore()

        saved_data = (
            token_store.import_tokens(
                access_token=access_token,
                refresh_token=refresh_token,
                expires_in=expires_in,
                user_id=user_id,
                scope=scope,
            )
        )

        print()
        print("=" * 60)
        print("IMPORTAÇÃO FINALIZADA")
        print("=" * 60)
        print()
        print(
            "Os tokens foram armazenados "
            "localmente com sucesso."
        )
        print(
            "Expiração registrada:",
            saved_data["expires_at"],
        )
        print()
        print(
            "Os valores secretos não foram "
            "exibidos."
        )
        print()
        print(
            "Próximo comando:"
        )
        print()
        print(
            "python main.py"
        )

        return 0

    except KeyboardInterrupt:
        print()
        print(
            "Importação cancelada pelo usuário."
        )

        return 1

    except ETLException as error:
        print()
        print(
            f"Erro controlado: {error}"
        )

        return 1

    except Exception as error:
        print()
        print(
            "Ocorreu um erro inesperado durante "
            "a importação."
        )
        print(
            f"Tipo: {type(error).__name__}"
        )

        return 1


if __name__ == "__main__":
    sys.exit(
        main()
    )