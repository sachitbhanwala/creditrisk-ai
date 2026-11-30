from contextlib import asynccontextmanager
from time import perf_counter
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException
from starlette.requests import ClientDisconnect

from backend.app.api.routes import router
from backend.app.core.config import Settings
from backend.app.core.database import database
from backend.app.core.errors import ServiceError
from backend.app.core.logging import logger
from backend.app.models.database import AuditLog
from backend.app.schemas.analytics import Readiness
from backend.app.services.model import Runtime


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        engine, sessions = database(settings.database_url)
        try:
            app.state.sessions = sessions
            app.state.runtime = Runtime(settings.artifacts_dir)
            if app.state.runtime.metadata is not None:
                with sessions.begin() as session:
                    app.state.runtime.register_active(session)
            yield
        finally:
            engine.dispose()

    app = FastAPI(
        title="CreditRisk AI",
        version="1.0.0",
        lifespan=lifespan,
        description="Educational next-month credit card default decision support.",
    )
    app.state.settings = settings

    def error_body(request, status, code, message, details=None):
        return JSONResponse(
            status_code=status,
            content={
                "error": {"code": code, "message": message, "details": details or []},
                "request_id": request.state.request_id,
            },
        )

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        request.state.request_id = str(uuid4())
        started = perf_counter()
        try:
            declared = request.headers.get("content-length", "")
            cap = settings.max_batch_bytes if request.url.path.endswith("/predict/batch") else 32768
            if request.method == "POST":
                length = 0
                body = []
                if declared.isdigit() and int(declared) > cap:
                    raise ServiceError(
                        413, "body_too_large", f"Request body is limited to {cap} bytes"
                    )
                async for chunk in request.stream():
                    length += len(chunk)
                    if length > cap:
                        raise ServiceError(
                            413, "body_too_large", f"Request body is limited to {cap} bytes"
                        )
                    body.append(chunk)
                # Starlette replays a cached body into the downstream request stream.
                request._body = b"".join(body)
            response = await call_next(request)
        except ClientDisconnect:
            response = error_body(
                request, 400, "client_disconnected", "Request body was interrupted"
            )
        except ServiceError as exc:
            if 400 <= exc.status < 500:
                await run_in_threadpool(log_rejection, request, exc.code)
            response = error_body(request, exc.status, exc.code, exc.message, exc.details)
        except Exception as exc:
            logger.error(
                "request_failed",
                extra={
                    "fields": {
                        "request_id": request.state.request_id,
                        "exception": type(exc).__name__,
                    }
                },
            )
            response = error_body(request, 500, "internal_error", "An internal error occurred")
        route = request.scope.get("route")
        fields = {
            "request_id": request.state.request_id,
            "method": request.method,
            "route": getattr(route, "path", "<unmatched>"),
            "status": response.status_code,
            "duration_ms": round((perf_counter() - started) * 1000, 2),
        }
        logger.info("request", extra={"fields": fields})
        response.headers["X-Request-ID"] = request.state.request_id
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    def log_rejection(request: Request, code: str):
        if request.method == "POST" and request.url.path.startswith("/api/v1/predict"):
            try:
                with app.state.sessions.begin() as session:
                    session.add(
                        AuditLog(
                            request_id=request.state.request_id,
                            event="validation_failed",
                            details={"count": 1, "reason": code},
                        )
                    )
            except SQLAlchemyError:
                logger.warning("validation_event_unavailable")

    @app.exception_handler(ServiceError)
    def service_error(request: Request, exc: ServiceError):
        if 400 <= exc.status < 500:
            log_rejection(request, exc.code)
        return error_body(request, exc.status, exc.code, exc.message, exc.details)

    @app.exception_handler(HTTPException)
    def http_error(request: Request, exc: HTTPException):
        response = error_body(request, exc.status_code, "http_error", str(exc.detail))
        if exc.headers:
            response.headers.update(exc.headers)
        return response

    @app.exception_handler(RequestValidationError)
    def validation_error(request: Request, exc: RequestValidationError):
        log_rejection(request, "validation_error")
        details = [
            {"field": ".".join(map(str, item["loc"])), "message": item["msg"]}
            for item in exc.errors()
        ]
        return error_body(request, 422, "validation_error", "Check the submitted fields", details)

    @app.exception_handler(SQLAlchemyError)
    def persistence_error(request: Request, exc: SQLAlchemyError):
        logger.error(
            "database_error",
            extra={
                "fields": {"request_id": request.state.request_id, "exception": type(exc).__name__}
            },
        )
        return error_body(request, 503, "storage_unavailable", "Assessment storage is unavailable")

    @app.get("/health", response_model=Readiness, tags=["Operations"])
    def readiness(request: Request):
        with request.app.state.sessions() as session:
            session.execute(text("SELECT 1"))
        return {
            "status": "ok",
            "database": "reachable",
            "model_ready": request.app.state.runtime.metadata is not None,
        }

    app.include_router(router)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins.split(","),
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
        expose_headers=["X-Request-ID"],
    )
    return app


app = create_app()
