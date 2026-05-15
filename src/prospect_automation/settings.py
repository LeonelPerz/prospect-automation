from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    google_application_credentials: Path = Field(
        ...,
        validation_alias="GOOGLE_APPLICATION_CREDENTIALS",
    )
    google_sheet_id: str = Field(..., validation_alias="GOOGLE_SHEET_ID")
    google_sheet_tab: str = Field(..., validation_alias="GOOGLE_SHEET_TAB")

    column_linkedin_url: str = Field(
        "linkedin_url",
        validation_alias="COLUMN_LINKEDIN_URL",
    )

    tavily_api_key: str = Field(..., validation_alias="TAVILY_API_KEY")
    deepseek_api_key: str = Field(..., validation_alias="DEEPSEEK_API_KEY")
    deepseek_base_url: str = Field(
        "https://api.deepseek.com",
        validation_alias="DEEPSEEK_BASE_URL",
    )
    deepseek_model: str = Field(
        "deepseek-chat",
        validation_alias="DEEPSEEK_MODEL",
    )

    icp_path: Path = Field(
        Path("config/icp.yaml"),
        validation_alias="ICP_PATH",
    )

    tavily_max_results: int = Field(5, validation_alias="TAVILY_MAX_RESULTS")
    tavily_search_depth: str = Field("basic", validation_alias="TAVILY_SEARCH_DEPTH")
    row_delay_seconds: float = Field(1.0, validation_alias="ROW_DELAY_SECONDS")
    max_http_retries: int = Field(4, validation_alias="MAX_HTTP_RETRIES")

    tavily_resumen_max_chars: int = Field(8000, validation_alias="TAVILY_RESUMEN_MAX_CHARS")
    cell_max_chars: int = Field(49000, validation_alias="CELL_MAX_CHARS")

    deepseek_max_json_retries: int = Field(
        2,
        validation_alias="DEEPSEEK_MAX_JSON_RETRIES",
    )
