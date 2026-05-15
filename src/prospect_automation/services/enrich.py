from __future__ import annotations

from typing import Any, Literal

from prospect_automation.models.enrichment import EnrichmentPayloadV1, TavilyResultItem

EstadoEnriquecimiento = Literal["ok", "sin_resultados", "error", "omitido"]


def build_enrichment_payload(
    *,
    query: str,
    tavily: dict[str, Any],
    resumen_max_chars: int,
) -> EnrichmentPayloadV1:
    results_raw = tavily.get("results") or []
    if not isinstance(results_raw, list):
        results_raw = []

    items: list[TavilyResultItem] = []
    fuentes: list[str] = []
    for r in results_raw:
        if not isinstance(r, dict):
            continue
        url = r.get("url")
        url_s = str(url).strip() if url else None
        title = r.get("title")
        title_s = str(title) if title is not None else None
        content = r.get("content")
        content_s = str(content) if content is not None else None
        items.append(TavilyResultItem(title=title_s, url=url_s, content=content_s))
        if url_s:
            fuentes.append(url_s)

    answer = str(tavily.get("answer") or "").strip()

    parts: list[str] = []
    if answer:
        parts.append(answer)
    for it in items:
        if it.content:
            parts.append(it.content.strip())
    resumen = "\n\n".join(p for p in parts if p).strip()

    if not results_raw and not answer:
        estado: EstadoEnriquecimiento = "sin_resultados"
    elif not fuentes and not answer:
        estado = "sin_resultados"
    else:
        estado = "ok"

    if len(resumen) > resumen_max_chars:
        resumen = resumen[:resumen_max_chars]

    return EnrichmentPayloadV1(
        estado=estado,
        query_usada=query,
        fuentes=fuentes,
        resumen=resumen,
        resultados_brutos=items,
    )
