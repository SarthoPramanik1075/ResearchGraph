"""The web API. Run it with:  uv run --env-file .env uvicorn researchgraph_api.main:app"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from psycopg import Error as DatabaseError

from researchgraph_api.auth import Authenticator, AuthError, User
from researchgraph_api.config import Settings, load_settings
from researchgraph_api.db import create_pool


def create_app(settings: Settings | None = None, authenticator: Authenticator | None = None):
    settings = settings or load_settings()
    pool = create_pool(settings.database_url)
    auth = authenticator or Authenticator(settings)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        pool.open(wait=False)
        yield
        pool.close()

    app = FastAPI(title="ResearchGraph API", lifespan=lifespan)
    app.state.pool = pool

    @app.exception_handler(AuthError)
    async def explain_auth_error(_: Request, error: AuthError) -> JSONResponse:
        headers = {"WWW-Authenticate": "Bearer"} if error.status == 401 else None
        return JSONResponse({"detail": error.message}, error.status, headers)

    bearer = HTTPBearer(auto_error=False)

    def current_user(
        credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    ) -> User:
        if credentials is None:
            raise AuthError(401, "Please sign in.")
        return auth.user(credentials.credentials)

    @app.get("/health")
    def health() -> JSONResponse:
        """Is the API awake, and can it reach the database? Needs no sign-in."""
        try:
            with pool.connection(timeout=5) as connection:
                connection.execute("select 1")
        except (DatabaseError, TimeoutError):
            # A paused Supabase project ends up here. The reason stays in the logs.
            return JSONResponse({"status": "error", "database": "unreachable"}, 503)
        return JSONResponse({"status": "ok", "database": "ok"})

    @app.get("/me")
    def me(user: Annotated[User, Depends(current_user)]) -> dict[str, str]:
        """Who is signed in. The website uses it to check that a session works."""
        return {"id": str(user.id), "email": user.email}

    return app


def __getattr__(name: str):
    # Lets uvicorn find "app" without creating it when tests import this module.
    if name == "app":
        return create_app()
    raise AttributeError(name)
