from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    service_name: str = "match_service"
    database_url: str

    model_config = SettingsConfigDict(extra="ignore")


settings = Settings()