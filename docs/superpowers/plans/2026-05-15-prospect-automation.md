# Prospect automation (Sheets + Tavily + DeepSeek) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implementar un CLI en Python (`uv`) que lea URLs de LinkedIn desde Google Sheets (cuenta de servicio), enriquezca cada fila con Tavily, persista JSON validado y columnas derivadas, y puntúe con DeepSeek según un ICP en YAML, con fases `enriquecer`, `puntuar`, `todo` e idempotencia salvo `--forzar`.

**Architecture:** Capa de **config** (Pydantic Settings + columnas nombradas), **modelos Pydantic** para contratos JSON v1, **clientes HTTP** delgados (Tavily, DeepSeek vía cliente OpenAI-compatible), **adaptador gspread** para leer/actualizar filas por índice, y **servicios** `enrich` / `score` orquestados por **Typer CLI**. Tests con `pytest` + `httpx.MockTransport` / `unittest.mock` para no llamar APIs reales en CI.

**Tech Stack:** Python 3.11+, `uv`, `pydantic` v2, `pydantic-settings`, `httpx`, `openai` (solo como cliente para DeepSeek), `gspread`, `google-auth`, `pyyaml`, `typer`, `pytest`.

---

## Mapa de archivos (greenfield)

| Ruta | Responsabilidad |
|------|------------------|
| `pyproject.toml` | Proyecto, deps, script de entrada `prospect-automation` |
| `.env.example` | Variables de entorno documentadas (sin secretos) |
| `config/icp.yaml` | Plantilla ICP editable |
| `src/prospect_automation/__init__.py` | Paquete |
| `src/prospect_automation/settings.py` | `Settings` con `pydantic-settings` |
| `src/prospect_automation/models/enrichment.py` | `EnrichmentPayloadV1` (JSON enriquecimiento) |
| `src/prospect_automation/models/scoring.py` | `ScoringPayloadV1` (JSON puntuación) |
| `src/prospect_automation/icp.py` | Cargar YAML → texto plano para prompt |
| `src/prospect_automation/clients/tavily.py` | POST `/search`, reintentos |
| `src/prospect_automation/clients/deepseek.py` | Chat completions JSON-only |
| `src/prospect_automation/sheets/store.py` | Abrir hoja, cabeceras, leer filas, escribir celdas |
| `src/prospect_automation/sheets/rows.py` | Reglas idempotencia + `--forzar` |
| `src/prospect_automation/services/enrich.py` | Por fila: Tavily → payload → columnas |
| `src/prospect_automation/services/score.py` | Por fila: ICP + contexto → DeepSeek → columnas |
| `src/prospect_automation/util/truncate.py` | Truncar a límites Sheets / resumen |
| `src/prospect_automation/cli.py` | Typer: `enriquecer`, `puntuar`, `todo` |
| `tests/test_enrichment_model.py` | Contrato enriquecimiento |
| `tests/test_scoring_model.py` | Contrato puntuación |
| `tests/test_icp.py` | Carga YAML mínima |
| `tests/test_tavily_client.py` | Cliente Tavily con mock HTTP |
| `tests/test_deepseek_client.py` | Cliente DeepSeek con mock OpenAI |
| `tests/test_truncate.py` | Truncado determinista |
| `tests/test_row_policy.py` | Idempotencia sin Sheets |

---

### Task 1: Arranque del proyecto con `uv`

**Files:**
- Create: `pyproject.toml`
- Create: `src/prospect_automation/__init__.py`

- [ ] **Step 1: Crear `pyproject.toml`**

```toml
[project]
name = "prospect-automation"
version = "0.1.0"
description = "Enriquecimiento Tavily + puntuación DeepSeek desde Google Sheets"
readme = "README.md"
requires-python = ">=3.11"
dependencies = [
  "httpx>=0.27",
  "openai>=1.40",
  "gspread>=6.0",
  "google-auth>=2.29",
  "pydantic>=2.6",
  "pydantic-settings>=2.2",
  "pyyaml>=6.0",
  "typer>=0.12",
]

[project.scripts]
prospect-automation = "prospect_automation.cli:app"

[tool.uv]
dev-dependencies = [
  "pytest>=8.0",
]

[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["src"]
```

- [ ] **Step 2: Crear paquete vacío**

Create `src/prospect_automation/__init__.py` con contenido:

```python
__all__: list[str] = []
```

- [ ] **Step 3: Inicializar entorno**

Run:

```bash
cd /home/leonelperz/repositories/prospect-automation
uv sync
```

Expected: se crea `.venv` y se instalan dependencias sin error.

- [ ] **Step 4: Commit (opcional según política del repo)**

```bash
git add pyproject.toml uv.lock src/prospect_automation/__init__.py
git commit -m "chore: bootstrap prospect-automation package with uv"
```

---

### Task 2: `Settings` y `.env.example`

