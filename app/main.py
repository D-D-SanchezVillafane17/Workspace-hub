"""Punto de entrada FastAPI de Campamento Base."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles

from .config import Settings
from .database import Base, build_engine, build_sessionmaker
from .routers import events, notes, people, schedule, wisdom
from .seed import seed_database
from .services.news import NewsService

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
        "img-src 'self' data: blob:; "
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
        if settings.seed:
            with session_factory() as db:
                seed_database(db)
        yield
        engine.dispose()

    app = FastAPI(title="Campamento Base", version="1.0.0", lifespan=lifespan)
    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = session_factory
    app.state.news = NewsService(offline=settings.offline_news)

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        for header, value in SECURITY_HEADERS.items():
            response.headers.setdefault(header, value)
        return response

    @app.get("/api/health", tags=["sistema"])
    def health() -> dict:
        return {"status": "ok", "fogata": "encendida"}

    for module in (schedule, events, notes, people, wisdom):
        app.include_router(module.router)

    app.mount("/uploads", StaticFiles(directory=settings.upload_dir), name="uploads")
    # Paisajes y pixel art de la maqueta (app/static/fondos)
    app.mount("/fondos", StaticFiles(directory=settings.fondos_dir, check_dir=False), name="fondos")
    app.mount("/", StaticFiles(directory=settings.static_dir, html=True), name="static")
    return app


app = create_app()
