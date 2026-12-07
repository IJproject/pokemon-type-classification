"""Fetch PokeAPI resources and cache their responses on disk."""

import json
import os
import tempfile
import time
from pathlib import Path

import requests


class PokeApiClient:
    """Access PokeAPI with disk caching, rate limiting, and retries."""

    def __init__(
        self,
        cache_dir: Path,
        base_url: str = "https://pokeapi.co/api/v2",
        request_interval_sec: float = 0.2,
        timeout_sec: float = 30,
        max_retry_count: int = 3,
    ) -> None:
        self.cache_dir = cache_dir
        self.base_url = base_url.rstrip("/")
        self.request_interval_sec = request_interval_sec
        self.timeout_sec = timeout_sec
        self.max_retry_count = max_retry_count
        self.session = requests.Session()
        self.session.headers["User-Agent"] = (
            "pokemon-type-classification/0.1 (personal learning project)"
        )
        self._last_request_time: float | None = None

    def fetch_type_list(self) -> dict:
        return self._fetch_json("/type?limit=100", self.cache_dir / "type/index.json")

    def fetch_type(self, type_id: int) -> dict:
        return self._fetch_json(f"/type/{type_id}", self.cache_dir / f"type/{type_id}.json")

    def fetch_pokemon_species_list(self) -> dict:
        return self._fetch_json(
            "/pokemon-species?limit=100000",
            self.cache_dir / "pokemon-species/index.json",
        )

    def fetch_pokemon(self, pokemon_id: int) -> dict:
        return self._fetch_json(
            f"/pokemon/{pokemon_id}", self.cache_dir / f"pokemon/{pokemon_id}.json"
        )

    def download_file(self, url: str, dest_path: Path) -> None:
        if dest_path.exists():
            return
        response = self._request(url)
        self._write_bytes_atomic(dest_path, response.content)

    def _fetch_json(self, path: str, cache_path: Path) -> dict:
        if cache_path.exists():
            with cache_path.open(encoding="utf-8") as file:
                return json.load(file)

        data: dict = self._request(f"{self.base_url}{path}").json()
        payload = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
        self._write_bytes_atomic(cache_path, payload)
        return data

    def _request(self, url: str) -> requests.Response:
        for retry_count in range(self.max_retry_count + 1):
            # Wait only for real HTTP requests, in respect of PokeAPI fair use.
            if self._last_request_time is not None:
                elapsed = time.monotonic() - self._last_request_time
                time.sleep(max(0.0, self.request_interval_sec - elapsed))
            self._last_request_time = time.monotonic()

            try:
                response = self.session.get(url, timeout=self.timeout_sec)
            except (requests.ConnectionError, requests.Timeout):
                if retry_count == self.max_retry_count:
                    raise
            else:
                if response.status_code != 429 and response.status_code < 500:
                    response.raise_for_status()
                    return response
                if retry_count == self.max_retry_count:
                    response.raise_for_status()

            time.sleep(2**retry_count)

        raise RuntimeError("Request retry loop ended unexpectedly")

    @staticmethod
    def _write_bytes_atomic(path: Path, payload: bytes) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as file:
                temporary_path = Path(file.name)
                file.write(payload)
            # Replace only after a complete write so interruptions leave no partial cache.
            os.replace(temporary_path, path)
        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)
