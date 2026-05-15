import pytest
from pydantic import ValidationError

from prospect_automation.models.scoring import ScoringPayloadV1


def test_scoring_valid() -> None:
    s = ScoringPayloadV1(
        puntuacion=42,
        etiqueta="medio",
        justificacion_es="Porque sí.",
        senales_positivas_es="CEO en sector X",
        riesgos_o_dudas_es="Poca información pública",
    )
    assert s.puntuacion == 42


def test_scoring_score_out_of_range() -> None:
    with pytest.raises(ValidationError):
        ScoringPayloadV1(
            puntuacion=101,
            etiqueta="bajo",
            justificacion_es="xxx",
            senales_positivas_es="y",
            riesgos_o_dudas_es="z",
        )
