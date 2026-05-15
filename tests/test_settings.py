import os

import pytest


@pytest.fixture(autouse=True)
def clear_env(monkeypatch: pytest.MonkeyPatch) -> None:
    keys_to_clear = [
        "GOOGLE_APPLICATION_CREDENTIALS",
        "GOOGLE_SHEET_ID",
        "GOOGLE_SHEET_TAB",
        "COLUMN_LINKEDIN_URL",
        "TAVILY_API_KEY",
        "DEEPSEEK_API_KEY",
    ]
    for key in keys_to_clear:
        monkeypatch.delenv(key, raising=False)


def test_settings_loads_required_fields(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GOOGLE_APPLICATION_CREDENTIALS", "/tmp/fake.json")
    monkeypatch.setenv("GOOGLE_SHEET_ID", "abc123")
    monkeypatch.setenv("GOOGLE_SHEET_TAB", "Prospects")
    monkeypatch.setenv("COLUMN_LINKEDIN_URL", "linkedin_url")
    monkeypatch.setenv("TAVILY_API_KEY", "tavily-test")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "deepseek-test")

    from prospect_automation.settings import Settings

    s = Settings()
    assert s.google_sheet_id == "abc123"
    assert s.google_sheet_tab == "Prospects"
    assert s.column_linkedin_url == "linkedin_url"
