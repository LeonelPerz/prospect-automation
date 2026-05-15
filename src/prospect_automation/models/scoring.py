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
