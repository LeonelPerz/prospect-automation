# prospect-automation

CLI en Python para enriquecer filas de Google Sheets con **Tavily** y puntuar prospectos con **DeepSeek**, según el diseño en `docs/superpowers/specs/2026-05-15-prospect-automation-design.md`.

## Requisitos

- Python 3.11+
- [uv](https://docs.astral.sh/uv/)

## Instalación

```bash
uv sync --group dev
```

Copia `.env.example` a `.env` y completa las variables (sin commitear secretos).

## Google Cloud / Sheets

1. Crea un proyecto en Google Cloud, habilita **Google Sheets API** (y acceso a Drive si hace falta para abrir la hoja por ID).
2. Crea una **cuenta de servicio**, descarga el JSON de clave.
3. Comparte tu hoja de cálculo con el **email** de la cuenta de servicio (`…@…gserviceaccount.com`) con permiso de **Editor**.
4. La primera fila debe contener cabeceras; al menos la columna configurada en `COLUMN_LINKEDIN_URL` (por defecto `linkedin_url`).

## Uso

```bash
uv run prospect-automation enriquecer
uv run prospect-automation puntuar
uv run prospect-automation todo
```

**Logs:** por defecto verás mensajes `INFO` en stderr (conexión, cada fila, resumen final). Para más detalle (`DEBUG`), pon **`--verbose` / `-v` antes del subcomando**:

```bash
uv run prospect-automation -v todo
```

Opciones:

- `--forzar`: vuelve a ejecutar aunque ya existan datos de enriquecimiento o puntuación.

## Tests

```bash
uv run pytest -q
```

## ICP

Edita `config/icp.yaml` para afinar el perfil ideal sin cambiar código.
