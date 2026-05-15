from pathlib import Path

from prospect_automation.icp import load_icp_prompt_text


def test_load_icp_prompt_text(tmp_path: Path) -> None:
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
