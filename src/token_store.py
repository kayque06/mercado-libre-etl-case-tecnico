"""
Almacenamiento local de tokens OAuth de Mercado Libre.

El archivo de tokens se utiliza solamente durante el
desarrollo local y nunca debe ser enviado al repositorio.
"""

import json
import os
from datetime import (
    datetime,
    timedelta,
    timezone,
)
from pathlib import Path
from typing import Any

from src.exceptions import TokenStoreError


class TokenStore:
    """
    Administra la persistencia local de tokens OAuth.

    Los tokens son guardados en un archivo JSON dentro
    del directorio .secrets, ignorado por Git.
    """

    DEFAULT_EXPIRATION_MARGIN_SECONDS = 60

    REQUIRED_TOKEN_FIELDS = {
        "access_token",
        "refresh_token",
        "expires_at",
    }

    def __init__(
        self,
        file_path: str | Path | None = None,
        expiration_margin_seconds: int = (
            DEFAULT_EXPIRATION_MARGIN_SECONDS
        ),
    ) -> None:
        project_root = (
            Path(__file__)
            .resolve()
            .parent
            .parent
        )

        self.file_path = Path(
            file_path
            or (
                project_root
                / ".secrets"
                / "mercado_libre_tokens.json"
            )
        )

        self.expiration_margin_seconds = (
            expiration_margin_seconds
        )

        if (
            not isinstance(
                expiration_margin_seconds,
                int,
            )
            or expiration_margin_seconds < 0
        ):
            raise TokenStoreError(
                "El margen de expiración debe ser "
                "un número entero mayor o igual a cero."
            )

    def exists(self) -> bool:
        """
        Indica si existe un archivo local de tokens.
        """

        return self.file_path.is_file()

    def load(self) -> dict[str, Any]:
        """
        Lee y valida los tokens almacenados.

        Los valores de los tokens nunca son registrados.
        """

        if not self.exists():
            raise TokenStoreError(
                "No existen tokens almacenados. "
                "Es necesario realizar la autorización "
                "inicial o importar credenciales."
            )

        try:
            content = self.file_path.read_text(
                encoding="utf-8"
            )

            token_data = json.loads(
                content
            )

        except json.JSONDecodeError as error:
            raise TokenStoreError(
                "El archivo de tokens no contiene "
                "un JSON válido."
            ) from error

        except OSError as error:
            raise TokenStoreError(
                "No fue posible leer el archivo "
                "local de tokens."
            ) from error

        if not isinstance(
            token_data,
            dict,
        ):
            raise TokenStoreError(
                "El archivo de tokens debe contener "
                "un objeto JSON."
            )

        self._validate_token_data(
            token_data
        )

        return token_data

    def save(
        self,
        token_response: dict[str, Any],
        current_refresh_token: str | None = None,
    ) -> dict[str, Any]:
        """
        Normaliza y guarda una respuesta OAuth.

        Si la respuesta no incluye refresh_token,
        conserva el refresh token anterior informado.
        """

        if not isinstance(
            token_response,
            dict,
        ):
            raise TokenStoreError(
                "La respuesta OAuth debe ser "
                "un diccionario."
            )

        access_token = self._normalize_secret(
            token_response.get(
                "access_token"
            )
        )

        refresh_token = self._normalize_secret(
            token_response.get(
                "refresh_token"
            )
        )

        if not refresh_token:
            refresh_token = (
                self._normalize_secret(
                    current_refresh_token
                )
            )

        if not access_token:
            raise TokenStoreError(
                "La respuesta OAuth no contiene "
                "un access_token válido."
            )

        if not refresh_token:
            raise TokenStoreError(
                "La respuesta OAuth no contiene "
                "un refresh_token válido."
            )

        expires_in = self._normalize_expires_in(
            token_response.get(
                "expires_in"
            )
        )

        now = datetime.now(
            timezone.utc
        )

        expires_at = (
            now
            + timedelta(
                seconds=expires_in
            )
        )

        token_data = {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": (
                token_response.get(
                    "token_type"
                )
                or "Bearer"
            ),
            "expires_in": expires_in,
            "expires_at": (
                expires_at.isoformat()
            ),
            "user_id": token_response.get(
                "user_id"
            ),
            "scope": token_response.get(
                "scope"
            ),
            "updated_at": now.isoformat(),
        }

        self._write_atomically(
            token_data
        )

        return token_data

    def import_tokens(
        self,
        access_token: str,
        refresh_token: str,
        expires_in: int,
        token_type: str = "Bearer",
        user_id: int | str | None = None,
        scope: str | None = None,
    ) -> dict[str, Any]:
        """
        Importa tokens proporcionados externamente.
        """

        return self.save({
            "access_token": access_token,
            "refresh_token": refresh_token,
            "expires_in": expires_in,
            "token_type": token_type,
            "user_id": user_id,
            "scope": scope,
        })

    def clear(self) -> None:
        """
        Elimina el archivo local de tokens.
        """

        if not self.exists():
            return

        try:
            self.file_path.unlink()

        except OSError as error:
            raise TokenStoreError(
                "No fue posible eliminar el archivo "
                "local de tokens."
            ) from error

    def is_access_token_valid(self) -> bool:
        """
        Indica si existe un access token no expirado.
        """

        try:
            token_data = self.load()

        except TokenStoreError:
            return False

        expires_at = self._parse_datetime(
            token_data["expires_at"]
        )

        validation_time = (
            datetime.now(
                timezone.utc
            )
            + timedelta(
                seconds=(
                    self.expiration_margin_seconds
                )
            )
        )

        return expires_at > validation_time

    def get_access_token(self) -> str:
        """
        Retorna el access token solamente si es válido.
        """

        token_data = self.load()

        if not self.is_access_token_valid():
            raise TokenStoreError(
                "El access token almacenado está "
                "expirado o próximo a expirar."
            )

        return token_data[
            "access_token"
        ]

    def get_refresh_token(self) -> str:
        """
        Retorna el refresh token almacenado.
        """

        token_data = self.load()

        refresh_token = (
            self._normalize_secret(
                token_data.get(
                    "refresh_token"
                )
            )
        )

        if not refresh_token:
            raise TokenStoreError(
                "No existe un refresh token válido."
            )

        return refresh_token

    def _write_atomically(
        self,
        token_data: dict[str, Any],
    ) -> None:
        """
        Graba los tokens utilizando un archivo temporal.

        La sustitución atómica reduce el riesgo de dejar
        el archivo incompleto durante una actualización.
        """

        try:
            self.file_path.parent.mkdir(
                parents=True,
                exist_ok=True,
            )

            temporary_path = (
                self.file_path.with_suffix(
                    f"{self.file_path.suffix}.tmp"
                )
            )

            temporary_path.write_text(
                json.dumps(
                    token_data,
                    ensure_ascii=False,
                    indent=4,
                ) + "\n",
                encoding="utf-8",
            )

            os.replace(
                temporary_path,
                self.file_path,
            )

        except OSError as error:
            raise TokenStoreError(
                "No fue posible guardar los tokens "
                "OAuth localmente."
            ) from error

    def _validate_token_data(
        self,
        token_data: dict[str, Any],
    ) -> None:
        """
        Valida los campos mínimos del archivo.
        """

        missing_fields = (
            self.REQUIRED_TOKEN_FIELDS
            - token_data.keys()
        )

        if missing_fields:
            formatted_fields = ", ".join(
                sorted(
                    missing_fields
                )
            )

            raise TokenStoreError(
                "El archivo de tokens no contiene "
                "los campos obligatorios: "
                f"{formatted_fields}"
            )

        if not self._normalize_secret(
            token_data.get(
                "access_token"
            )
        ):
            raise TokenStoreError(
                "El archivo no contiene un "
                "access_token válido."
            )

        if not self._normalize_secret(
            token_data.get(
                "refresh_token"
            )
        ):
            raise TokenStoreError(
                "El archivo no contiene un "
                "refresh_token válido."
            )

        self._parse_datetime(
            token_data.get(
                "expires_at"
            )
        )

    @staticmethod
    def _normalize_secret(
        value: Any,
    ) -> str | None:
        """
        Normaliza un valor secreto sin mostrarlo.
        """

        if not isinstance(
            value,
            str,
        ):
            return None

        normalized_value = (
            value.strip()
        )

        return (
            normalized_value
            or None
        )

    @staticmethod
    def _normalize_expires_in(
        value: Any,
    ) -> int:
        """
        Valida la duración de un access token.
        """

        if isinstance(
            value,
            bool,
        ):
            raise TokenStoreError(
                "expires_in debe ser un "
                "número entero positivo."
            )

        try:
            expires_in = int(
                value
            )

        except (
            TypeError,
            ValueError,
        ) as error:
            raise TokenStoreError(
                "expires_in debe ser un "
                "número entero positivo."
            ) from error

        if expires_in <= 0:
            raise TokenStoreError(
                "expires_in debe ser un "
                "número entero positivo."
            )

        return expires_in

    @staticmethod
    def _parse_datetime(
        value: Any,
    ) -> datetime:
        """
        Convierte una fecha ISO 8601 a UTC.
        """

        if not isinstance(
            value,
            str,
        ):
            raise TokenStoreError(
                "expires_at debe contener una "
                "fecha ISO 8601 válida."
            )

        normalized_value = (
            value.replace(
                "Z",
                "+00:00",
            )
        )

        try:
            parsed_value = (
                datetime.fromisoformat(
                    normalized_value
                )
            )

        except ValueError as error:
            raise TokenStoreError(
                "expires_at debe contener una "
                "fecha ISO 8601 válida."
            ) from error

        if parsed_value.tzinfo is None:
            parsed_value = (
                parsed_value.replace(
                    tzinfo=timezone.utc
                )
            )

        return parsed_value.astimezone(
            timezone.utc
        )