**Files:**
- Create: `src/prospect_automation/settings.py`
- Create: `.env.example`

- [ ] **Step 1: Test falla — aún no existe `Settings`**

Create `tests/test_settings.py`:

```python
import os

import pytest


@pytest.fixture(autouse=True)
def clear_env(monkeypatch):
    for key in list(os.environ):
        if key.startswith("PROSPECT_") or key in {"GOOGLE_SHEET_ID", "GOOGLE_SHEET_TAB"}:
            monkeypatch.delenv(key, raising=False)


def test_settings_loads_required_fields(monkeypatch):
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
```

Run:

```bash
uv run pytest tests/test_settings.py -q
```

Expected: **FAIL** (import error o `Settings` no definido).

- [ ] **Step 2: Implementar `settings.py`**

Create `src/prospect_automation/settings.py`:

```python
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    google_application_credentials: Path = Field(
        ...,
        validation_alias="GOOGLE_APPLICATION_CREDENTIALS",
    )
    google_sheet_id: str = Field(..., validation_alias="GOOGLE_SHEET_ID")
    google_sheet_tab: str = Field(..., validation_alias="GOOGLE_SHEET_TAB")

    column_linkedin_url: str = Field(
        "linkedin_url",
        validation_alias="COLUMN_LINKEDIN_URL",
    )

    tavily_api_key: str = Field(..., validation_alias="TAVILY_API_KEY")
    deepseek_api_key: str = Field(..., validation_alias="DEEPSEEK_API_KEY")
    deepseek_base_url: str = Field(
        "https://api.deepseek.com",
        validation_alias="DEEPSEEK_BASE_URL",
    )
    deepseek_model: str = Field(
        "deepseek-chat",
        validation_alias="DEEPSEEK_MODEL",
    )

    icp_path: Path = Field(
        Path("config/icp.yaml"),
        validation_alias="ICP_PATH",
    )

    tavily_max_results: int = Field(5, validation_alias="TAVILY_MAX_RESULTS")
    tavily_search_depth: str = Field("basic", validation_alias="TAVILY_SEARCH_DEPTH")
    row_delay_seconds: float = Field(1.0, validation_alias="ROW_DELAY_SECONDS")
    max_http_retries: int = Field(4, validation_alias="MAX_HTTP_RETRIES")

    tavily_resumen_max_chars: int = Field(8000, validation_alias="TAVILY_RESUMEN_MAX_CHARS")
    cell_max_chars: int = Field(49000, validation_alias="CELL_MAX_CHARS")

    deepseek_max_json_retries: int = Field(
        2,
        validation_alias="DEEPSEEK_MAX_JSON_RETRIES",
    )
```

- [ ] **Step 3: Crear `.env.example`**

```env
GOOGLE_APPLICATION_CREDENTIALS=/ruta/al/service-account.json
GOOGLE_SHEET_ID=
GOOGLE_SHEET_TAB=Prospects
COLUMN_LINKEDIN_URL=linkedin_url
TAVILY_API_KEY=
DEEPSEEK_API_KEY=
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-chat
ICP_PATH=config/icp.yaml
ROW_DELAY_SECONDS=1.0
MAX_HTTP_RETRIES=4
TAVILY_MAX_RESULTS=5
TAVILY_SEARCH_DEPTH=basic
TAVILY_RESUMEN_MAX_CHARS=8000
CELL_MAX_CHARS=49000
DEEPSEEK_MAX_JSON_RETRIES=2
```

- [ ] **Step 4: Tests pasan**

Run:

```bash
uv run pytest tests/test_settings.py -q
```

Expected: **PASS**

- [ ] **Step 5: Commit**

```bash
git add src/prospect_automation/settings.py tests/test_settings.py .env.example
git commit -m "feat: add pydantic settings and env example"
```

---

### Task 3: Modelo `EnrichmentPayloadV1` + tests

**Files:**
- Create: `src/prospect_automation/models/enrichment.py`
- Create: `tests/test_enrichment_model.py`

- [ ] **Step 1: Test — JSON mínimo válido**

Create `tests/test_enrichment_model.py`:

```python
from prospect_automation.models.enrichment import EnrichmentPayloadV1


def test_enrichment_payload_roundtrip():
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
```

Run:

```bash
uv run pytest tests/test_enrichment_model.py -q
```

Expected: **FAIL** (módulo inexistente).

- [ ] **Step 2: Implementar modelo**

Create `src/prospect_automation/models/enrichment.py`:

```python
from typing import Literal

from pydantic import BaseModel, Field, HttpUrl


EstadoEnriquecimiento = Literal["ok", "sin_resultados", "error", "omitido"]


class TavilyResultItem(BaseModel):
    title: str | None = None
    url: HttpUrl | str | None = None
    content: str | None = None


class EnrichmentPayloadV1(BaseModel):
    schema_version: Literal["1"] = "1"
    estado: EstadoEnriquecimiento
    query_usada: str
    fuentes: list[str] = Field(default_factory=list)
    resumen: str = ""
    resultados_brutos: list[TavilyResultItem] = Field(default_factory=list)
```

