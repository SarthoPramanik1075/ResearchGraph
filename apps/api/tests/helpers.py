"""Test helpers: login tokens signed with a key only the tests know, and a fake OpenAlex."""

import json
import time
from pathlib import Path
from uuid import UUID, uuid4

import httpx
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


class FakeOpenAlexServer:
    """Stands in for api.openalex.org. Tests set `reply`; `calls` records requests."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.calls: list[httpx.Request] = []
        self.reply = lambda request: httpx.Response(200, json=sample_search())

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.calls.append(request)
        return self.reply(request)

    def client(self) -> httpx.Client:
        return httpx.Client(transport=httpx.MockTransport(self.handle))


def sample_search() -> dict:
    """A real OpenAlex answer (CC0 data) for "deep residual learning", 2015-2016."""
    return json.loads((Path(__file__).parent / "data" / "openalex_search.json").read_text())


def sample_work() -> dict:
    """The ResNet paper as the single-paper endpoint returns it."""
    return sample_search()["results"][0]


class FakeStorageServer:
    """Stands in for Supabase Storage. `files` holds what is stored, by path."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.files: dict[str, bytes] = {}
        self.calls: list[httpx.Request] = []
        self.down = False

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.calls.append(request)
        if self.down:
            return httpx.Response(503)
        path = request.url.path.removeprefix("/storage/v1")
        if request.method == "POST" and path.startswith("/object/sign/papers/"):
            name = path.removeprefix("/object/sign/papers/")
            return httpx.Response(200, json={"signedURL": f"/object/sign/papers/{name}?token=t"})
        if request.method == "POST" and path.startswith("/object/papers/"):
            self.files[path.removeprefix("/object/papers/")] = request.content
            return httpx.Response(200, json={"Key": path})
        if request.method == "DELETE" and path == "/object/papers":
            for name in json.loads(request.content)["prefixes"]:
                self.files.pop(name, None)
            return httpx.Response(200, json=[])
        return httpx.Response(400)

    def client(self) -> httpx.Client:
        return httpx.Client(transport=httpx.MockTransport(self.handle))

    @property
    def uploads(self) -> list[httpx.Request]:
        return [c for c in self.calls if c.method == "POST" and "/object/sign/" not in c.url.path]


def make_pdf(*lines: str, title: str | None = None, password: str | None = None) -> bytes:
    """A small real PDF with these lines of text on its first page."""
    import pymupdf

    document = pymupdf.open()
    page = document.new_page()
    for n, line in enumerate(lines):
        page.insert_text((72, 72 + 14 * n), line, fontsize=10)
    if title:
        document.set_metadata({"title": title})
    options = {}
    if password:
        options = {
            "encryption": pymupdf.PDF_ENCRYPT_AES_256,
            "user_pw": password,
            "owner_pw": password,
        }
    data = document.tobytes(**options)
    document.close()
    return data
