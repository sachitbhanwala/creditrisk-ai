"""Host the dashboard and its API behind Google OpenID Connect sign-in."""

import os
import re
from pathlib import Path
from urllib.parse import urlencode, urlsplit

import httpx
from authlib.integrations.base_client import OAuthError
from authlib.integrations.starlette_client import OAuth
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from joserfc.errors import JoseError
from starlette.middleware.sessions import SessionMiddleware

from backend.app.core.config import Settings
from backend.app.main import create_app

CLIENT_ROUTES = {
    "/",
    "/assess",
    "/batch",
    "/history",
    "/performance",
    "/monitoring",
    "/documentation",
}
PUBLIC_PATHS = {"/health", "/login", "/google-sign-in.png", "/auth/google", "/auth/google/callback"}
LOGIN_MESSAGES = {
    "failed": "Google sign-in couldn’t be completed. Please try again.",
    "unapproved": "This Google account hasn’t been approved. Choose another account or contact the project owner.",
}


def dashboard_path(path: str) -> bool:
    return path in CLIENT_ROUTES or bool(re.fullmatch(r"/history/[0-9a-fA-F-]{36}", path))


def sign_in_path(path: str) -> str:
    return (
        f"/login?{urlencode({'next': path})}" if dashboard_path(path) and path != "/" else "/login"
    )


def google_client():
    client_id = os.environ.get("GOOGLE_CLIENT_ID")
    client_secret = os.environ.get("GOOGLE_CLIENT_SECRET")
    if not client_id or not client_secret:
        raise RuntimeError("Set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET for Google sign-in")
    oauth = OAuth()
    return oauth.register(
        name="google",
        client_id=client_id,
        client_secret=client_secret,
        server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
        client_kwargs={"scope": "openid email", "code_challenge_method": "S256"},
    )


def create_hosted_app() -> FastAPI:
    settings = Settings()
    directory = Path(os.environ.get("FRONTEND_DIR", "frontend/dist"))
    public_url = (
        os.environ.get("APP_PUBLIC_URL") or os.environ.get("RENDER_EXTERNAL_URL", "")
    ).rstrip("/")
    origin = urlsplit(public_url)
    if (
        origin.scheme != "https"
        or not origin.hostname
        or origin.username is not None
        or origin.path
        or origin.query
        or origin.fragment
    ):
        raise RuntimeError("Set APP_PUBLIC_URL to the workspace’s HTTPS origin")
    session_secret = os.environ.get("APP_SESSION_SECRET", "")
    allowed_emails = {
        email.strip().casefold()
        for email in os.environ.get("GOOGLE_ALLOWED_EMAILS", "").split(",")
        if email.strip()
    }
    if len(session_secret) < 32:
        raise RuntimeError("APP_SESSION_SECRET must contain at least 32 characters")
    if not allowed_emails:
        raise RuntimeError("Set GOOGLE_ALLOWED_EMAILS to the approved Google addresses")
    if not settings.database_url.startswith("postgresql+psycopg://"):
        raise RuntimeError("A PostgreSQL DATABASE_URL is required for the hosted workspace")
    if not (settings.artifacts_dir / "active.json").is_file():
        raise RuntimeError("The hosted image must contain an active model release")
    login_page = (directory / "sign-in.html").read_text(encoding="utf-8")
    if not (directory / "index.html").is_file():
        raise RuntimeError("The hosted image must contain a frontend build")

    google = google_client()
    callback_uri = f"{public_url}/auth/google/callback"
    app = create_app(settings)

    def redirect(path: str) -> RedirectResponse:
        return RedirectResponse(
            path,
            status_code=303,
            headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"},
        )

    def allowed(request: Request) -> bool:
        identity = request.session.get("reviewer", {})
        return bool(identity.get("sub")) and identity.get("email") in allowed_emails

    @app.middleware("http")
    async def review_access(request: Request, call_next):
        path = request.url.path
        if request.method == "GET" and path in PUBLIC_PATHS:
            return await call_next(request)
        if not allowed(request):
            if request.method == "GET" and dashboard_path(path):
                return redirect(sign_in_path(path))
            return JSONResponse(
                {"error": {"message": "Sign in with an approved Google account"}},
                status_code=401,
                headers={"Cache-Control": "no-store"},
            )

        request_origin = request.headers.get("Origin")
        if request.method not in {"GET", "HEAD", "OPTIONS"} and (
            request.headers.get("Sec-Fetch-Site") in {"cross-site", "same-site"}
            or (request_origin and request_origin != public_url)
        ):
            return JSONResponse(
                {"error": {"message": "Use the workspace origin to submit requests"}},
                status_code=403,
                headers={"Cache-Control": "no-store"},
            )

        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        return response

    app.add_middleware(
        SessionMiddleware,
        secret_key=session_secret,
        session_cookie="__Host-creditrisk-session",
        max_age=8 * 60 * 60,
        same_site="lax",
        https_only=True,
    )

    @app.get("/login", include_in_schema=False)
    def login(request: Request, next: str = "/", error: str = ""):
        target = next if dashboard_path(next) else "/"
        if allowed(request):
            return redirect(target)
        message = LOGIN_MESSAGES.get(error, "")
        alert = f'<p class="error" role="alert">{message}</p>' if message else ""
        start_url = f"/auth/google?{urlencode({'next': target})}"
        return HTMLResponse(
            login_page.replace("{{login_error}}", alert).replace("{{login_url}}", start_url),
            headers={
                "Cache-Control": "no-store",
                "Content-Security-Policy": "default-src 'none'; img-src 'self'; style-src 'unsafe-inline'; base-uri 'none'; frame-ancestors 'none'",
                "Referrer-Policy": "no-referrer",
            },
        )

    @app.get("/google-sign-in.png", include_in_schema=False)
    def google_button():
        return FileResponse(directory / "google-sign-in.png", media_type="image/png")

    @app.get("/auth/google", include_in_schema=False)
    async def begin_login(request: Request, next: str = "/"):
        target = next if dashboard_path(next) else "/"
        if allowed(request):
            return redirect(target)
        request.session.clear()
        request.session["login_next"] = target
        try:
            response = await google.authorize_redirect(
                request, callback_uri, prompt="select_account"
            )
        except (OAuthError, httpx.HTTPError):
            request.session.clear()
            return redirect("/login?error=failed")
        response.headers["Cache-Control"] = "no-store"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    @app.get("/auth/google/callback", include_in_schema=False)
    async def complete_login(request: Request):
        target = request.session.pop("login_next", "/")
        try:
            token = await google.authorize_access_token(request)
            claims = (token.get("userinfo") or {}) if token.get("id_token") else {}
        except (OAuthError, JoseError, httpx.HTTPError, ValueError):
            claims = {}
        request.session.clear()
        email = claims.get("email")
        subject = claims.get("sub")
        if not isinstance(email, str) or not isinstance(subject, str) or not subject:
            return redirect("/login?error=failed")
        if claims.get("email_verified") is not True or email.casefold() not in allowed_emails:
            return redirect("/login?error=unapproved")
        request.session["reviewer"] = {"email": email.casefold(), "sub": subject}
        return redirect(target if dashboard_path(target) else "/")

    @app.post("/auth/logout", include_in_schema=False)
    def logout(request: Request):
        request.session.clear()
        return redirect("/login")

    app.mount("/assets", StaticFiles(directory=directory / "assets"), name="dashboard-assets")

    @app.get("/{path:path}", include_in_schema=False)
    def dashboard(path: str):
        if dashboard_path(f"/{path}"):
            return FileResponse(directory / "index.html")
        return JSONResponse({"detail": "Not found"}, status_code=404)

    return app
