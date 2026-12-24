"""Appointments service. Run: python -m uvicorn services.appointments.main:app --port 8002

Database: APPOINTMENTS_DATABASE_URL (PostgreSQL in production; default is a SQLite file in .data/ for zero-setup dev).
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI

from common.config import APPOINTMENTS_DATABASE_URL
from services.appointments.routes import router
from services.appointments.store import Store


def create_app(store: Store | None = None) -> FastAPI:
    """Pass a `store` to inject one (tests). Otherwise the configured database is opened at startup, not at import."""
    owns_store = store is None

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if owns_store:
            app.state.store = Store(APPOINTMENTS_DATABASE_URL)  # creates tables and seeds an empty database
        yield
        if owns_store:
            app.state.store.dispose()

    app = FastAPI(title="MediAssist Appointments Service", version="0.2.0", lifespan=lifespan)
    app.state.store = store
    app.include_router(router)

    @app.get("/health")
    def health():
        return {"service": "appointments", "status": "ok"}

    return app


app = create_app()
