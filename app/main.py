"""PatchPilot web dashboard:  uvicorn app.main:app --port 8300"""
from __future__ import annotations

import io
import json
import os
import shutil
import tempfile
import zipfile

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, StreamingResponse

from patchpilot import llm
from patchpilot.agent import PatchPilot

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXAMPLES = os.path.join(ROOT, "examples")
UPLOADS = tempfile.mkdtemp(prefix="pp_uploads_")
app = FastAPI(title="PatchPilot", version="1.0.0", description="Autonomous bug-fixing agent for Python projects")


@app.get("/")
def home():
    return FileResponse(os.path.join(ROOT, "app", "static", "index.html"))


@app.get("/api/projects")
def projects():
    ex = sorted(d for d in os.listdir(EXAMPLES) if os.path.isdir(os.path.join(EXAMPLES, d, "tests")))
    up = sorted(d for d in os.listdir(UPLOADS) if os.path.isdir(os.path.join(UPLOADS, d, "tests")))
    return {"examples": ex, "uploads": up, "model": llm.name()}


@app.get("/api/source/{kind}/{name}")
def source(kind: str, name: str):
    base = _path(kind, name)
    files = {}
    for root, _, fs in os.walk(base):
        if "__pycache__" in root or os.sep + "tests" in root.replace(base, ""):
            continue
        for f in fs:
            if f.endswith(".py"):
                p = os.path.join(root, f)
                files[os.path.relpath(p, base).replace(os.sep, "/")] = open(p, encoding="utf-8").read()
    return files


def _path(kind: str, name: str) -> str:
    base = {"example": EXAMPLES, "upload": UPLOADS}.get(kind)
    p = os.path.realpath(os.path.join(base or "", name))
    if not base or not p.startswith(os.path.realpath(base)) or not os.path.isdir(os.path.join(p, "tests")):
        raise HTTPException(404, "project not found")
    return p


@app.post("/api/upload")
async def upload(file: UploadFile = File(...)):
    """Upload a zipped Python project with a tests/ folder (runs locally, on your machine)."""
    data = await file.read()
    if len(data) > 5 * 1024 * 1024:
        raise HTTPException(413, "max 5 MB")
    name = os.path.splitext(os.path.basename(file.filename or "project"))[0].replace(" ", "_")[:40]
    dest = os.path.join(UPLOADS, name)
    shutil.rmtree(dest, ignore_errors=True)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for m in z.namelist():
            if m.startswith("/") or ".." in m.split("/"):
                raise HTTPException(400, "unsafe path in zip")
        z.extractall(dest)
    inner = [d for d in os.listdir(dest) if os.path.isdir(os.path.join(dest, d))]
    if not os.path.isdir(os.path.join(dest, "tests")) and len(inner) == 1:
        sub = os.path.join(dest, inner[0])
        for x in os.listdir(sub):
            shutil.move(os.path.join(sub, x), dest)
        os.rmdir(sub)
    if not os.path.isdir(os.path.join(dest, "tests")):
        raise HTTPException(400, "the zip needs a tests/ folder with test_*.py files")
    return {"ok": True, "name": name}


@app.get("/api/fix/{kind}/{name}")
def fix(kind: str, name: str):
    pp = PatchPilot(_path(kind, name))

    def stream():
        try:
            for ev in pp.run():
                yield f"data: {json.dumps(ev)}\n\n"
        finally:
            pp.cleanup()
    return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})
