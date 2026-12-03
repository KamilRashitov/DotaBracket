from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    service_name: str = "team_service"
    database_url: str
    jwt_secret: str
    jwt_algorithm: str = "HS256"
    auth_service_url: str = "http://auth_service:8000"
    internal_key: str
    http_timeout: float = 3.0  # секунд на запрос к другому сервису

    model_config = SettingsConfigDict(extra="ignore")


settings = Settings()