- [ ] **Step 3: Tests pasan**

```bash
uv run pytest tests/test_enrichment_model.py -q
```

Expected: **PASS**

- [ ] **Step 4: Commit**

```bash
git add src/prospect_automation/models/enrichment.py tests/test_enrichment_model.py
git commit -m "feat: add enrichment JSON contract v1"
```

---

### Task 4: Modelo `ScoringPayloadV1` + tests

**Files:**
- Create: `src/prospect_automation/models/scoring.py`
- Create: `tests/test_scoring_model.py`

- [ ] **Step 1: Test — validación de rango y enum**

Create `tests/test_scoring_model.py`:

```python
import pytest
from pydantic import ValidationError

from prospect_automation.models.scoring import ScoringPayloadV1


def test_scoring_valid():
    s = ScoringPayloadV1(
        puntuacion=42,
        etiqueta="medio",
        justificacion_es="Porque sí.",
        senales_positivas_es="CEO en sector X",
        riesgos_o_dudas_es="Poca información pública",
    )
    assert s.puntuacion == 42


def test_scoring_score_out_of_range():
    with pytest.raises(ValidationError):
        ScoringPayloadV1(
            puntuacion=101,
            etiqueta="bajo",
            justificacion_es="x",
            senales_positivas_es="y",
            riesgos_o_dudas_es="z",
        )
```

Run:

```bash
uv run pytest tests/test_scoring_model.py -q
```

Expected: **FAIL**

- [ ] **Step 2: Implementar**

Create `src/prospect_automation/models/scoring.py`:

```python
from typing import Literal

from pydantic import BaseModel, Field


EtiquetaFit = Literal["alto", "medio", "bajo"]


class ScoringPayloadV1(BaseModel):
    schema_version: Literal["1"] = "1"
    puntuacion: int = Field(ge=0, le=100)
    etiqueta: EtiquetaFit
    justificacion_es: str = Field(min_length=3, max_length=4000)
    senales_positivas_es: str = Field(default="", max_length=4000)
    riesgos_o_dudas_es: str = Field(default="", max_length=4000)
```

- [ ] **Step 3: Tests pasan + commit**

```bash
uv run pytest tests/test_scoring_model.py -q
git add src/prospect_automation/models/scoring.py tests/test_scoring_model.py
git commit -m "feat: add scoring JSON contract v1"
```

---

### Task 5: ICP YAML + loader

**Files:**
- Create: `config/icp.yaml`
- Create: `src/prospect_automation/icp.py`
- Create: `tests/test_icp.py`

- [ ] **Step 1: Test de loader**

Create `tests/test_icp.py`:

```python
from pathlib import Path

from prospect_automation.icp import load_icp_prompt_text


def test_load_icp_prompt_text(tmp_path: Path):
    p = tmp_path / "icp.yaml"
    p.write_text(
        """
perfil_ideal:
  - "Decision makers en PyMEs B2B"
senales_positivas:
  - "Web pública menciona expansión"
exclusiones:
  - "Perfiles solo estudiantiles"
instrucciones_ambiguiedad: "Si faltan datos, reduce confianza y dilo."
""".strip(),
        encoding="utf-8",
    )
    text = load_icp_prompt_text(p)
    assert "Decision makers" in text
    assert "Si faltan datos" in text
```

Run: `uv run pytest tests/test_icp.py -q` → **FAIL**

- [ ] **Step 2: YAML por defecto + `icp.py`**

Create `config/icp.yaml` con contenido inicial real (editable por el usuario):

```yaml
perfil_ideal:
  - "Responsables de compra o operaciones en empresas B2B pequeñas y medianas."
senales_positivas:
  - "Menciones públicas de crecimiento, contratación o nuevos productos."
  - "Rol actual alineado con toma de decisiones (director, fundador, head)."
exclusiones:
  - "Cuentas claramente personales, solo estudiantes o reclutadores sin relación con el negocio."
instrucciones_ambiguiedad: >
  Si la evidencia pública es escasa o ambigua, asigna puntuación conservadora,
  etiqueta "bajo" o "medio", y explica en riesgos_o_dudas_es que faltan datos públicos.
```

Create `src/prospect_automation/icp.py`:

```python
from pathlib import Path

import yaml


def load_icp_prompt_text(path: Path) -> str:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("ICP YAML debe ser un objeto en la raíz")

    blocks: list[str] = []
    for key in ("perfil_ideal", "senales_positivas", "exclusiones", "instrucciones_ambiguiedad"):
        value = data.get(key)
        if value is None:
            continue
        if isinstance(value, list):
            joined = "\n".join(f"- {item}" for item in value)
            blocks.append(f"## {key}\n{joined}")
        else:
            blocks.append(f"## {key}\n{value}")
    return "\n\n".join(blocks).strip()
```

