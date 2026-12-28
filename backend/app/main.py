"""FastAPI application entry point."""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.health import router as health_router
from app.core.config import get_cors_origins

app = FastAPI(
    title="Debris AI API",
    description="Backend API for the Debris AI orbital intelligence dashboard.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_cors_origins(),
    allow_credentials=False,
    allow_methods=["GET", "OPTIONS"],
    allow_headers=["*"],
)

app.include_router(health_router, prefix="/api/v1")


@app.get("/", tags=["root"])
async def root() -> dict[str, str]:
    """Expose basic service metadata and useful API links."""
    return {
        "service": "Debris AI API",
        "docs": "/docs",
        "health": "/api/v1/health",
    }
