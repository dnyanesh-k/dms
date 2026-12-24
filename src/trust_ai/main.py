from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import text

from trust_ai.core.config import settings
from trust_ai.core.database import (
    create_database_engine,
    create_session_factory,
)

from trust_ai.api.routes.health import router as health_router

@asynccontextmanager
async def lifespan(app: FastAPI):

    # STARTUP
    engine = create_database_engine()

    session_factory = create_session_factory(engine)

    app.state.engine = engine
    app.state.session_factory = session_factory

    try:
        # Verify database connectivity
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))

        print("TrustAI database connection established.")

        yield

    finally:
        # SHUTDOWN
        await engine.dispose()

        print("TrustAI database connections disposed.")


app = FastAPI(
    title=settings.APP_NAME,
    description="Enterprise AI Quality and Governance Platform",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(health_router)

@app.get("/health")
async def health_check():

    return {
        "status": "healthy",
        "application": settings.APP_NAME,
    }


@app.get("/health/database")
async def database_health(app_request=None):
    return {"message": "Use the database dependency for DB health checks."}