- [ ] **Step 3: Tests + commit**

```bash
uv run pytest tests/test_icp.py -q
git add config/icp.yaml src/prospect_automation/icp.py tests/test_icp.py
git commit -m "feat: load ICP yaml into prompt text"
```

---

### Task 6: Utilidad de truncado

**Files:**
- Create: `src/prospect_automation/util/truncate.py`
- Create: `tests/test_truncate.py`

- [ ] **Step 1: Test**

Create `tests/test_truncate.py`:

```python
from prospect_automation.util.truncate import truncate_with_notice


def test_truncate_adds_notice():
    s = "a" * 20
    out = truncate_with_notice(s, max_len=10)
    assert out.endswith("…[truncado]")
    assert len(out) <= 10 + len("…[truncado]")
```

Run: **FAIL**

- [ ] **Step 2: Implementar**

Create `src/prospect_automation/util/truncate.py`:

```python
def truncate_with_notice(text: str, max_len: int) -> str:
    if max_len <= 0:
        return ""
    notice = "…[truncado]"
    if len(text) <= max_len:
        return text
    if max_len <= len(notice):
        return notice[:max_len]
    return text[: max_len - len(notice)] + notice
```

- [ ] **Step 3: PASS + commit**

```bash
uv run pytest tests/test_truncate.py -q
git add src/prospect_automation/util/truncate.py tests/test_truncate.py
git commit -m "feat: add truncation helper for sheet cells"
```

---

### Task 7: Cliente Tavily (HTTP + reintentos)

**Files:**
- Create: `src/prospect_automation/clients/tavily.py`
- Create: `tests/test_tavily_client.py`

- [ ] **Step 1: Test con `httpx.MockTransport`**

Create `tests/test_tavily_client.py`:

```python
import json

import httpx
import pytest

from prospect_automation.clients.tavily import TavilyClient


@pytest.mark.parametrize("status", [500, 429])
def test_tavily_retries_then_ok(status, monkeypatch):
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
        api_key="k",
        http_client=httpx.Client(transport=transport, timeout=2.0),
        max_retries=3,
        backoff_seconds=0.0,
    )
    data = client.search(query="https://linkedin.com/in/foo", max_results=3, search_depth="basic")
    assert data["results"][0]["url"] == "https://a.example"
    assert calls["n"] == 2
```

Run: **FAIL**

- [ ] **Step 2: Implementar `TavilyClient`**

Create `src/prospect_automation/clients/tavily.py`:

```python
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
                    raise httpx.HTTPStatusError("retry", request=resp.request, response=resp)
                resp.raise_for_status()
                return resp.json()
            except (httpx.HTTPError, httpx.HTTPStatusError) as exc:
                last_exc = exc
                if attempt >= self._max_retries - 1:
                    break
                sleep_for = self._backoff_seconds * (2**attempt)
                time.sleep(sleep_for)
        assert last_exc is not None
        raise last_exc
```

- [ ] **Step 3: PASS + commit**

```bash
uv run pytest tests/test_tavily_client.py -q
git add src/prospect_automation/clients/tavily.py tests/test_tavily_client.py
git commit -m "feat: add Tavily search client with retries"
```

---

### Task 8: Cliente DeepSeek (JSON estricto)

**Files:**
- Create: `src/prospect_automation/clients/deepseek.py`
- Create: `tests/test_deepseek_client.py`

- [ ] **Step 1: Test con mock del SDK OpenAI**

Create `tests/test_deepseek_client.py`:

```python
from types import SimpleNamespace

from prospect_automation.clients.deepseek import DeepSeekJsonClient


def test_deepseek_returns_parsed_json(monkeypatch):
    captured: dict = {}

    class FakeCompletions:
        def create(self, **kwargs):
            captured.update(kwargs)
            msg = '{"schema_version":"1","puntuacion":10,"etiqueta":"bajo","justificacion_es":"abc","senales_positivas_es":"","riesgos_o_dudas_es":""}'
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content=msg))]
            )

    class FakeChat:
        completions = FakeCompletions()

    class FakeClient:
        def __init__(self, *args, **kwargs):
            self.chat = FakeChat()

    monkeypatch.setattr("prospect_automation.clients.deepseek.OpenAI", FakeClient)

    c = DeepSeekJsonClient(api_key="k", base_url="https://api.deepseek.com", model="deepseek-chat")
    out = c.complete_json(system="sys", user="usr")
    assert out["puntuacion"] == 10
    assert captured["response_format"] == {"type": "json_object"}
```

Run: **FAIL**

- [ ] **Step 2: Implementar**

Create `src/prospect_automation/clients/deepseek.py`:

