"""The web API. Run it with:  uv run --env-file .env uvicorn researchgraph_api.main:app"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from psycopg import Error as DatabaseError

from researchgraph_api.auth import Authenticator, AuthError
from researchgraph_api.config import Settings, load_settings
from researchgraph_api.db import create_pool
from researchgraph_api.deps import CurrentUser
from researchgraph_api.openalex import OpenAlex, OpenAlexError
from researchgraph_api.routes import bibtex, papers, projects, search


def create_app(
    settings: Settings | None = None,
    authenticator: Authenticator | None = None,
    openalex: OpenAlex | None = None,
):
    settings = settings or load_settings()
    pool = create_pool(settings.database_url)
    auth = authenticator or Authenticator(settings)
    openalex = openalex or OpenAlex(settings.openalex_api_key, httpx.Client(timeout=20))

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        pool.open(wait=False)
        yield
        pool.close()

    app = FastAPI(title="ResearchGraph API", lifespan=lifespan)
    app.state.pool = pool
    app.state.auth = auth
    app.state.openalex = openalex
    app.include_router(projects.router)
    app.include_router(search.router)
    app.include_router(papers.router)
    app.include_router(bibtex.router)

    @app.exception_handler(AuthError)
    async def explain_auth_error(_: Request, error: AuthError) -> JSONResponse:
        headers = {"WWW-Authenticate": "Bearer"} if error.status == 401 else None
        return JSONResponse({"detail": error.message}, error.status, headers)

    @app.exception_handler(OpenAlexError)
    async def explain_openalex_error(_: Request, error: OpenAlexError) -> JSONResponse:
        return JSONResponse({"detail": error.message}, error.status)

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
    def me(user: CurrentUser) -> dict[str, str]:
        """Who is signed in. The website uses it to check that a session works."""
        return {"id": str(user.id), "email": user.email}

    return app


def __getattr__(name: str):
    # Lets uvicorn find "app" without creating it when tests import this module.
    if name == "app":
        return create_app()
    raise AttributeError(name)
