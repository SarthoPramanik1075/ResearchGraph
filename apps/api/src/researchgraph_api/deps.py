"""Things that many endpoints need: the signed-in user and the database."""

from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from psycopg import Connection
from psycopg.rows import DictRow

from researchgraph_api.auth import AuthError, User
from researchgraph_api.db import transaction

_bearer = HTTPBearer(auto_error=False)


def current_user(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User:
    if credentials is None:
        raise AuthError(401, "Please sign in.")
    return request.app.state.auth.user(credentials.credentials)


def database(request: Request):
    """One transaction per request: all of its changes are saved, or none."""
    with transaction(request.app.state.pool) as connection:
        yield connection


CurrentUser = Annotated[User, Depends(current_user)]
Database = Annotated[Connection[DictRow], Depends(database)]
