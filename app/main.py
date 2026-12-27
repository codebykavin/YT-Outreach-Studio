"""FastAPI entrypoint serving the REST API and static browser UI."""

from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.database import init_db
from app.routers import campaigns, leads, scrape, settings, templates

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Ensure SQLite tables exist before serving any request."""
    init_db()
    yield


app = FastAPI(title="YT Outreach Studio", version="1.0.0", lifespan=lifespan)

app.include_router(settings.router)
app.include_router(leads.router)
app.include_router(scrape.router)
app.include_router(templates.router)
app.include_router(campaigns.router)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/")
def serve_index() -> FileResponse:
    """Serve the single-page studio web UI."""
    return FileResponse(str(STATIC_DIR / "index.html"))