```python
from __future__ import annotations

import json
from typing import Any

from openai import OpenAI


class DeepSeekJsonClient:
    def __init__(self, *, api_key: str, base_url: str, model: str) -> None:
        self._client = OpenAI(api_key=api_key, base_url=base_url)
        self._model = model

    def complete_json(self, *, system: str, user: str) -> dict[str, Any]:
        completion = self._client.chat.completions.create(
            model=self._model,
            temperature=0.2,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        )
        content = completion.choices[0].message.content or ""
        return json.loads(content)
```

- [ ] **Step 3: PASS + commit**

```bash
uv run pytest tests/test_deepseek_client.py -q
git add src/prospect_automation/clients/deepseek.py tests/test_deepseek_client.py
git commit -m "feat: add DeepSeek JSON chat client"
```

---

### Task 9: Política de filas (idempotencia)

**Files:**
- Create: `src/prospect_automation/sheets/rows.py`
- Create: `tests/test_row_policy.py`

- [ ] **Step 1: Tests**

Create `tests/test_row_policy.py`:

```python
from prospect_automation.sheets.rows import should_enrich_row, should_score_row


def test_skip_enrich_when_ok_without_forzar():
    row = {"tavily_estado": "ok", "enriquecimiento_json": '{"schema_version":"1"}'}
    assert should_enrich_row(row, forzar=False) is False


def test_enrich_when_forzar():
    row = {"tavily_estado": "ok", "enriquecimiento_json": "{}"}
    assert should_enrich_row(row, forzar=True) is True


def test_skip_score_when_json_and_timestamp_without_forzar():
    row = {"puntuacion_json": '{"schema_version":"1"}', "puntuado_en": "2026-05-15T00:00:00Z"}
    assert should_score_row(row, forzar=False) is False


def test_score_when_missing_json():
    row = {"puntuado_en": "2026-05-15T00:00:00Z"}
    assert should_score_row(row, forzar=False) is True
```

Run: **FAIL**

- [ ] **Step 2: Implementar**

Create `src/prospect_automation/sheets/rows.py`:

```python
from __future__ import annotations

from typing import Mapping


def should_enrich_row(row: Mapping[str, str], *, forzar: bool) -> bool:
    if forzar:
        return True
    estado = (row.get("tavily_estado") or "").strip()
    payload = (row.get("enriquecimiento_json") or "").strip()
    if estado == "ok" and payload:
        return False
    return True


def should_score_row(row: Mapping[str, str], *, forzar: bool) -> bool:
    if forzar:
        return True
    payload = (row.get("puntuacion_json") or "").strip()
    stamp = (row.get("puntuado_en") or "").strip()
    if payload and stamp:
        return False
    return True
```

- [ ] **Step 3: PASS + commit**

```bash
uv run pytest tests/test_row_policy.py -q
git add src/prospect_automation/sheets/rows.py tests/test_row_policy.py
git commit -m "feat: add sheet row skip policy"
```

---

### Task 10: Adaptador Google Sheets (`gspread`)

**Files:**
- Create: `src/prospect_automation/sheets/store.py`
- Create: `tests/test_sheet_store_unit.py`

- [ ] **Step 1: Test unitario con `unittest.mock`**

Create `tests/test_sheet_store_unit.py`:

```python
from unittest.mock import MagicMock, patch

from prospect_automation.sheets.store import SheetStore


@patch("prospect_automation.sheets.store.gspread.authorize")
def test_read_rows_builds_dicts(mock_authorize):
    ws = MagicMock()
    ws.get_all_values.return_value = [
        ["linkedin_url", "tavily_estado"],
        ["https://linkedin.com/in/a", ""],
    ]
    gc = MagicMock()
    gc.open_by_key.return_value.worksheet.return_value = ws
    mock_authorize.return_value = gc

    store = SheetStore(credentials_path="/tmp/x.json", sheet_id="id", tab="Prospects")
    rows = store.read_data_rows()
    assert rows == [{"row_index": 2, "linkedin_url": "https://linkedin.com/in/a", "tavily_estado": ""}]
```

Run: **FAIL**

- [ ] **Step 2: Implementar `SheetStore`**

Create `src/prospect_automation/sheets/store.py`:

