"""Settings, read from environment variables (see .env.example)."""

import os
from dataclasses import dataclass


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class Settings:
    supabase_url: str
    database_url: str
    # Only these people can use the API until accounts can be deleted (Phase 7).
    allowed_emails: frozenset[str]
    openalex_api_key: str = ""
    # Only the API uses it: it bypasses all access rules in Supabase.
    supabase_secret_key: str = ""
    # Websites allowed to call the API from a browser (PDF uploads), comma-separated.
    web_origins: tuple[str, ...] = ("http://localhost:3000",)

    @property
    def issuer(self) -> str:
        """Who signs the login tokens."""
        return f"{self.supabase_url}/auth/v1"

    @property
    def jwks_url(self) -> str:
        """Where Supabase publishes the public keys that check those signatures."""
        return f"{self.issuer}/.well-known/jwks.json"


def _required(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise ConfigError(f"{name} is not set. Add it to .env (see .env.example).")
    return value


def load_settings() -> Settings:
    emails = os.environ.get("ALLOWED_EMAILS", "")
    return Settings(
        supabase_url=_required("SUPABASE_URL").rstrip("/"),
        # The API may use its own address: Supabase's transaction mode (port 6543), which
        # lets many API copies share a few connections. The worker keeps DATABASE_URL.
        database_url=os.environ.get("API_DATABASE_URL", "").strip() or _required("DATABASE_URL"),
        allowed_emails=frozenset(e.strip().casefold() for e in emails.split(",") if e.strip()),
        openalex_api_key=_required("OPENALEX_API_KEY"),
        supabase_secret_key=_required("SUPABASE_SECRET_KEY"),
        web_origins=tuple(
            o.strip().rstrip("/")
            for o in os.environ.get("WEB_ORIGIN", "http://localhost:3000").split(",")
            if o.strip()
        ),
    )
