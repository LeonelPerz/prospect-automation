from __future__ import annotations

from typing import Any, Mapping


def should_enrich_row(row: Mapping[str, Any], *, forzar: bool) -> bool:
    if forzar:
        return True
    estado = str(row.get("tavily_estado") or "").strip()
    payload = str(row.get("enriquecimiento_json") or "").strip()
    if estado == "ok" and payload:
        return False
    return True


def should_score_row(row: Mapping[str, Any], *, forzar: bool) -> bool:
    if forzar:
        return True
    payload = str(row.get("puntuacion_json") or "").strip()
    stamp = str(row.get("puntuado_en") or "").strip()
    if payload and stamp:
        return False
    return True
