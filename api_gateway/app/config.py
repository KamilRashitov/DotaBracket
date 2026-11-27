from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    service_name: str = "api_gateway"
    jwt_secret: str
    jwt_algorithm: str = "HS256"

    auth_service_url: str = "http://auth_service:8000"
    team_service_url: str = "http://team_service:8000"
    tournament_service_url: str = "http://tournament_service:8000"
    match_service_url: str = "http://match_service:8000"

    http_timeout: float = 10.0  # больше, чем 3 с между сервисами

    model_config = SettingsConfigDict(extra="ignore")


settings = Settings()