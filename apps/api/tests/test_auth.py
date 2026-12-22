import time
from uuid import uuid4

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient
from researchgraph_api.auth import Authenticator
from researchgraph_api.config import Settings
from researchgraph_api.main import create_app

SETTINGS = Settings(
    supabase_url="https://example.supabase.co",
    # Never reached: these tests don't touch the database.
    database_url="postgresql://nobody@127.0.0.1:1/none",
    allowed_emails=frozenset({"invited@example.com"}),
)
KEY = ec.generate_private_key(ec.SECP256R1())


class FakeKeys:
    """Stands in for Supabase's published public keys."""

    def get_signing_key_from_jwt(self, token):
        return KEY.public_key()


def token(key=KEY, algorithm="ES256", **changes):
    claims = {
        "sub": str(uuid4()),
        "email": "Invited@Example.com",
        "aud": "authenticated",
        "iss": SETTINGS.issuer,
        "exp": int(time.time()) + 3600,
    } | changes
    return jwt.encode({k: v for k, v in claims.items() if v is not None}, key, algorithm)


@pytest.fixture
def client():
    with TestClient(create_app(SETTINGS, Authenticator(SETTINGS, FakeKeys()))) as client:
        yield client


def get_me(client, value):
    return client.get("/me", headers={"Authorization": f"Bearer {value}"})


def test_a_valid_token_identifies_the_user(client):
    user_id = str(uuid4())
    response = get_me(client, token(sub=user_id))
    assert response.status_code == 200
    assert response.json() == {"id": user_id, "email": "Invited@Example.com"}


def test_no_token_is_refused(client):
    response = client.get("/me")
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


@pytest.mark.parametrize(
    "bad_token",
    [
        token(exp=int(time.time()) - 60),  # expired
        token(iss="https://other.supabase.co/auth/v1"),  # another project
        token(aud="anon"),  # not a signed-in user
        token(key=ec.generate_private_key(ec.SECP256R1())),  # signed by someone else
        token(key="a-shared-secret-that-anyone-might-know", algorithm="HS256"),
        token(exp=None),  # never expires
        token(sub="not-a-user-id"),
        "not.a.token",
    ],
)
def test_invalid_tokens_are_refused(client, bad_token):
    response = get_me(client, bad_token)
    assert response.status_code == 401
    assert response.json() == {"detail": "Please sign in again."}


def test_people_who_are_not_invited_are_refused(client):
    response = get_me(client, token(email="stranger@example.com"))
    assert response.status_code == 403
    assert "invite-only" in response.json()["detail"]


def test_health_reports_an_unreachable_database(client):
    response = client.get("/health")
    assert response.status_code == 503
    assert response.json() == {"status": "error", "database": "unreachable"}