```python
from __future__ import annotations

from pathlib import Path
from typing import Any

import gspread
from google.oauth2.service_account import Credentials


class SheetStore:
    def __init__(self, *, credentials_path: Path, sheet_id: str, tab: str) -> None:
        scopes = [
            "https://www.googleapis.com/auth/spreadsheets",
            "https://www.googleapis.com/auth/drive",
        ]
        creds = Credentials.from_service_account_file(str(credentials_path), scopes=scopes)
        self._gc = gspread.authorize(creds)
        self._ws = self._gc.open_by_key(sheet_id).worksheet(tab)

    def ensure_headers(self, required: list[str]) -> None:
        values = self._ws.row_values(1)
        existing = [h.strip() for h in values]
        missing = [h for h in required if h not in existing]
        if not missing:
            return
        next_col = len(existing) + 1
        for i, header in enumerate(missing):
            self._ws.update_cell(1, next_col + i, header)

    def header_index_map(self) -> dict[str, int]:
        headers = self._ws.row_values(1)
        return {h.strip(): idx + 1 for idx, h in enumerate(headers) if h.strip()}

    def read_data_rows(self) -> list[dict[str, Any]]:
        all_values = self._ws.get_all_values()
        if not all_values:
            return []
        headers = [h.strip() for h in all_values[0]]
        rows: list[dict[str, Any]] = []
        for offset, cells in enumerate(all_values[1:], start=2):
            row_dict = {headers[i]: cells[i] if i < len(cells) else "" for i in range(len(headers))}
            row_dict["row_index"] = offset
            rows.append(row_dict)
        return rows

    def update_cells(self, row_index: int, updates: dict[str, str]) -> None:
        col_map = self.header_index_map()
        batch: list[dict[str, Any]] = []
        for header, value in updates.items():
            col = col_map.get(header)
            if col is None:
                raise KeyError(f"Columna no encontrada en la hoja: {header}")
            batch.append({"range": gspread.utils.rowcol_to_a1(row_index, col), "values": [[value]]})
        if batch:
            self._ws.batch_update(batch, value_input_option="RAW")
```

- [ ] **Step 3: PASS + commit**

```bash
uv run pytest tests/test_sheet_store_unit.py -q
git add src/prospect_automation/sheets/store.py tests/test_sheet_store_unit.py
git commit -m "feat: add gspread sheet store"
```

---

### Task 11: Servicio `enrich`

**Files:**
- Create: `src/prospect_automation/services/enrich.py`
- Create: `tests/test_enrich_service.py`

Cabeceras que `ensure_headers` debe garantizar antes de escribir (nombres fijos alineados al spec):

`linkedin_url` (entrada), `tavily_estado`, `tavily_fuentes`, `tavily_resumen`, `enriquecimiento_json`, `enriquecido_en`, `ultimo_error`

- [ ] **Step 1: Test de construcción de `EnrichmentPayloadV1` desde respuesta Tavily fake**

Create `tests/test_enrich_service.py`:

```python
from prospect_automation.services.enrich import build_enrichment_payload


def test_build_enrichment_payload_ok():
    tavily = {
        "answer": "Resumen",
        "results": [{"title": "T", "url": "https://u.test", "content": "C"}],
    }
    payload = build_enrichment_payload(query="https://linkedin.com/in/x", tavily=tavily)
    assert payload.estado == "ok"
    assert "https://u.test" in payload.fuentes
    assert payload.resumen
```

Run: **FAIL**

- [ ] **Step 2: Implementar `build_enrichment_payload` + `enrich_row`**

Create `src/prospect_automation/services/enrich.py` (implementación mínima: mapear `results` a `TavilyResultItem`, `answer` + contenidos concatenados al `resumen`, estado `sin_resultados` si no hay `results`, truncado usando `truncate_with_notice` con límite proveniente de `Settings` inyectado).

Firma sugerida:

```python
def build_enrichment_payload(*, query: str, tavily: dict, resumen_max_chars: int) -> EnrichmentPayloadV1: ...
```

- [ ] **Step 3: Tests PASS + commit**

```bash
uv run pytest tests/test_enrich_service.py -q
git add src/prospect_automation/services/enrich.py tests/test_enrich_service.py
git commit -m "feat: map Tavily response to enrichment payload"
```

---

### Task 12: Servicio `score`

**Files:**
- Create: `src/prospect_automation/services/score.py`
- Create: `tests/test_score_prompt.py`

- [ ] **Step 1: Test del ensamblado del prompt (sin API)**

Create `tests/test_score_prompt.py`:

```python
from prospect_automation.services.score import build_scoring_user_message


def test_build_scoring_user_message_contains_url_and_context():
    msg = build_scoring_user_message(
        linkedin_url="https://linkedin.com/in/x",
        resumen="abc",
        enriquecimiento_json='{"schema_version":"1","estado":"ok"}',
    )
    assert "https://linkedin.com/in/x" in msg
    assert "abc" in msg
```

Run: **FAIL**

- [ ] **Step 2: Implementar `build_scoring_user_message` + `build_scoring_system_prompt`**

`build_scoring_system_prompt(icp_text: str) -> str` debe exigir:

- Salida **solo JSON** compatible con `ScoringPayloadV1`.
- Idioma español en campos `*_es`.
- Si el contexto es pobre, reflejarlo en `riesgos_o_dudas_es` y puntuación conservadora.

- [ ] **Step 3: Integración manual documentada en README corto (ver Task 14)**

Commit:

```bash
git add src/prospect_automation/services/score.py tests/test_score_prompt.py
git commit -m "feat: add scoring prompt builders"
```

---

