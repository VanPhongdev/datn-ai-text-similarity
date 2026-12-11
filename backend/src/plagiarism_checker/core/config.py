"""Repository paths and environment settings shared by the application."""

import os
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[4]
POSTGRES_SCHEMA_PATH = PROJECT_ROOT / "database" / "schema.sql"
DATASET_PATH = PROJECT_ROOT / "datasets" / "text_pairs.csv"
EXPERIMENT_RESULTS_DIR = PROJECT_ROOT / "experiments" / "results"

POSTGRES_DSN_ENV = "PLAGIARISM_POSTGRES_DSN"


def postgres_dsn():
    return os.getenv(POSTGRES_DSN_ENV)


def allowed_cors_origins():
    origins = os.getenv("PLAGIARISM_CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
    return [origin for item in origins.split(",") if (origin := item.strip()) and origin != "*"]


def env_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    if value.strip().lower() in {"true", "false"}:
        return value.strip().lower() == "true"
    raise ValueError(f"{name} phải là true hoặc false.")


def env_choice(name: str, default: str, choices: tuple[str, ...]) -> str:
    value = os.getenv(name, default).strip().lower()
    if value not in choices:
        raise ValueError(f"{name} phải là một trong các giá trị {', '.join(choices)}.")
    return value


def env_positive_int(name: str, default: int) -> int:
    try:
        value = int(os.getenv(name, str(default)))
    except ValueError:
        value = 0
    if value < 1:
        raise ValueError(f"{name} phải là số nguyên dương.")
    return value


@dataclass(frozen=True)
class AuthSettings:
    access_seconds: int
    refresh_seconds: int
    secure: bool
    httponly: bool
    samesite: str

    def cookie_options(self):
        return dict(secure=self.secure, httponly=self.httponly, samesite=self.samesite)


def environment() -> str:
    return env_choice("PLAGIARISM_ENV", "development", ("development", "test", "staging", "production"))


def app_name() -> str:
    return os.getenv("PLAGIARISM_APP_NAME", "").strip() or "Kiểm tra trùng lặp văn bản"


def secret_key() -> str:
    key = os.getenv("PLAGIARISM_SECRET_KEY", "").strip()
    if environment() in {"staging", "production"} and len(key) < 32:
        raise ValueError("PLAGIARISM_SECRET_KEY phải có ít nhất 32 ký tự ở staging và production.")
    return key


def auth_settings() -> AuthSettings:
    settings = AuthSettings(
        access_seconds=60 * env_positive_int("PLAGIARISM_ACCESS_TOKEN_EXPIRE_MINUTES", 30),
        refresh_seconds=86400 * env_positive_int("PLAGIARISM_REFRESH_TOKEN_EXPIRE_DAYS", 7),
        secure=env_bool("PLAGIARISM_COOKIE_SECURE", True),
        httponly=env_bool("PLAGIARISM_COOKIE_HTTPONLY", True),
        samesite=env_choice("PLAGIARISM_COOKIE_SAMESITE", "lax", ("lax", "strict", "none")),
    )
    if settings.access_seconds >= settings.refresh_seconds:
        raise ValueError("Thời hạn access token phải ngắn hơn thời hạn refresh token.")
    if settings.samesite == "none" and not settings.secure:
        raise ValueError("Cookie SameSite=None yêu cầu PLAGIARISM_COOKIE_SECURE=true.")
    if environment() in {"staging", "production"} and not (settings.secure and settings.httponly):
        raise ValueError("Cookie staging và production yêu cầu Secure và HttpOnly.")
    return settings
