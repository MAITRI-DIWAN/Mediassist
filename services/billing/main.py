"""Billing service. Run: python -m uvicorn services.billing.main:app --port 8004

Database: BILLING_DATABASE_URL (PostgreSQL in production; default is a SQLite file in .data/).
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI

from common.config import BILLING_DATABASE_URL
from services.billing.routes import router
from services.billing.store import Store


def create_app(store: Store | None = None) -> FastAPI:
    owns_store = store is None

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if owns_store:
            app.state.store = Store(BILLING_DATABASE_URL)
        yield
        if owns_store:
            app.state.store.dispose()

    app = FastAPI(title="MediAssist Billing Service", version="0.1.0", lifespan=lifespan)
    app.state.store = store
    app.include_router(router)

    @app.get("/health")
    def health():
        return {"service": "billing", "status": "ok"}

    return app


app = create_app()
