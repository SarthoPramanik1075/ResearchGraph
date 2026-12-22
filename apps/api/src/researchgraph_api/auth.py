"""Checks the login token that Supabase gives to a signed-in user.

The website sends it in the header "Authorization: Bearer <token>". A valid
token proves who the user is, because only Supabase holds the private key that
signs it. We check the signature with Supabase's public keys, so this needs no
request to Supabase except to fetch those keys now and then.
"""

from dataclasses import dataclass
from typing import Any, Protocol
from uuid import UUID

import jwt

from researchgraph_api.config import Settings

# Supabase signs with an asymmetric key. HS256 (a shared secret) is refused on
# purpose: anyone holding that secret could create tokens.
ALGORITHMS = ["ES256", "RS256"]


class AuthError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


@dataclass(frozen=True)
class User:
    id: UUID
    email: str


class KeySource(Protocol):
    def get_signing_key_from_jwt(self, token: str) -> Any: ...


class Authenticator:
    def __init__(self, settings: Settings, keys: KeySource | None = None):
        self._settings = settings
        # Keeps the keys for 10 minutes, the time Supabase itself caches them.
        self._keys = keys or jwt.PyJWKClient(settings.jwks_url, cache_keys=True, lifespan=600)

    def user(self, token: str) -> User:
        try:
            key = self._keys.get_signing_key_from_jwt(token)
            claims = jwt.decode(
                token,
                key,
                algorithms=ALGORITHMS,
                audience="authenticated",
                issuer=self._settings.issuer,
                options={"require": ["exp", "sub", "aud", "iss"]},
            )
            user = User(id=UUID(claims["sub"]), email=str(claims.get("email", "")))
        except (jwt.PyJWTError, ValueError) as error:
            # Expired, wrong signature, from another project, or not a token at all.
            raise AuthError(401, "Please sign in again.") from error

        if user.email.casefold() not in self._settings.allowed_emails:
            raise AuthError(403, "ResearchGraph is invite-only for now.")
        return user
