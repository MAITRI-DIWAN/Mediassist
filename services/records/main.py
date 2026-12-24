"""Records service. Run: python -m uvicorn services.records.main:app --port 8003

Database: RECORDS_DATABASE_URL (PostgreSQL in production; default is a SQLite file in .data/).
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI

from common.config import RECORDS_DATABASE_URL
from services.records.lookup import AppointmentsLookup
from services.records.routes import router
from services.records.store import Store


def create_app(store: Store | None = None, lookup: AppointmentsLookup | None = None) -> FastAPI:
    owns_store = store is None

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if owns_store:
            app.state.store = Store(RECORDS_DATABASE_URL)
        yield
        if owns_store:
            app.state.store.dispose()

    app = FastAPI(title="MediAssist Records Service", version="0.1.0", lifespan=lifespan)
    app.state.store = store
    app.state.lookup = lookup or AppointmentsLookup()   # a lazy client: nothing is contacted until a doctor asks
    app.include_router(router)

    @app.get("/health")
    def health():
        return {"service": "records", "status": "ok"}

    return app


app = create_app()