### Task 13: CLI Typer (`enriquecer`, `puntuar`, `todo`)

**Files:**
- Create: `src/prospect_automation/cli.py`
- Modify: `pyproject.toml` (ya apunta a `cli:app`; verificar)

- [ ] **Step 1: Test de CLI con `typer.testing.CliRunner` (mock de servicios)**

Create `tests/test_cli_smoke.py`:

```python
from typer.testing import CliRunner

from prospect_automation.cli import app


def test_cli_help():
    runner = CliRunner()
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "enriquecer" in result.stdout
```

Run: **FAIL**

- [ ] **Step 2: Implementar `cli.py`**

Esqueleto mínimo requerido:

```python
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import typer
from prospect_automation.clients.deepseek import DeepSeekJsonClient
from prospect_automation.clients.tavily import TavilyClient
from prospect_automation.icp import load_icp_prompt_text
from prospect_automation.models.scoring import ScoringPayloadV1
from prospect_automation.services.enrich import build_enrichment_payload
from prospect_automation.services.score import build_scoring_system_prompt, build_scoring_user_message
from prospect_automation.settings import Settings
from prospect_automation.sheets.rows import should_enrich_row, should_score_row
from prospect_automation.sheets.store import SheetStore
from prospect_automation.util.truncate import truncate_with_notice

app = typer.Typer(no_args_is_help=True)


def _iso_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


@app.command()
def enriquecer(forzar: bool = typer.Option(False, "--forzar", help="Reprocesa aunque exista enriquecimiento")) -> None:
    settings = Settings()
    store = SheetStore(
        credentials_path=settings.google_application_credentials,
        sheet_id=settings.google_sheet_id,
        tab=settings.google_sheet_tab,
    )
    headers = [
        settings.column_linkedin_url,
        "tavily_estado",
        "tavily_fuentes",
        "tavily_resumen",
        "enriquecimiento_json",
        "enriquecido_en",
        "ultimo_error",
        "puntuacion",
        "etiqueta",
        "justificacion_es",
        "senales_positivas_es",
        "riesgos_o_dudas_es",
        "puntuacion_json",
        "puntuado_en",
    ]
    store.ensure_headers(headers)

    tavily = TavilyClient(settings.tavily_api_key, max_retries=settings.max_http_retries)
    try:
        for row in store.read_data_rows():
            if not should_enrich_row(row, forzar=forzar):
                continue
            url = (row.get(settings.column_linkedin_url) or "").strip()
            idx = int(row["row_index"])
            if not url:
                store.update_cells(
                    idx,
                    {
                        "tavily_estado": "omitido",
                        "ultimo_error": "URL vacía",
                    },
                )
                continue
            try:
                raw = tavily.search(
                    query=url,
                    max_results=settings.tavily_max_results,
                    search_depth=settings.tavily_search_depth,
                )
                payload = build_enrichment_payload(
                    query=url,
                    tavily=raw,
                    resumen_max_chars=settings.tavily_resumen_max_chars,
                )
                fuentes = ";".join(payload.fuentes)
                resumen = truncate_with_notice(payload.resumen, settings.tavily_resumen_max_chars)
                json_str = json.dumps(payload.model_dump(mode="json"), ensure_ascii=False)
                json_cell = truncate_with_notice(json_str, settings.cell_max_chars)
                store.update_cells(
                    idx,
                    {
                        "tavily_estado": payload.estado,
                        "tavily_fuentes": truncate_with_notice(fuentes, settings.cell_max_chars),
                        "tavily_resumen": resumen,
                        "enriquecimiento_json": json_cell,
                        "enriquecido_en": _iso_now(),
                        "ultimo_error": "",
                    },
                )
            except Exception as exc:  # noqa: BLE001 - CLI MVP: registrar y seguir
                store.update_cells(
                    idx,
                    {
                        "tavily_estado": "error",
                        "ultimo_error": str(exc)[:500],
                    },
                )
            time.sleep(settings.row_delay_seconds)
    finally:
        tavily.close()


@app.command()
def puntuar(forzar: bool = typer.Option(False, "--forzar", help="Reprocesa aunque exista puntuación")) -> None:
    settings = Settings()
    store = SheetStore(
        credentials_path=settings.google_application_credentials,
        sheet_id=settings.google_sheet_id,
        tab=settings.google_sheet_tab,
    )
    icp_text = load_icp_prompt_text(settings.icp_path)
    system = build_scoring_system_prompt(icp_text)
    llm = DeepSeekJsonClient(
        api_key=settings.deepseek_api_key,
        base_url=settings.deepseek_base_url,
        model=settings.deepseek_model,
    )

    for row in store.read_data_rows():
        if not should_score_row(row, forzar=forzar):
            continue
        url = (row.get(settings.column_linkedin_url) or "").strip()
        idx = int(row["row_index"])
        if not url:
            store.update_cells(idx, {"ultimo_error": "URL vacía para puntuación"})
            continue
        user = build_scoring_user_message(
            linkedin_url=url,
            resumen=row.get("tavily_resumen") or "",
            enriquecimiento_json=row.get("enriquecimiento_json") or "",
        )
        last_error = ""
        data = None
        for attempt in range(settings.deepseek_max_json_retries + 1):
            try:
                data = llm.complete_json(system=system, user=user)
                model = ScoringPayloadV1.model_validate(data)
                break
            except Exception as exc:  # noqa: BLE001
                last_error = str(exc)
                user = user + "\n\nDevuelve SOLO JSON válido para el esquema solicitado."
        if data is None:
            store.update_cells(idx, {"ultimo_error": last_error[:500]})
            continue
        model = ScoringPayloadV1.model_validate(data)
        json_cell = truncate_with_notice(
            json.dumps(model.model_dump(mode="json"), ensure_ascii=False),
            settings.cell_max_chars,
        )
        store.update_cells(
            idx,
            {
                "puntuacion": str(model.puntuacion),
                "etiqueta": model.etiqueta,
                "justificacion_es": model.justificacion_es,
                "senales_positivas_es": model.senales_positivas_es,
                "riesgos_o_dudas_es": model.riesgos_o_dudas_es,
                "puntuacion_json": json_cell,
                "puntuado_en": _iso_now(),
                "ultimo_error": "",
            },
        )
        time.sleep(settings.row_delay_seconds)


@app.command()
def todo(forzar: bool = typer.Option(False, "--forzar")) -> None:
    enriquecer(forzar=forzar)
    puntuar(forzar=forzar)
```

