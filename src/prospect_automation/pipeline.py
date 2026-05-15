from __future__ import annotations

import json
import logging
import time
from datetime import datetime, timezone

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

log = logging.getLogger(__name__)


def _iso_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _all_headers(settings: Settings) -> list[str]:
    return [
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


def run_enrich(settings: Settings, *, forzar: bool) -> None:
    log.info(
        "Inicio enriquecimiento | hoja=%s pestaña=%s columna_url=%s forzar=%s",
        settings.google_sheet_id,
        settings.google_sheet_tab,
        settings.column_linkedin_url,
        forzar,
    )
    log.debug(
        "Credenciales=%s icp=%s tavily_max=%s depth=%s",
        settings.google_application_credentials,
        settings.icp_path,
        settings.tavily_max_results,
        settings.tavily_search_depth,
    )

    store = SheetStore(
        credentials_path=settings.google_application_credentials,
        sheet_id=settings.google_sheet_id,
        tab=settings.google_sheet_tab,
    )
    log.info("Conectado a Google Sheets; comprobando cabeceras…")
    store.ensure_headers(_all_headers(settings))
    log.info("Cabeceras listas.")

    rows = store.read_data_rows()
    log.info("Filas de datos leídas: %d (sin contar la fila de cabecera)", len(rows))

    tavily = TavilyClient(
        settings.tavily_api_key,
        max_retries=settings.max_http_retries,
        backoff_seconds=1.0,
    )
    processed = 0
    skipped = 0
    empty_url = 0
    errors = 0
    try:
        for row in rows:
            idx = int(row["row_index"])
            if not should_enrich_row(row, forzar=forzar):
                skipped += 1
                log.debug(
                    "Fila %s: omitida (ya hay enriquecimiento válido o forzar=false)",
                    idx,
                )
                continue
            url = str(row.get(settings.column_linkedin_url) or "").strip()
            if not url:
                empty_url += 1
                log.warning("Fila %s: URL vacía; se marca como omitido.", idx)
                store.update_cells(
                    idx,
                    {
                        "tavily_estado": "omitido",
                        "ultimo_error": "URL vacía",
                    },
                )
                continue
            log.info("Fila %s: Tavily búsqueda para %s", idx, url)
            try:
                raw = tavily.search(
                    query=url,
                    max_results=settings.tavily_max_results,
                    search_depth=settings.tavily_search_depth,
                )
                n_results = len(raw.get("results") or [])
                log.debug(
                    "Fila %s: respuesta Tavily (resultados=%s, tiene_answer=%s)",
                    idx,
                    n_results,
                    bool(raw.get("answer")),
                )
                payload = build_enrichment_payload(
                    query=url,
                    tavily=raw,
                    resumen_max_chars=settings.tavily_resumen_max_chars,
                )
                fuentes = ";".join(payload.fuentes)
                resumen = truncate_with_notice(
                    payload.resumen,
                    settings.tavily_resumen_max_chars,
                )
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
                processed += 1
                log.info(
                    "Fila %s: OK | estado=%s fuentes=%d resumen_chars=%d",
                    idx,
                    payload.estado,
                    len(payload.fuentes),
                    len(resumen),
                )
            except Exception as exc:  # noqa: BLE001
                errors += 1
                log.exception("Fila %s: error en Tavily/enriquecimiento: %s", idx, exc)
                store.update_cells(
                    idx,
                    {
                        "tavily_estado": "error",
                        "ultimo_error": str(exc)[:500],
                    },
                )
            log.debug(
                "Esperando %.2fs antes de la siguiente fila (ROW_DELAY_SECONDS)",
                settings.row_delay_seconds,
            )
            time.sleep(settings.row_delay_seconds)
    finally:
        tavily.close()

    log.info(
        "Fin enriquecimiento | procesadas=%d saltadas_idempotencia=%d url_vacía=%d errores=%d",
        processed,
        skipped,
        empty_url,
        errors,
    )


def run_score(settings: Settings, *, forzar: bool) -> None:
    log.info(
        "Inicio puntuación | hoja=%s pestaña=%s forzar=%s modelo=%s",
        settings.google_sheet_id,
        settings.google_sheet_tab,
        forzar,
        settings.deepseek_model,
    )
    log.debug("ICP desde %s | base_url=%s", settings.icp_path, settings.deepseek_base_url)

    store = SheetStore(
        credentials_path=settings.google_application_credentials,
        sheet_id=settings.google_sheet_id,
        tab=settings.google_sheet_tab,
    )
    log.info("Conectado a Google Sheets; comprobando cabeceras…")
    store.ensure_headers(_all_headers(settings))

    icp_text = load_icp_prompt_text(settings.icp_path)
    log.info("ICP cargado (%d caracteres de texto para el prompt).", len(icp_text))
    system = build_scoring_system_prompt(icp_text)
    llm = DeepSeekJsonClient(
        api_key=settings.deepseek_api_key,
        base_url=settings.deepseek_base_url,
        model=settings.deepseek_model,
    )

    rows = store.read_data_rows()
    log.info("Filas de datos leídas: %d", len(rows))

    processed = 0
    skipped = 0
    empty_url = 0
    llm_errors = 0

    for row in rows:
        idx = int(row["row_index"])
        if not should_score_row(row, forzar=forzar):
            skipped += 1
            log.debug(
                "Fila %s: omitida (ya hay puntuación y forzar=false)",
                idx,
            )
            continue
        url = str(row.get(settings.column_linkedin_url) or "").strip()
        if not url:
            empty_url += 1
            log.warning("Fila %s: URL vacía; no se puede puntuar.", idx)
            store.update_cells(idx, {"ultimo_error": "URL vacía para puntuación"})
            continue

        log.info("Fila %s: llamada a DeepSeek para %s", idx, url)
        user_msg = build_scoring_user_message(
            linkedin_url=url,
            resumen=str(row.get("tavily_resumen") or ""),
            enriquecimiento_json=str(row.get("enriquecimiento_json") or ""),
        )

        last_error = ""
        model: ScoringPayloadV1 | None = None
        user = user_msg
        for attempt in range(settings.deepseek_max_json_retries + 1):
            try:
                log.debug("Fila %s: intento LLM %d/%d", idx, attempt + 1, settings.deepseek_max_json_retries + 1)
                data = llm.complete_json(system=system, user=user)
                model = ScoringPayloadV1.model_validate(data)
                break
            except Exception as exc:  # noqa: BLE001
                last_error = str(exc)
                log.warning("Fila %s: respuesta no válida (intento %d): %s", idx, attempt + 1, exc)
                user = user_msg + "\n\nDevuelve SOLO JSON válido para el esquema solicitado."

        if model is None:
            llm_errors += 1
            log.error("Fila %s: se agotaron reintentos LLM. Último error: %s", idx, last_error[:200])
            store.update_cells(idx, {"ultimo_error": last_error[:500]})
            continue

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
        processed += 1
        log.info(
            "Fila %s: OK | puntuación=%s etiqueta=%s",
            idx,
            model.puntuacion,
            model.etiqueta,
        )
        time.sleep(settings.row_delay_seconds)

    log.info(
        "Fin puntuación | procesadas=%d saltadas_idempotencia=%d url_vacía=%d errores_llm=%d",
        processed,
        skipped,
        empty_url,
        llm_errors,
    )
