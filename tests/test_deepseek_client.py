from types import SimpleNamespace

import pytest

from prospect_automation.clients.deepseek import DeepSeekJsonClient


def test_deepseek_returns_parsed_json(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict = {}

    class FakeCompletions:
        def create(self, **kwargs: object) -> SimpleNamespace:
            captured.update(kwargs)
            msg = (
                '{"schema_version":"1","puntuacion":10,"etiqueta":"bajo",'
                '"justificacion_es":"abc","senales_positivas_es":"","riesgos_o_dudas_es":""}'
            )
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content=msg))],
            )

    class FakeChat:
        completions = FakeCompletions()

    class FakeClient:
        def __init__(self, *args: object, **kwargs: object) -> None:
            self.chat = FakeChat()

    monkeypatch.setattr("prospect_automation.clients.deepseek.OpenAI", FakeClient)

    c = DeepSeekJsonClient(api_key="k", base_url="https://api.deepseek.com", model="deepseek-chat")
    out = c.complete_json(system="sys", user="usr")
    assert out["puntuacion"] == 10
    assert captured["response_format"] == {"type": "json_object"}
