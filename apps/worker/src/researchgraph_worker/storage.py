"""Downloads uploaded PDFs from Supabase Storage, with the secret key (server only)."""

from urllib.parse import quote

import httpx

BUCKET = "papers"


class StorageError(Exception):
    """Storage didn't answer properly. Worth trying again later."""


class Storage:
    def __init__(self, supabase_url: str, secret_key: str, http: httpx.Client):
        self._base = f"{supabase_url.rstrip('/')}/storage/v1"
        self._headers = {"apikey": secret_key, "Authorization": f"Bearer {secret_key}"}
        self._http = http

    def download(self, path: str) -> bytes:
        url = f"{self._base}/object/{BUCKET}/{quote(path)}"
        try:
            response = self._http.get(url, headers=self._headers)
        except httpx.HTTPError as error:
            raise StorageError(f"File storage didn't answer ({type(error).__name__}).") from error
        if response.status_code != 200:
            raise StorageError(f"File storage answered {response.status_code}.")
        return response.content
