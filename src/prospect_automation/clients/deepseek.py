from __future__ import annotations

import json
from typing import Any

from openai import OpenAI


class DeepSeekJsonClient:
    def __init__(self, *, api_key: str, base_url: str, model: str) -> None:
        self._client = OpenAI(api_key=api_key, base_url=base_url)
        self._model = model

    def complete_json(self, *, system: str, user: str) -> dict[str, Any]:
        completion = self._client.chat.completions.create(
            model=self._model,
            temperature=0.2,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        )
        content = completion.choices[0].message.content or ""
        return json.loads(content)
