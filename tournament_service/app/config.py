from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    service_name: str = "tournament_service"
    database_url: str
    jwt_secret: str
    jwt_algorithm: str = "HS256"
    team_service_url: str = "http://team_service:8000"
    match_service_url: str = "http://match_service:8000"
    internal_key: str
    http_timeout: float = 3.0  # секунд на запрос к другому сервису

    model_config = SettingsConfigDict(extra="ignore")


settings = Settings()