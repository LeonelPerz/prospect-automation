from prospect_automation.services.score import build_scoring_user_message


def test_build_scoring_user_message_contains_url_and_context() -> None:
    msg = build_scoring_user_message(
        linkedin_url="https://linkedin.com/in/x",
        resumen="abc",
        enriquecimiento_json='{"schema_version":"1","estado":"ok"}',
    )
    assert "https://linkedin.com/in/x" in msg
    assert "abc" in msg
