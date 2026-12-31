import os
from dataclasses import dataclass
from functools import lru_cache
from typing import Mapping, Tuple
from urllib.parse import urlsplit

from dotenv import load_dotenv
from pydantic import SecretStr
from sqlalchemy.exc import ArgumentError
from sqlalchemy.engine import make_url

DEFAULT_GROQ_MODEL = "llama-3.3-70b-versatile"
DEFAULT_RAG_TOP_K = 5
MAX_RAG_TOP_K = 20
DEFAULT_LOG_LEVEL = "INFO"
DEFAULT_CORS_ORIGINS = ("http://localhost:5173",)
DEFAULT_JWT_ACCESS_TOKEN_MINUTES = 15
MAX_JWT_ACCESS_TOKEN_MINUTES = 1440
VALID_LOG_LEVELS = frozenset({"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"})


class ConfigurationError(ValueError):
    """Raised when application settings are missing or invalid."""


@dataclass(frozen=True)
class Settings:
    database_url: SecretStr
    groq_api_key: SecretStr
    jwt_secret_key: SecretStr
    auth_cookie_secure: bool
    groq_model: str = DEFAULT_GROQ_MODEL
    rag_top_k: int = DEFAULT_RAG_TOP_K
    log_level: str = DEFAULT_LOG_LEVEL
    cors_origins: Tuple[str, ...] = DEFAULT_CORS_ORIGINS
    jwt_access_token_minutes: int = DEFAULT_JWT_ACCESS_TOKEN_MINUTES

    @classmethod
    def from_environment(cls, environ: Mapping[str, str]) -> "Settings":
        database_url = environ.get("DATABASE_URL", "").strip()
        if not database_url:
            raise ConfigurationError("DATABASE_URL is required.")
        try:
            parsed_database_url = make_url(database_url)
        except ArgumentError:
            raise ConfigurationError(
                "DATABASE_URL must be a valid SQLAlchemy database URL."
            ) from None
        if parsed_database_url.drivername != "postgresql+asyncpg":
            raise ConfigurationError(
                "DATABASE_URL must use the postgresql+asyncpg driver."
            )

        groq_api_key = environ.get("GROQ_API_KEY", "").strip()
        if not groq_api_key:
            raise ConfigurationError("GROQ_API_KEY is required.")

        jwt_secret_key = environ.get("JWT_SECRET_KEY", "").strip()
        if not jwt_secret_key:
            raise ConfigurationError("JWT_SECRET_KEY is required.")
        if len(jwt_secret_key.encode("utf-8")) < 32:
            raise ConfigurationError(
                "JWT_SECRET_KEY must contain at least 32 bytes."
            )

        access_token_minutes_value = environ.get(
            "JWT_ACCESS_TOKEN_MINUTES",
            str(DEFAULT_JWT_ACCESS_TOKEN_MINUTES),
        )
        try:
            access_token_minutes = int(access_token_minutes_value)
        except ValueError:
            raise ConfigurationError(
                "JWT_ACCESS_TOKEN_MINUTES must be an integer from 1 to "
                f"{MAX_JWT_ACCESS_TOKEN_MINUTES}."
            ) from None
        if not 1 <= access_token_minutes <= MAX_JWT_ACCESS_TOKEN_MINUTES:
            raise ConfigurationError(
                "JWT_ACCESS_TOKEN_MINUTES must be an integer from 1 to "
                f"{MAX_JWT_ACCESS_TOKEN_MINUTES}."
            )

        auth_cookie_secure_setting = environ.get("AUTH_COOKIE_SECURE")
        if auth_cookie_secure_setting is None:
            raise ConfigurationError("AUTH_COOKIE_SECURE is required.")
        auth_cookie_secure_value = auth_cookie_secure_setting.strip().lower()
        if auth_cookie_secure_value not in {"true", "false"}:
            raise ConfigurationError(
                "AUTH_COOKIE_SECURE must be either true or false."
            )
        auth_cookie_secure = auth_cookie_secure_value == "true"

        groq_model = environ.get("GROQ_MODEL", DEFAULT_GROQ_MODEL).strip()
        if not groq_model:
            raise ConfigurationError("GROQ_MODEL cannot be empty.")

        rag_top_k_value = environ.get("RAG_TOP_K")
        if rag_top_k_value is None:
            rag_top_k = DEFAULT_RAG_TOP_K
        else:
            try:
                rag_top_k = int(rag_top_k_value)
            except ValueError:
                raise ConfigurationError(
                    f"RAG_TOP_K must be an integer from 1 to {MAX_RAG_TOP_K}."
                ) from None
        if not 1 <= rag_top_k <= MAX_RAG_TOP_K:
            raise ConfigurationError(
                f"RAG_TOP_K must be an integer from 1 to {MAX_RAG_TOP_K}."
            )

        log_level = environ.get("LOG_LEVEL", DEFAULT_LOG_LEVEL).strip().upper()
        if log_level not in VALID_LOG_LEVELS:
            raise ConfigurationError(
                "LOG_LEVEL must be one of DEBUG, INFO, WARNING, ERROR, or CRITICAL."
            )

        cors_origins_value = environ.get("CORS_ORIGINS")
        if cors_origins_value is None:
            cors_origins = DEFAULT_CORS_ORIGINS
        else:
            cors_origins = tuple(
                origin.strip()
                for origin in cors_origins_value.split(",")
                if origin.strip()
            )
            if not cors_origins:
                raise ConfigurationError("CORS_ORIGINS cannot be empty.")
            if any(not _is_origin(origin) for origin in cors_origins):
                raise ConfigurationError(
                    "CORS_ORIGINS must contain comma-separated HTTP(S) origins."
                )
        if not auth_cookie_secure and any(
            urlsplit(origin).scheme == "https" for origin in cors_origins
        ):
            raise ConfigurationError(
                "AUTH_COOKIE_SECURE must be true when CORS_ORIGINS includes HTTPS."
            )

        return cls(
            database_url=SecretStr(database_url),
            groq_api_key=SecretStr(groq_api_key),
            jwt_secret_key=SecretStr(jwt_secret_key),
            groq_model=groq_model,
            rag_top_k=rag_top_k,
            log_level=log_level,
            cors_origins=cors_origins,
            jwt_access_token_minutes=access_token_minutes,
            auth_cookie_secure=auth_cookie_secure,
        )


def _is_origin(value: str) -> bool:
    try:
        parsed = urlsplit(value)
        port = parsed.port
    except ValueError:
        return False
    return (
        parsed.scheme in {"http", "https"}
        and bool(parsed.netloc)
        and parsed.hostname is not None
        and (port is None or 0 <= port <= 65535)
        and parsed.username is None
        and parsed.password is None
        and not parsed.path
        and not parsed.query
        and not parsed.fragment
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    load_dotenv()
    return Settings.from_environment(os.environ)
