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
