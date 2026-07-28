from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    anthropic_api_key: str = ""
    openai_api_key: str = ""
    gemini_api_key: str = ""
    database_url: str = "postgresql+psycopg://veo:veo@localhost:5433/veo"
    app_token: str = "change-me"


settings = Settings()
