"""Single-origin entry point for the password-protected hosted workspace."""

import os
import re
from base64 import b64decode
from pathlib import Path
from secrets import compare_digest

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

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


def create_hosted_app() -> FastAPI:
    settings = Settings()
    directory = Path(os.environ.get("FRONTEND_DIR", "frontend/dist"))
    password = os.environ.get("APP_PASSWORD")
    if not password:
        raise RuntimeError("APP_PASSWORD is required for the hosted workspace")
    if not settings.database_url.startswith("postgresql+psycopg://"):
        raise RuntimeError("A PostgreSQL DATABASE_URL is required for the hosted workspace")
    if not (settings.artifacts_dir / "active.json").is_file():
        raise RuntimeError("The hosted image must contain an active model release")
    if not (directory / "index.html").is_file():
        raise RuntimeError("The hosted image must contain a frontend build")

    app = create_app(settings)
    expected = f"reviewer:{password}".encode()

    @app.middleware("http")
    async def review_access(request: Request, call_next):
        if request.method == "GET" and request.url.path == "/health":
            return await call_next(request)

        scheme, _, credentials = request.headers.get("Authorization", "").partition(" ")
        try:
            supplied = b64decode(credentials, validate=True) if scheme.lower() == "basic" else b""
        except ValueError:
            supplied = b""
        if not compare_digest(supplied, expected):
            return JSONResponse(
                {"detail": "Workspace sign-in required"},
                status_code=401,
                headers={
                    "WWW-Authenticate": 'Basic realm="CreditRisk AI", charset="UTF-8"',
                    "Cache-Control": "no-store",
                },
            )

        origin = request.headers.get("Origin")
        host = request.headers.get("Host")
        if request.method not in {"GET", "HEAD", "OPTIONS"} and (
            request.headers.get("Sec-Fetch-Site") in {"cross-site", "same-site"}
            or (origin and origin not in {f"https://{host}", f"http://{host}"})
        ):
            return JSONResponse(
                {"detail": "Use the workspace origin to submit assessments"},
                status_code=403,
                headers={"Cache-Control": "no-store"},
            )

        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        return response

    app.mount("/assets", StaticFiles(directory=directory / "assets"), name="dashboard-assets")

    @app.get("/{path:path}", include_in_schema=False)
    def dashboard(path: str):
        if f"/{path}" in CLIENT_ROUTES or re.fullmatch(r"history/[0-9a-fA-F-]{36}", path):
            return FileResponse(directory / "index.html")
        return JSONResponse({"detail": "Not found"}, status_code=404)

    return app
