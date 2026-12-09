"""
Component Finder — FastAPI web server (v3).

Serves the bilingual (English / 中文), mobile-friendly UI and handles:
- Country-oriented live search + deep-listing scraping (/api/search)
- Capabilities check for Google Serper, Country Proxies & SMTP email (/api/capabilities)
- Built-in Ask Price Inquiry Agent: contact discovery, message drafting, SMTP send,
  and persistent inquiry tracking (/api/inquiry/prepare, /api/inquiry/send, /api/inquiries)
- Shared saved list with notes (/api/saved)
- Google Sheets / Excel compatible CSV export (/api/export-csv)
"""

from __future__ import annotations

import base64
import csv
import io
import json
import os
import secrets
import threading
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

import anyio
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from inquiry_agent import (
    build_quick_send_links,
    draft_price_inquiry,
    inspect_seller_contacts,
    send_inquiry_email,
)
from scraper import get_configured_capabilities, search_and_scrape

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
DATA_DIR = Path(os.environ.get("DATA_DIR", str(BASE_DIR)))
DATA_DIR.mkdir(parents=True, exist_ok=True)
SAVED_FILE = DATA_DIR / "saved_components.json"
INQUIRIES_FILE = DATA_DIR / "inquiries.json"
ACCESS_CODE = os.environ.get("APP_ACCESS_CODE", "").strip()

_saved_lock = threading.Lock()
_inquiry_lock = threading.Lock()

app = FastAPI(title="Component Finder", version="0.3.0")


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


# ---------------------------------------------------------------------------
# Request Schemas
# ---------------------------------------------------------------------------


class SearchRequest(BaseModel):
    component: str = Field(..., min_length=1, max_length=200)
    requirements: str = Field(default="", max_length=600)
    max_results: int = Field(default=8, ge=3, le=15)
    supplier_filter: str = Field(default="all", max_length=40)
    mode: str = Field(default="live", max_length=10)
    search_type: str = Field(default="parts", max_length=10)
    region: str = Field(default="global", max_length=10)
    country: str = Field(default="", max_length=10)


class SaveItemRequest(BaseModel):
    id: str = Field(..., max_length=80)
    search_type: str = "parts"
    country: str = "global"
    title: str = Field(..., max_length=300)
    supplier: str = ""
    domain: str = ""
    url: str = ""
    description: str = ""
    price: str = ""
    price_note: str = ""
    availability: str = ""
    specs: dict[str, str] = Field(default_factory=dict)
    contacts: dict[str, Any] = Field(default_factory=dict)
    matched_requirements: list[str] = Field(default_factory=list)
    unconfirmed_requirements: list[str] = Field(default_factory=list)
    match_score: int = 0
    is_sample: bool = False
    note: str = Field(default="", max_length=500)
    search_query: str = ""


class UpdateNoteRequest(BaseModel):
    note: str = Field(default="", max_length=500)


class InquiryPrepareRequest(BaseModel):
    title: str = Field(..., max_length=300)
    url: str = Field(default="", max_length=1000)
    supplier: str = Field(default="", max_length=200)
    search_type: str = Field(default="machines", max_length=20)
    country: str = Field(default="global", max_length=10)
    specs: dict[str, str] = Field(default_factory=dict)
    contacts: dict[str, Any] = Field(default_factory=dict)
    is_sample: bool = False
    inquiry_lang: str = Field(default="auto", max_length=20)
    topics: list[str] = Field(default_factory=lambda: ["price", "condition", "shipping"])
    custom_note: str = Field(default="", max_length=500)
    buyer_name: str = Field(default="", max_length=120)
    buyer_contact: str = Field(default="", max_length=200)
    buyer_country: str = Field(default="", max_length=120)
    scan_contacts: bool = True


