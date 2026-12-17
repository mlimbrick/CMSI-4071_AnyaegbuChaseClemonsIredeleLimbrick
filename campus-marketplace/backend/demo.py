"""Serve the built React app and FastAPI from one origin."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from main import app as api

dist = Path(__file__).resolve().parent.parent / "frontend" / "dist"
if not (dist / "index.html").is_file():
    raise RuntimeError(
        "Build the frontend with npm run build before starting the demo."
    )

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/api", api)
app.mount("/", StaticFiles(directory=dist, html=True))
