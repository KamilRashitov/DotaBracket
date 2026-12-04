from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    service_name: str = "frontend_service"
    # Куда ходит сервер (внутри сети Docker)
    api_url: str = "http://api_gateway:8000"
    # Куда ходит браузер за фото (с хоста)
    public_api_url: str = "http://localhost:8000"

    model_config = SettingsConfigDict(extra="ignore")


settings = Settings()