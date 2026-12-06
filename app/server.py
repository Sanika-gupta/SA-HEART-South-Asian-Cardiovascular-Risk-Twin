"""
One-service entry point: serves the API (from app.backend.main) and the built
React pages (app/frontend/dist) from the same server, so one Render web service
is enough.

Run:  uvicorn app.server:app --host 0.0.0.0 --port $PORT
"""
from pathlib import Path

from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.backend.main import app

DIST = Path(__file__).resolve().parent / "frontend" / "dist"

if DIST.exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def spa(full_path: str):
        """Send real files if they exist, otherwise index.html (client-side routes)."""
        if full_path.startswith("api/"):
            from fastapi import HTTPException
            raise HTTPException(status_code=404)
        candidate = DIST / full_path
        if full_path and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(DIST / "index.html")
