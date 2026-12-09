"""
Component Finder — FastAPI web server.

Serves the bilingual (English / 中文), mobile-friendly UI and handles:
- Live online search + scraping for machine parts and used machines (/api/search)
- Shared saved list with notes (/api/saved)
- Google Sheets / Excel compatible CSV export (/api/export-csv)

Public deployment:
- Set APP_ACCESS_CODE to require a password before anyone can open the site.
- Set DATA_DIR to a persistent disk folder so the saved list survives restarts.
"""

from __future__ import annotations

import base64
import csv
import io
import json
import os
import secrets
import threading
from datetime import datetime
from pathlib import Path
from typing import Any

import anyio
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from scraper import search_and_scrape

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
DATA_DIR = Path(os.environ.get("DATA_DIR", str(BASE_DIR)))
DATA_DIR.mkdir(parents=True, exist_ok=True)
SAVED_FILE = DATA_DIR / "saved_components.json"
ACCESS_CODE = os.environ.get("APP_ACCESS_CODE", "").strip()
_saved_lock = threading.Lock()

app = FastAPI(title="Component Finder", version="0.2.0")


@app.middleware("http")
async def access_code_guard(request: Request, call_next):
    """Optional password protection for public hosting (any username + APP_ACCESS_CODE as password)."""
    if not ACCESS_CODE or request.url.path == "/api/health":
        return await call_next(request)
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("basic "):
        try:
            decoded = base64.b64decode(auth[6:]).decode("utf-8")
        except Exception:
            decoded = ""
        _, _, password = decoded.partition(":")
        if password and secrets.compare_digest(password.encode("utf-8"), ACCESS_CODE.encode("utf-8")):
            return await call_next(request)
    return Response(
        content="Access code required / 需要访问密码",
        status_code=401,
        headers={"WWW-Authenticate": 'Basic realm="Component Finder", charset="UTF-8"'},
        media_type="text/plain; charset=utf-8",
    )


app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


class SearchRequest(BaseModel):
    component: str = Field(..., min_length=1, max_length=200)
    requirements: str = Field(default="", max_length=600)
    max_results: int = Field(default=8, ge=3, le=15)
    supplier_filter: str = Field(default="all", max_length=40)
    mode: str = Field(default="live", max_length=10)
    search_type: str = Field(default="parts", max_length=10)
    region: str = Field(default="global", max_length=10)


class SaveItemRequest(BaseModel):
    id: str = Field(..., max_length=80)
    search_type: str = "parts"
    title: str = Field(..., max_length=300)
    supplier: str = ""
    domain: str = ""
    url: str = ""
    description: str = ""
    price: str = ""
    price_note: str = ""
    availability: str = ""
    specs: dict[str, str] = Field(default_factory=dict)
    matched_requirements: list[str] = Field(default_factory=list)
    unconfirmed_requirements: list[str] = Field(default_factory=list)
    match_score: int = 0
    is_sample: bool = False
    note: str = Field(default="", max_length=500)
    search_query: str = ""


class UpdateNoteRequest(BaseModel):
    note: str = Field(default="", max_length=500)


class ExportRequest(BaseModel):
    items: list[dict[str, Any]] = Field(default_factory=list)
    lang: str = "en"


def _load_saved() -> list[dict[str, Any]]:
    if not SAVED_FILE.exists():
        return []
    try:
        data = json.loads(SAVED_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def _write_saved(items: list[dict[str, Any]]) -> None:
    SAVED_FILE.write_text(json.dumps(items, indent=2, ensure_ascii=False), encoding="utf-8")


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/search")
async def api_search(payload: SearchRequest) -> dict[str, Any]:
    return await anyio.to_thread.run_sync(
        search_and_scrape,
        payload.component,
        payload.requirements,
        payload.max_results,
        payload.supplier_filter,
        payload.mode,
        payload.search_type,
        payload.region,
    )


@app.get("/api/saved")
async def api_list_saved() -> dict[str, Any]:
    return {"items": _load_saved()}


@app.post("/api/saved")
async def api_save_item(payload: SaveItemRequest) -> dict[str, Any]:
    record = payload.model_dump()
    record["saved_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")
    with _saved_lock:
        items = _load_saved()
        for idx, existing in enumerate(items):
            if existing.get("id") == record["id"] or (record["url"] and existing.get("url") == record["url"]):
                record["note"] = record["note"] or existing.get("note", "")
                items[idx] = record
                _write_saved(items)
                return {"status": "updated", "item": record, "count": len(items)}
        items.insert(0, record)
        _write_saved(items)
        return {"status": "saved", "item": record, "count": len(items)}


@app.patch("/api/saved/{item_id}")
async def api_update_note(item_id: str, payload: UpdateNoteRequest) -> dict[str, Any]:
    with _saved_lock:
        items = _load_saved()
        for item in items:
            if item.get("id") == item_id:
                item["note"] = payload.note.strip()
                _write_saved(items)
                return {"status": "updated", "item": item}
    raise HTTPException(status_code=404, detail="Saved item not found")


@app.delete("/api/saved/{item_id}")
async def api_delete_saved(item_id: str) -> dict[str, Any]:
    with _saved_lock:
        items = _load_saved()
        filtered = [i for i in items if i.get("id") != item_id]
        if len(filtered) == len(items):
            raise HTTPException(status_code=404, detail="Saved item not found")
        _write_saved(filtered)
        return {"status": "deleted", "count": len(filtered)}


CSV_HEADERS = {
    "en": ["Type", "Name", "Website / Source", "Price", "Match", "Matched Requirements", "Key Details", "Notes", "Link", "Saved At"],
    "zh": ["类型", "名称", "网站 / 来源", "价格", "匹配度", "符合的要求", "主要参数", "备注", "网址", "收藏时间"],
}
CSV_TYPE_LABELS = {
    "en": {"parts": "Machine Part", "machines": "Used Machine"},
    "zh": {"parts": "机器零件", "machines": "二手设备"},
}
CSV_PRICE_ON_REQUEST = {"en": "Price on request", "zh": "价格面议"}


@app.post("/api/export-csv")
async def api_export_csv(payload: ExportRequest) -> StreamingResponse:
    lang = "zh" if payload.lang == "zh" else "en"
    items = payload.items if payload.items else _load_saved()

    buffer = io.StringIO()
    buffer.write("\ufeff")  # BOM so Excel / Google Sheets show Chinese and symbols correctly
    writer = csv.writer(buffer)
    writer.writerow(CSV_HEADERS[lang])
    for item in items:
        specs = item.get("specs") or {}
        price = item.get("price") or (CSV_PRICE_ON_REQUEST[lang] if item.get("price_note") == "on_request" else "")
        writer.writerow(
            [
                CSV_TYPE_LABELS[lang].get(item.get("search_type", "parts"), ""),
                item.get("title", ""),
                item.get("supplier", "") or item.get("domain", ""),
                price,
                f"{item.get('match_score', 0)}%",
                ", ".join(item.get("matched_requirements") or []),
                " | ".join(f"{k}: {v}" for k, v in specs.items()),
                item.get("note", ""),
                item.get("url", ""),
                item.get("saved_at", ""),
            ]
        )

    filename = f"component-finder-{datetime.now().strftime('%Y%m%d-%H%M')}.csv"
    return StreamingResponse(
        io.BytesIO(buffer.getvalue().encode("utf-8")),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
