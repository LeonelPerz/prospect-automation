from pathlib import Path
from unittest.mock import MagicMock, patch

from prospect_automation.sheets.store import SheetStore


@patch("prospect_automation.sheets.store.Credentials.from_service_account_file", return_value=MagicMock())
@patch("prospect_automation.sheets.store.gspread.authorize")
def test_read_rows_builds_dicts(mock_authorize: MagicMock, _mock_creds: MagicMock) -> None:
    ws = MagicMock()
    ws.get_all_values.return_value = [
        ["linkedin_url", "tavily_estado"],
        ["https://linkedin.com/in/a", ""],
    ]
    gc = MagicMock()
    gc.open_by_key.return_value.worksheet.return_value = ws
    mock_authorize.return_value = gc

    store = SheetStore(credentials_path=Path("/tmp/x.json"), sheet_id="id", tab="Prospects")
    rows = store.read_data_rows()
    assert rows == [{"row_index": 2, "linkedin_url": "https://linkedin.com/in/a", "tavily_estado": ""}]
