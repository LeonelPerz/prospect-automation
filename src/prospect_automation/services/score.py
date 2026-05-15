from __future__ import annotations


def build_scoring_user_message(
    *,
    linkedin_url: str,
    resumen: str,
    enriquecimiento_json: str,
) -> str:
    return (
        f"URL del perfil (LinkedIn): {linkedin_url}\n\n"
        f"Resumen público agregado:\n{resumen}\n\n"
        f"JSON de enriquecimiento (puede estar truncado):\n{enriquecimiento_json}\n"
    )


def build_scoring_system_prompt(icp_text: str) -> str:
    return f"""Eres un analista B2B. Evalúa si la persona podría ser un buen prospecto según el ICP.

## ICP
{icp_text}

## Formato de salida
Devuelve EXCLUSIVAMENTE un objeto JSON con estas claves exactas:
- "schema_version": "1"
- "puntuacion": entero de 0 a 100 (usa valores conservadores si hay poca evidencia pública)
- "etiqueta": exactamente uno de: "alto", "medio", "bajo"
- "justificacion_es": texto breve en español (mínimo 3 caracteres)
- "senales_positivas_es": texto en español (puede ser cadena vacía)
- "riesgos_o_dudas_es": texto en español (si faltan datos públicos, dilo aquí)

No incluyas markdown, comentarios ni texto fuera del JSON."""
