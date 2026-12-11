"""Punto de entrada FastAPI de Campamento Base."""
from __future__ import annotations

from contextlib import asynccontextmanager

from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .config import Settings
from .database import Base, build_engine, build_sessionmaker, upgrade_schema
from .routers import auth, briefing, campfire, events, grades, mail, notes, people, schedule, study, wisdom
from .security import LoginThrottle, SecretBox
from .services.mail import default_imap_factory
from .services.news import NewsService

UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "SAMEORIGIN",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Content-Security-Policy": (
        "default-src 'self'; "
        "script-src 'self'; "
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        "font-src 'self' https://fonts.gstatic.com; "
        "img-src 'self' data: blob: https:; "
        "connect-src 'self'; "
        "object-src 'none'; base-uri 'self'; frame-ancestors 'self'"
    ),
}


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    settings.upload_dir.mkdir(parents=True, exist_ok=True)

    engine = build_engine(settings.db_url)
    session_factory = build_sessionmaker(engine)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        Base.metadata.create_all(engine)
        upgrade_schema(engine)
        yield
        engine.dispose()

    app = FastAPI(title="Campamento Base", version="1.0.0", lifespan=lifespan)
    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = session_factory
    app.state.news = NewsService(offline=settings.offline_news)
    app.state.login_throttle = LoginThrottle()
    app.state.secret_box = SecretBox.from_settings(settings.secret_key, settings.data_dir)
    app.state.imap_factory = default_imap_factory  # las pruebas lo cambian por un IMAP falso
    app.state.ai_transport = None  # idem: transporte httpx simulado

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        # Defensa CSRF además de SameSite=Lax: un cambio de estado desde otro origen se rechaza.
        origin = request.headers.get("origin")
        if request.method in UNSAFE_METHODS and origin:
            if urlsplit(origin).netloc != request.headers.get("host", ""):
                return JSONResponse({"detail": "Origen no permitido"}, status_code=403)
        response = await call_next(request)
        for header, value in SECURITY_HEADERS.items():
            response.headers.setdefault(header, value)
        return response

    @app.get("/api/health", tags=["sistema"])
    def health() -> dict:
        return {"status": "ok", "fogata": "encendida"}

    for module in (auth, schedule, events, notes, people, wisdom, mail, study, campfire, grades, briefing):
        app.include_router(module.router)

    # /uploads ya no es público: lo sirve campfire.private_upload con control de acceso.
    app.mount("/", StaticFiles(directory=settings.static_dir, html=True), name="static")
    return app


app = create_app()
