"""Single-origin Render entry point; local Compose remains unchanged."""
import os
from pathlib import Path
from fastapi import HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from main import app

if not os.getenv("DATABASE_URL"):
    raise RuntimeError("DATABASE_URL is required for the cloud service")

dist = Path(__file__).with_name("dist")
app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

@app.get("/", include_in_schema=False)
@app.get("/{path:path}", include_in_schema=False)
def spa(path: str = ""):
    if path == "api" or path.startswith("api/"):
        raise HTTPException(404, "Servicio no encontrado")
    return FileResponse(dist / "index.html", headers={"Cache-Control": "no-cache"})
