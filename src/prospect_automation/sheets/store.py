from __future__ import annotations

from pathlib import Path
from typing import Any

import gspread
from google.oauth2.service_account import Credentials
from gspread.utils import rowcol_to_a1


class SheetStore:
    def __init__(self, *, credentials_path: Path, sheet_id: str, tab: str) -> None:
        scopes = [
            "https://www.googleapis.com/auth/spreadsheets",
            "https://www.googleapis.com/auth/drive",
        ]
        creds = Credentials.from_service_account_file(str(credentials_path), scopes=scopes)
        self._gc = gspread.authorize(creds)
        self._ws = self._gc.open_by_key(sheet_id).worksheet(tab)

    def ensure_headers(self, required: list[str]) -> None:
        values = self._ws.row_values(1)
        existing = [h.strip() for h in values]
        missing = [h for h in required if h not in existing]
        if not missing:
            return
        next_col = len(existing) + 1
        for i, header in enumerate(missing):
            self._ws.update_cell(1, next_col + i, header)

    def header_index_map(self) -> dict[str, int]:
        headers = self._ws.row_values(1)
        return {h.strip(): idx + 1 for idx, h in enumerate(headers) if h.strip()}

    def read_data_rows(self) -> list[dict[str, Any]]:
        all_values = self._ws.get_all_values()
        if not all_values:
            return []
        headers = [h.strip() for h in all_values[0]]
        rows: list[dict[str, Any]] = []
        for offset, cells in enumerate(all_values[1:], start=2):
            row_dict: dict[str, Any] = {}
            for i, header in enumerate(headers):
                if not header:
                    continue
                row_dict[header] = cells[i] if i < len(cells) else ""
            row_dict["row_index"] = offset
            rows.append(row_dict)
        return rows

    def update_cells(self, row_index: int, updates: dict[str, str]) -> None:
        col_map = self.header_index_map()
        batch: list[dict[str, Any]] = []
        for header, value in updates.items():
            col = col_map.get(header)
            if col is None:
                raise KeyError(f"Columna no encontrada en la hoja: {header}")
            batch.append({"range": rowcol_to_a1(row_index, col), "values": [[value]]})
        if batch:
            self._ws.batch_update(batch, value_input_option="RAW")
