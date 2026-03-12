import os
from dataclasses import dataclass


@dataclass
class Config:
    database_url: str
    llm_endpoint_url: str
    llm_model: str
    openai_api_key: str


def get_config() -> Config:
    db_path = os.getenv("DB_PATH", "maintenance.db")
    database_url = os.getenv("DATABASE_URL", f"sqlite:///{db_path}")

    openai_api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not openai_api_key:
        raise RuntimeError("OPENAI_API_KEY is required.")

    llm_endpoint_url = os.getenv(
        "LLM_ENDPOINT_URL",
        "https://api.openai.com/v1/responses",
    )
    llm_model = os.getenv("LLM_MODEL", "gpt-5-mini")

    return Config(
        database_url=database_url,
        llm_endpoint_url=llm_endpoint_url,
        llm_model=llm_model,
        openai_api_key=openai_api_key,
    )

