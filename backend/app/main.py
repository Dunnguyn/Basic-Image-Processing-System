from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .api.routes.images import router as image_router
from .core.config import settings

settings.ensure_directories()

app = FastAPI(
    title="Image Recolor Tool using K-means Clustering",
    description="Upload images, extract dominant colors with K-means, and generate recolored variations.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(image_router)
app.mount("/storage", StaticFiles(directory=settings.storage_root), name="storage")
app.mount("/static", StaticFiles(directory=settings.frontend_dir), name="static")


@app.get("/")
def serve_frontend() -> FileResponse:
    return FileResponse(Path(settings.frontend_dir) / "index.html")


@app.get("/health")
def healthcheck() -> dict[str, str]:
    return {"status": "ok"}