from __future__ import annotations

import time
from typing import Any

import httpx


class TavilyClient:
    def __init__(
        self,
        api_key: str,
        http_client: httpx.Client | None = None,
        *,
        max_retries: int = 4,
        backoff_seconds: float = 1.0,
    ) -> None:
        self._api_key = api_key
        self._client = http_client or httpx.Client(timeout=30.0)
        self._owns_client = http_client is None
        self._max_retries = max_retries
        self._backoff_seconds = backoff_seconds

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def search(self, *, query: str, max_results: int, search_depth: str) -> dict[str, Any]:
        url = "https://api.tavily.com/search"
        body = {
            "api_key": self._api_key,
            "query": query,
            "max_results": max_results,
            "search_depth": search_depth,
            "include_answer": True,
        }
        last_exc: Exception | None = None
        for attempt in range(self._max_retries):
            try:
                resp = self._client.post(url, json=body)
                if resp.status_code in (429, 500, 502, 503, 504):
                    resp.raise_for_status()
                resp.raise_for_status()
                return resp.json()
            except httpx.HTTPStatusError as exc:
                last_exc = exc
                if attempt >= self._max_retries - 1:
                    break
                sleep_for = self._backoff_seconds * (2**attempt)
                time.sleep(sleep_for)
            except httpx.HTTPError as exc:
                last_exc = exc
                if attempt >= self._max_retries - 1:
                    break
                sleep_for = self._backoff_seconds * (2**attempt)
                time.sleep(sleep_for)
        assert last_exc is not None
        raise last_exc
