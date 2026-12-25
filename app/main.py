from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .config import APP_VERSION, Settings
from .db import Database
from .debits import process_pending
from .routers import admin, auth, calc, forecast, pages, payments, sources
from .routers import auto_income as auto_income_routes
from .routers import settings as settings_routes
from .scheduler import shutdown_scheduler, start_scheduler

BASE_DIR = Path(__file__).resolve().parent.parent


@asynccontextmanager
async def lifespan(app: FastAPI):
    start_scheduler(app)
    yield
    shutdown_scheduler(app)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.load()
    db = Database(settings.db_path)
    db.init()

    app = FastAPI(
        title="Money Mentor",
        version=APP_VERSION,
        docs_url=None,
        redoc_url=None,
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.db = db
    with db.connect() as conn:
        process_pending(conn)

    app.include_router(pages.router)
    app.include_router(auth.router)
    app.include_router(payments.router)
    app.include_router(calc.router)
    app.include_router(sources.router)
    app.include_router(auto_income_routes.router)
    app.include_router(forecast.router)
    app.include_router(settings_routes.router)
    app.include_router(admin.router)

    @app.middleware("http")
    async def no_store_pages(request: Request, call_next):
        response = await call_next(request)
        if response.headers.get("content-type", "").startswith("text/html"):
            response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
            response.headers["Pragma"] = "no-cache"
            response.headers["Expires"] = "0"
        return response

    @app.get("/sw.js")
    def service_worker():
        return FileResponse(
            BASE_DIR / "app" / "static" / "js" / "sw.js",
            media_type="application/javascript",
            headers={"Cache-Control": "no-cache", "Service-Worker-Allowed": "/"},
        )

    app.mount(
        "/static",
        StaticFiles(directory=BASE_DIR / "app" / "static"),
        name="static",
    )
    return app


app = create_app()
