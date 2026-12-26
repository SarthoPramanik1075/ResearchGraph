"""Private PDF storage in Supabase Storage, used only with the secret key, only here.

Checked against our Supabase project on 2026-12-23: upload with POST, signed links that
are relative to /storage/v1, and a delete that is harmless for files already gone.
"""

import logging
from urllib.parse import quote

import httpx
from psycopg import Connection

BUCKET = "papers"
LINK_SECONDS = 300

log = logging.getLogger(__name__)


class StorageError(Exception):
    message = "File storage isn't answering. Please try again in a minute."


class Storage:
    def __init__(self, supabase_url: str, secret_key: str, http: httpx.Client):
        self._base = f"{supabase_url}/storage/v1"
        self._headers = {"apikey": secret_key, "Authorization": f"Bearer {secret_key}"}
        self._http = http

    def _request(self, method: str, path: str, **kwargs) -> httpx.Response:
        try:
            response = self._http.request(
                method,
                self._base + path,
                headers=self._headers | kwargs.pop("headers", {}),
                **kwargs,
            )
        except httpx.HTTPError as error:
            raise StorageError() from error
        if response.status_code >= 500:
            raise StorageError()
        if response.status_code >= 400:
            # Anything else means our request was wrong: report it, don't hide it.
            raise RuntimeError(f"Storage answered {response.status_code} for {method} {path}")
        return response

    def upload(self, path: str, data: bytes) -> None:
        self._request(
            "POST",
            f"/object/{BUCKET}/{quote(path)}",
            content=data,
            headers={"Content-Type": "application/pdf", "x-upsert": "true"},
        )

    def signed_url(self, path: str, seconds: int = LINK_SECONDS) -> str:
        response = self._request(
            "POST", f"/object/sign/{BUCKET}/{quote(path)}", json={"expiresIn": seconds}
        )
        return self._base + response.json()["signedURL"]

    def delete(self, paths: list[str]) -> None:
        """Never raises: a file left behind only uses space, so we log it instead."""
        if not paths:
            return
        try:
            self._request("DELETE", f"/object/{BUCKET}", json={"prefixes": paths})
        except (StorageError, RuntimeError):
            log.exception("Could not delete %d file(s) from storage", len(paths))


def delete_unused_files(db: Connection, storage: Storage, paths: list[str]) -> None:
    """After rows of paper_files were deleted or changed: delete the files, and the text read
    from them, that no paper points to any more."""
    db.execute(
        """delete from paper_texts t
           where not exists (select 1 from paper_files f where f.sha256 = t.sha256)"""
    )
    paths = [path for path in paths if path]
    if not paths:
        return
    still_used = {
        row["storage_path"]
        for row in db.execute(
            "select distinct storage_path from paper_files where storage_path = any(%s)",
            [list(set(paths))],
        )
    }
    storage.delete(sorted(set(paths) - still_used))
