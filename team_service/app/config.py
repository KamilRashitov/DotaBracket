from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    service_name: str = "team_service"
    database_url: str
    jwt_secret: str
    jwt_algorithm: str = "HS256"

    model_config = SettingsConfigDict(extra="ignore")


settings = Settings()