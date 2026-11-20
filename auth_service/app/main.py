from fastapi import FastAPI

from app.config import settings
from app.errors import register_error_handlers
from app.routers import auth

app = FastAPI(title=settings.service_name)
register_error_handlers(app)
app.include_router(auth.router)


@app.get("/health", tags=["system"])
def health():
    return {"status": "ok", "service": settings.service_name}