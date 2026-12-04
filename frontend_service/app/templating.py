from pathlib import Path

from fastapi.templating import Jinja2Templates

from app.config import settings

BASE_DIR = Path(__file__).parent

# Autoescape для .html включён по умолчанию: пользовательский текст экранируется
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))
templates.env.globals["public_api"] = settings.public_api_url
templates.env.globals["STATUS"] = {
    "registration": "регистрация",
    "in_progress": "идёт",
    "finished": "завершён",
    "cancelled": "отменён",
}