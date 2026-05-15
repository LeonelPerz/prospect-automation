from prospect_automation.sheets.rows import should_enrich_row, should_score_row


def test_skip_enrich_when_ok_without_forzar() -> None:
    row = {"tavily_estado": "ok", "enriquecimiento_json": '{"schema_version":"1"}'}
    assert should_enrich_row(row, forzar=False) is False


def test_enrich_when_forzar() -> None:
    row = {"tavily_estado": "ok", "enriquecimiento_json": "{}"}
    assert should_enrich_row(row, forzar=True) is True


def test_skip_score_when_json_and_timestamp_without_forzar() -> None:
    row = {"puntuacion_json": '{"schema_version":"1"}', "puntuado_en": "2026-05-15T00:00:00Z"}
    assert should_score_row(row, forzar=False) is False


def test_score_when_missing_json() -> None:
    row = {"puntuado_en": "2026-05-15T00:00:00Z"}
    assert should_score_row(row, forzar=False) is True
