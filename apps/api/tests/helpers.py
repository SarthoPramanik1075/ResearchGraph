"""Login tokens for tests, signed with a key that only the tests know."""

import time
from uuid import UUID, uuid4

import jwt
from cryptography.hazmat.primitives.asymmetric import ec

SUPABASE_URL = "https://example.supabase.co"
ISSUER = f"{SUPABASE_URL}/auth/v1"
INVITED = "invited@example.com"
KEY = ec.generate_private_key(ec.SECP256R1())


class FakeKeys:
    """Stands in for Supabase's published public keys."""

    def get_signing_key_from_jwt(self, token):
        return KEY.public_key()


def token(key=KEY, algorithm="ES256", **changes) -> str:
    claims = {
        "sub": str(uuid4()),
        "email": "Invited@Example.com",
        "aud": "authenticated",
        "iss": ISSUER,
        "exp": int(time.time()) + 3600,
    } | changes
    return jwt.encode({k: v for k, v in claims.items() if v is not None}, key, algorithm)


def headers_for(user_id: UUID) -> dict[str, str]:
    return {"Authorization": f"Bearer {token(sub=str(user_id))}"}
