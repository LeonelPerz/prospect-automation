from prospect_automation.models.enrichment import EnrichmentPayloadV1


def test_enrichment_payload_roundtrip() -> None:
    payload = EnrichmentPayloadV1(
        estado="ok",
        query_usada="https://linkedin.com/in/foo",
        fuentes=["https://example.com/a"],
        resumen="texto" * 10,
        resultados_brutos=[{"title": "t", "url": "u", "content": "c"}],
    )
    data = payload.model_dump(mode="json")
    parsed = EnrichmentPayloadV1.model_validate(data)
    assert parsed.estado == "ok"
