import time
from urllib.parse import quote, unquote

import httpx
from fastapi import Request
from fastapi.responses import RedirectResponse

from app.config import settings
from app.templating import templates

AUTH_PATHS = ("/auth/login", "/auth/register", "/auth/refresh", "/auth/logout")
WEEK = 7 * 24 * 3600


class ApiError(Exception):
    """Ошибка, которую вернул Gateway (или он недоступен)."""

    def __init__(self, status: int, message: str, code: str | None = None):
        self.status = status
        self.message = message
        self.code = code


class NotLoggedIn(Exception):
    """Нет действующей сессии: отправляем на страницу входа."""


class Ctx:
    """Контекст одного запроса: токены из cookie, вызовы API, ответы."""

    def __init__(self, request: Request):
        self.request = request
        self.access = request.cookies.get("access")
        self.refresh = request.cookies.get("refresh")
        self.tokens = None  # None: не менялись; (access, refresh); "clear"
        self._user = None

    # ---------- токены ----------

    def set_tokens(self, access: str, refresh: str) -> None:
        self.access, self.refresh = access, refresh
        self.tokens = (access, refresh)

    def clear_tokens(self) -> None:
        self.access = self.refresh = None
        self._user = None
        self.tokens = "clear"

    def _try_refresh(self) -> bool:
        try:
            r = httpx.post(
                settings.api_url + "/auth/refresh",
                json={"refresh_token": self.refresh},
                timeout=10.0,
            )
        except httpx.HTTPError:
            return False
        if r.status_code != 200:
            return False
        data = r.json()
        self.set_tokens(data["access_token"], data["refresh_token"])
        return True

    # ---------- вызовы API ----------

    def call(self, method: str, path: str, *, json=None, files=None, retry=True):
        headers = {"Authorization": f"Bearer {self.access}"} if self.access else {}
        try:
            r = httpx.request(
                method,
                settings.api_url + path,
                json=json,
                files=files,
                headers=headers,
                timeout=10.0,
            )
        except httpx.HTTPError:
            raise ApiError(503, "Gateway недоступен")

        if r.status_code == 401 and path not in AUTH_PATHS:
            # Access-токен протух: обновляем и повторяем запрос один раз
            if retry and self.refresh and self._try_refresh():
                return self.call(method, path, json=json, files=files, retry=False)
            raise NotLoggedIn()

        if r.status_code == 204:
            return None
        try:
            data = r.json()
        except ValueError:
            data = None
        if r.status_code >= 400:
            err = (data or {}).get("error") or {}
            raise ApiError(
                r.status_code,
                err.get("message") or f"Ошибка {r.status_code}",
                err.get("code"),
            )
        return data

    def user(self) -> dict:
        """Текущий пользователь. Без сессии бросает NotLoggedIn."""
        if self._user is None:
            if not self.access and not self.refresh:
                raise NotLoggedIn()
            self._user = self.call("GET", "/auth/me")
        return self._user

    # ---------- ответы ----------

    def apply(self, response) -> None:
        """Записываем изменения токенов в cookie ответа."""
        opts = {"httponly": True, "samesite": "lax", "path": "/", "max_age": WEEK}
        if self.tokens == "clear":
            response.delete_cookie("access", path="/")
            response.delete_cookie("refresh", path="/")
        elif self.tokens:
            access, refresh = self.tokens
            response.set_cookie("access", access, **opts)
            response.set_cookie("refresh", refresh, **opts)

    def render(self, name: str, status_code: int = 200, **values):
        raw = self.request.cookies.get("flash")
        flash = None
        if raw:
            kind, _, text = unquote(raw).partition("|")
            flash = {"kind": kind, "text": text}
        context = {"user": self._user, "flash": flash, "now": int(time.time()), **values}
        response = templates.TemplateResponse(
            self.request, name, context, status_code=status_code
        )
        if raw:
            response.delete_cookie("flash", path="/")
        self.apply(response)
        return response

    def redirect(self, url: str, flash: str | None = None, kind: str = "ok"):
        response = RedirectResponse(url, status_code=303)
        if flash:
            response.set_cookie(
                "flash",
                quote(f"{kind}|{flash}"),
                max_age=30,
                httponly=True,
                samesite="lax",
                path="/",
            )
        self.apply(response)
        return response