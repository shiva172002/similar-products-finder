"""Local, single-process admin sessions for the classroom application."""

import os
import secrets
from time import monotonic
from urllib.parse import urlencode

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, RedirectResponse
from pydantic import BaseModel, SecretStr

from backend.config import FRONTEND_DIR

COOKIE = "finder_admin"
TTL = 3600
HOME = "/customer-segmentation"
PAGES = {HOME, "/review-analysis", "/churn-prediction", "/sales-forecasting"}
PAGES |= {path + ".html" for path in PAGES}
PAGES.update({"/docs", "/docs/oauth2-redirect", "/redoc"})


class Credentials(BaseModel):
    username: str
    password: SecretStr


def signed_in(request: Request) -> bool:
    token = request.cookies.get(COOKIE)
    return request.app.state.sessions.get(token, 0) > monotonic()


def require_admin(request: Request) -> None:
    if not signed_in(request):
        raise HTTPException(401, "Admin login required.")


def install_admin(app: FastAPI) -> None:
    sessions = app.state.sessions = {}
    configured_password = os.getenv("FINDER_ADMIN_PASSWORD")
    hosted = os.getenv("FINDER_HOSTED") == "1"
    if hosted and (not configured_password or len(configured_password) < 16):
        raise RuntimeError("Hosted mode requires an admin password of at least 16 characters.")
    password = (configured_password or "admin").encode()

    @app.middleware("http")
    async def access(request: Request, call_next):
        path = request.scope["path"]
        if request.method == "POST" and request.headers.get("origin") not in (
            None, str(request.base_url).rstrip("/")
        ):
            return Response(status_code=403)
        if path in PAGES and not signed_in(request):
            target = path + ("?" + request.url.query if request.url.query else "")
            response = RedirectResponse("/admin/login?" + urlencode({"next": target}), 303)
        elif path == "/openapi.json" and not signed_in(request):
            response = Response(status_code=401)
        else:
            response = await call_next(request)
        if not path.startswith(("/assets/", "/css/", "/js/")):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/admin", include_in_schema=False)
    @app.get("/admin/login", include_in_schema=False)
    def login_page(request: Request):
        if signed_in(request):
            return RedirectResponse(HOME, 303)
        return FileResponse(FRONTEND_DIR / "admin-login.html")

    @app.get("/admin/session", include_in_schema=False)
    def session(request: Request):
        return {"authenticated": signed_in(request)}

    @app.post("/admin/login", include_in_schema=False)
    async def login(credentials: Credentials, request: Request, response: Response):
        if credentials.username != "admin" or not secrets.compare_digest(
            credentials.password.get_secret_value().encode(), password
        ):
            raise HTTPException(401, "Incorrect admin ID or password.")
        now = monotonic()
        for key, expiry in list(sessions.items()):
            if expiry <= now:
                del sessions[key]
        sessions.pop(request.cookies.get(COOKIE), None)
        token = secrets.token_urlsafe(32)
        sessions[token] = now + TTL
        response.set_cookie(COOKIE, token, max_age=TTL, httponly=True,
                            secure=hosted or request.url.scheme == "https", samesite="strict")
        return {"authenticated": True}

    @app.post("/admin/logout", include_in_schema=False)
    async def logout(request: Request):
        sessions.pop(request.cookies.get(COOKIE), None)
        response = RedirectResponse("/", 303)
        response.delete_cookie(COOKIE)
        return response
