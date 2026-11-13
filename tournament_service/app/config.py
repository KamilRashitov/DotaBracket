from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    service_name: str = "service"
    database_url: str | None = None  # у api_gateway БД нет

    model_config = SettingsConfigDict(extra="ignore")


settings = Settings()