class InquirySendOrLogRequest(BaseModel):
    id: str = ""
    item_id: str = ""
    title: str = Field(..., max_length=300)
    supplier: str = ""
    url: str = ""
    to_email: str = ""
    channel: str = Field(default="manual", max_length=30)  # smtp | mailto | whatsapp | portal_copy
    subject: str = Field(default="", max_length=300)
    message: str = Field(default="", max_length=4000)
    reply_to: str = Field(default="", max_length=200)
    send_via_smtp: bool = False
    status: str = Field(default="sent", max_length=30)
    quoted_price: str = Field(default="", max_length=120)
    note: str = Field(default="", max_length=500)


class InquiryUpdateRequest(BaseModel):
    status: str | None = Field(default=None, max_length=30)
    quoted_price: str | None = Field(default=None, max_length=120)
    note: str | None = Field(default=None, max_length=500)


class ExportRequest(BaseModel):
    items: list[dict[str, Any]] = Field(default_factory=list)
    lang: str = "en"


# ---------------------------------------------------------------------------
# JSON File Helpers
# ---------------------------------------------------------------------------


def _load_json_list(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def _write_json_list(path: Path, items: list[dict[str, Any]]) -> None:
    path.write_text(json.dumps(items, indent=2, ensure_ascii=False), encoding="utf-8")


# ---------------------------------------------------------------------------
# Core Routes
# ---------------------------------------------------------------------------


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/capabilities")
async def api_capabilities() -> dict[str, Any]:
    return get_configured_capabilities()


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
        payload.country,
    )


# ---------------------------------------------------------------------------
# Ask Price Inquiry Agent Routes
# ---------------------------------------------------------------------------


@app.post("/api/inquiry/prepare")
async def api_prepare_inquiry(payload: InquiryPrepareRequest) -> dict[str, Any]:
    def _work() -> dict[str, Any]:
        contacts = (
            inspect_seller_contacts(payload.url, payload.contacts, payload.country, payload.is_sample)
            if payload.scan_contacts
            else (payload.contacts or {})
        )
        draft = draft_price_inquiry(
            title=payload.title,
            url=payload.url,
            supplier=payload.supplier,
            specs=payload.specs,
            search_type=payload.search_type,
            inquiry_lang=payload.inquiry_lang,
            topics=payload.topics,
            custom_note=payload.custom_note,
            buyer_name=payload.buyer_name,
            buyer_contact=payload.buyer_contact,
            buyer_country=payload.buyer_country,
            listing_country=payload.country,
        )
        links = build_quick_send_links(contacts, draft["subject"], draft["message"])
        caps = get_configured_capabilities()
        return {
            "contacts": contacts,
            "draft": draft,
            "links": links,
            "smtp_ready": caps["smtp_email"],
        }

    return await anyio.to_thread.run_sync(_work)


@app.get("/api/inquiries")
async def api_list_inquiries() -> dict[str, Any]:
    return {"items": _load_json_list(INQUIRIES_FILE)}


@app.post("/api/inquiry/send")
async def api_send_or_log_inquiry(payload: InquirySendOrLogRequest) -> dict[str, Any]:
    smtp_result: dict[str, Any] = {"sent": False}
    channel = payload.channel

    if payload.send_via_smtp:
        if not payload.to_email.strip() or "@" not in payload.to_email:
            raise HTTPException(status_code=400, detail="Valid seller email address is required for auto-send.")
        smtp_result = await anyio.to_thread.run_sync(
            send_inquiry_email,
            payload.to_email,
            payload.subject,
            payload.message,
            payload.reply_to,
        )
        if not smtp_result.get("sent"):
            return {"status": "smtp_failed", **smtp_result}
        channel = "smtp"

    record = {
        "id": payload.id or f"inq-{uuid.uuid4().hex[:10]}",
        "item_id": payload.item_id,
        "title": payload.title,
        "supplier": payload.supplier,
        "url": payload.url,
        "to_email": payload.to_email.strip(),
        "channel": channel,
        "subject": payload.subject,
        "message": payload.message,
        "status": payload.status or "sent",
        "quoted_price": payload.quoted_price.strip(),
        "note": payload.note.strip(),
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
    }

    with _inquiry_lock:
        items = _load_json_list(INQUIRIES_FILE)
        existing_idx = next((i for i, x in enumerate(items) if x.get("id") == record["id"]), None)
        if existing_idx is not None:
            items[existing_idx] = record
        else:
            items.insert(0, record)
        _write_json_list(INQUIRIES_FILE, items)

    return {"status": "logged", "smtp_sent": bool(smtp_result.get("sent")), "item": record, "count": len(items)}


