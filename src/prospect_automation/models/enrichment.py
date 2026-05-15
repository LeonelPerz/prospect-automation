from typing import Literal

from pydantic import BaseModel, Field


EstadoEnriquecimiento = Literal["ok", "sin_resultados", "error", "omitido"]


class TavilyResultItem(BaseModel):
    title: str | None = None
    url: str | None = None
    content: str | None = None


class EnrichmentPayloadV1(BaseModel):
    schema_version: Literal["1"] = "1"
    estado: EstadoEnriquecimiento
    query_usada: str
    fuentes: list[str] = Field(default_factory=list)
    resumen: str = ""
    resultados_brutos: list[TavilyResultItem] = Field(default_factory=list)
