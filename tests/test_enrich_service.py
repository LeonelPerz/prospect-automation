from prospect_automation.services.enrich import build_enrichment_payload


def test_build_enrichment_payload_ok() -> None:
    tavily = {
        "answer": "Resumen",
        "results": [{"title": "T", "url": "https://u.test", "content": "C"}],
    }
    payload = build_enrichment_payload(
        query="https://linkedin.com/in/x",
        tavily=tavily,
        resumen_max_chars=8000,
    )
    assert payload.estado == "ok"
    assert "https://u.test" in payload.fuentes
    assert payload.resumen