@app.patch("/api/inquiries/{inquiry_id}")
async def api_update_inquiry(inquiry_id: str, payload: InquiryUpdateRequest) -> dict[str, Any]:
    with _inquiry_lock:
        items = _load_json_list(INQUIRIES_FILE)
        for item in items:
            if item.get("id") == inquiry_id:
                if payload.status is not None:
                    item["status"] = payload.status
                if payload.quoted_price is not None:
                    item["quoted_price"] = payload.quoted_price.strip()
                if payload.note is not None:
                    item["note"] = payload.note.strip()
                _write_json_list(INQUIRIES_FILE, items)
                return {"status": "updated", "item": item}
    raise HTTPException(status_code=404, detail="Inquiry not found")


@app.delete("/api/inquiries/{inquiry_id}")
async def api_delete_inquiry(inquiry_id: str) -> dict[str, Any]:
    with _inquiry_lock:
        items = _load_json_list(INQUIRIES_FILE)
        filtered = [i for i in items if i.get("id") != inquiry_id]
        if len(filtered) == len(items):
            raise HTTPException(status_code=404, detail="Inquiry not found")
        _write_json_list(INQUIRIES_FILE, filtered)
        return {"status": "deleted", "count": len(filtered)}


# ---------------------------------------------------------------------------
# Saved List & CSV Export
# ---------------------------------------------------------------------------


@app.get("/api/saved")
async def api_list_saved() -> dict[str, Any]:
    return {"items": _load_json_list(SAVED_FILE)}


@app.post("/api/saved")
async def api_save_item(payload: SaveItemRequest) -> dict[str, Any]:
    record = payload.model_dump()
    record["saved_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")
    with _saved_lock:
        items = _load_json_list(SAVED_FILE)
        for idx, existing in enumerate(items):
            if existing.get("id") == record["id"] or (record["url"] and existing.get("url") == record["url"]):
                record["note"] = record["note"] or existing.get("note", "")
                items[idx] = record
                _write_json_list(SAVED_FILE, items)
                return {"status": "updated", "item": record, "count": len(items)}
        items.insert(0, record)
        _write_json_list(SAVED_FILE, items)
        return {"status": "saved", "item": record, "count": len(items)}


@app.patch("/api/saved/{item_id}")
async def api_update_note(item_id: str, payload: UpdateNoteRequest) -> dict[str, Any]:
    with _saved_lock:
        items = _load_json_list(SAVED_FILE)
        for item in items:
            if item.get("id") == item_id:
                item["note"] = payload.note.strip()
                _write_json_list(SAVED_FILE, items)
                return {"status": "updated", "item": item}
    raise HTTPException(status_code=404, detail="Saved item not found")


@app.delete("/api/saved/{item_id}")
async def api_delete_saved(item_id: str) -> dict[str, Any]:
    with _saved_lock:
        items = _load_json_list(SAVED_FILE)
        filtered = [i for i in items if i.get("id") != item_id]
        if len(filtered) == len(items):
            raise HTTPException(status_code=404, detail="Saved item not found")
        _write_json_list(SAVED_FILE, filtered)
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
    items = payload.items if payload.items else _load_json_list(SAVED_FILE)

    buffer = io.StringIO()
    buffer.write("\ufeff")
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
