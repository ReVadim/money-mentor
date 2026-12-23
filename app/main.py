from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from .config import APP_VERSION, Settings
from .db import Database
from .routers import auth, calc, pages, payments

BASE_DIR = Path(__file__).resolve().parent.parent


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.load()
    db = Database(settings.db_path)
    db.init()

    app = FastAPI(title="Money Mentor", version=APP_VERSION, docs_url=None, redoc_url=None)
    app.state.settings = settings
    app.state.db = db

    app.include_router(pages.router)
    app.include_router(auth.router)
    app.include_router(payments.router)
    app.include_router(calc.router)
    app.mount(
        "/static",
        StaticFiles(directory=BASE_DIR / "app" / "static"),
        name="static",
    )
    return app


app = create_app()
