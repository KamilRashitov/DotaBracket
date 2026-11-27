from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.errors import register_error_handlers
from app.proxy import router as proxy_router

app = FastAPI(title=settings.service_name)
register_error_handlers(app)

# Для учебного проекта разрешаем любые источники. Токен передаётся в заголовке,
# а не в cookie, поэтому credentials не нужны.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["system"])
def health():
    return {"status": "ok", "service": settings.service_name}


# Подключаем последним: маршрут-ловушка "/{path}" не должен перекрыть /health
app.include_router(proxy_router)