> Nota: `enriquecer`/`puntuar` arriba están como funciones Typer; si `todo` las llama directamente, Typer puede requerir refactor a funciones internas `_enriquecer_impl(settings, ...)` para evitar doble parseo. En implementación real, extraer funciones puras `run_enrich(settings, forzar)` y `run_score(...)` invocadas desde comandos y desde `todo`.

- [ ] **Step 3: Ajustar tests + `uv run prospect-automation --help`**

```bash
uv run pytest tests/test_cli_smoke.py -q
uv run prospect-automation --help
```

Expected: help muestra comandos.

- [ ] **Step 4: Commit**

```bash
git add src/prospect_automation/cli.py tests/test_cli_smoke.py
git commit -m "feat: add typer CLI for enrich, score, and full run"
```

---

### Task 14: README mínimo + verificación manual

**Files:**
- Create: `README.md`

- [ ] **Step 1: README con pasos exactos**

Incluir:

1. `uv sync`
2. Copiar `.env.example` → `.env` y rellenar.
3. Crear proyecto Google Cloud, habilitar Sheets API, descargar JSON de cuenta de servicio, compartir la hoja con el email de la cuenta.
4. Primera fila de la hoja con cabecera `linkedin_url` (o la configurada).
5. Comandos:

```bash
uv run prospect-automation enriquecer
uv run prospect-automation puntuar
uv run prospect-automation todo
```

- [ ] **Step 2: Verificación manual (humano)**

Con hoja de 2–3 URLs reales, ejecutar `enriquecer` y comprobar columnas; luego `puntuar` y validar JSON en `puntuacion_json`.

- [ ] **Step 3: Commit README**

```bash
git add README.md
git commit -m "docs: add setup and usage instructions"
```

---

## Self-review (plan vs spec)

1. **Cobertura del spec:** Fases CLI, idempotencia, columnas, YAML ICP, Tavily+DeepSeek+Sheets, truncado, errores por fila, español en salida del modelo, `uv`, reintentos HTTP y pausa entre filas — cubiertos en tareas 1–14. **Gap resuelto en texto:** refactor explícito `run_enrich` / `run_score` para que `todo` no dependa de invocar comandos Typer entre sí (marcado en nota de Task 13).
2. **Placeholders:** Ningún `TBD`; la única pieza a completar en código real es el cuerpo exacto de `build_enrichment_payload` (Task 11 step 2), que debe implementarse de forma determinista según los tests del mismo task.
3. **Consistencia de nombres:** Cabeceras de columnas coinciden con el diseño (`tavily_*`, `enriquecimiento_json`, `puntuacion_json`, timestamps, `ultimo_error`).

---

**Plan completo guardado en** `docs/superpowers/plans/2026-05-15-prospect-automation.md`.

**Dos opciones de ejecución:**

1. **Subagent-Driven (recomendado):** un subagente fresco por task, revisión entre tasks, iteración rápida (skill `superpowers:subagent-driven-development`).
2. **Inline Execution:** ejecutar tasks en esta sesión con checkpoints (skill `superpowers:executing-plans`).

**¿Cuál prefieres?** Si quieres que **implemente yo aquí el código** sin subagentes, di **“inline”** o **“implementa”** y empiezo por Task 1.
