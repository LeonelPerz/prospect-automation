import httpx
import pytest

from prospect_automation.clients.tavily import TavilyClient


@pytest.mark.parametrize("status", [500, 429])
def test_tavily_retries_then_ok(status: int, monkeypatch: pytest.MonkeyPatch) -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] < 2:
            return httpx.Response(status, json={"detail": "retry"})
        body = {
            "results": [
                {"title": "t1", "url": "https://a.example", "content": "c1"},
            ],
            "answer": "resumen corto",
        }
        return httpx.Response(200, json=body)

    transport = httpx.MockTransport(handler)
    client = TavilyClient(
        "k",
        http_client=httpx.Client(transport=transport, timeout=2.0),
        max_retries=3,
        backoff_seconds=0.0,
    )
    try:
        data = client.search(query="https://linkedin.com/in/foo", max_results=3, search_depth="basic")
        assert data["results"][0]["url"] == "https://a.example"
        assert calls["n"] == 2
    finally:
        client.close()
