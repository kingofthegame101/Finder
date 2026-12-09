"""
Web search and scraper for machine parts AND used (second-hand) machines.

Uses only the Python standard library (urllib, html.parser, json, re, concurrent.futures)
so it runs on any Python 3.10+ installation and deploys easily to cloud hosts.

Results are returned with language-neutral codes (availability, price_note, notice_code)
so the frontend can display them in English or Chinese.
"""

from __future__ import annotations

import html
import json
import re
import ssl
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from html.parser import HTMLParser
from typing import Any

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)

BLOCKED_DOMAINS = {
    "duckduckgo.com",
    "google.com",
    "youtube.com",
    "youtu.be",
    "facebook.com",
    "instagram.com",
    "tiktok.com",
    "twitter.com",
    "x.com",
    "pinterest.com",
    "linkedin.com",
    "reddit.com",
}

PART_SITE_FILTERS: dict[str, str] = {
    "all": "",
    "mcmaster": "site:mcmaster.com",
    "misumi": "site:misumi-ec.com",
    "rs": "site:rs-online.com",
    "digikey": "site:digikey.com",
    "mouser": "site:mouser.com",
    "grainger": "site:grainger.com",
    "festo": "site:festo.com",
    "skf": "site:skf.com",
    "1688": "site:1688.com",
    "made_in_china": "site:made-in-china.com",
}

MACHINE_SITE_FILTERS: dict[str, str] = {
    "all": "",
    "machineseeker": "site:machineseeker.com",
    "machinio": "site:machinio.com",
    "exapro": "site:exapro.com",
    "surplusrecord": "site:surplusrecord.com",
    "gallus": "site:gallus-group.com",
    "1688": "site:1688.com",
    "made_in_china": "site:made-in-china.com",
    "alibaba": "site:alibaba.com",
}

# ---------------------------------------------------------------------------
# Specification extraction patterns
# ---------------------------------------------------------------------------

PART_SPEC_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("Voltage", re.compile(r"\b(\d+(?:\.\d+)?\s*(?:-\s*\d+(?:\.\d+)?)?\s*V(?:DC|AC)?)\b", re.I)),
    ("Current", re.compile(r"\b(\d+(?:\.\d+)?\s*(?:mA|A))\b")),
    ("Power", re.compile(r"\b(\d+(?:\.\d+)?\s*(?:kW|W|HP))\b", re.I)),
    ("Speed", re.compile(r"\b(\d{2,6}(?:,\d{3})?\s*RPM)\b", re.I)),
    ("Torque", re.compile(r"\b(\d+(?:\.\d+)?\s*(?:N·m|N\.m|Nm|kgf\.cm|oz-in))\b", re.I)),
    ("Pressure", re.compile(r"\b(\d+(?:\.\d+)?\s*(?:-\s*\d+(?:\.\d+)?)?\s*(?:MPa|bar|psi))\b", re.I)),
    ("IP Rating", re.compile(r"\b(IP\s*[0-6][0-9K])\b", re.I)),
    ("Thread", re.compile(r"\b(M\d{1,2}(?:\s*x\s*\d+(?:\.\d+)?)?)\b")),
    (
        "Dimensions",
        re.compile(
            r"\b(\d+(?:\.\d+)?\s*[x×]\s*\d+(?:\.\d+)?(?:\s*[x×]\s*\d+(?:\.\d+)?)?\s*(?:mm|cm|in|inch))\b",
            re.I,
        ),
    ),
    ("Bore / Diameter", re.compile(r"(?:bore|diameter|ID|OD|shaft|内径|直径)[\s:：]*(\d+(?:\.\d+)?\s*(?:mm|in))", re.I)),
    ("Temperature", re.compile(r"(-?\d+\s*(?:to|~|-)\s*\+?\d+\s*°?\s*[CF])", re.I)),
    (
        "Material",
        re.compile(
            r"(stainless steel(?:\s*304|\s*316)?|chrome steel|carbon steel|aluminum|aluminium|brass|bronze|nylon|PTFE|ceramic|cast iron|不锈钢|铝合金|黄铜|铸铁)",
            re.I,
        ),
    ),
]

_YEAR = r"(19[7-9]\d|20[0-2]\d)"
MACHINE_SPEC_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "Year",
        re.compile(
            r"(?:year\s*of\s*(?:manufacture|construction)|manufacturing\s*year|production\s*year|year\s*built|"
            r"built\s*in|baujahr|出厂年份|生产年份|年份|year)\s*[:：\-]?\s*" + _YEAR
            + r"|\(" + _YEAR + r"\)|" + _YEAR + r"\s*年",
            re.I,
        ),
    ),
    (
        "Colours / Print Units",
        re.compile(
            r"(?<![\d.])(\d{1,2}\s*-?\s*(?:colou?rs?|print(?:ing)?\s*(?:units?|stations?)|farben)\b|\d{1,2}\s*色)",
            re.I,
        ),
    ),
    (
        "Web Width",
        re.compile(
            r"(?:web\s*width|max\.?\s*web(?:\s*width)?|print(?:ing)?\s*width|bahnbreite|幅宽|印刷宽度)\s*[:：\-]?\s*(\d{2,4}\s*mm)",
            re.I,
        ),
    ),
    ("Print Speed", re.compile(r"(\d{2,3}\s*(?:m|meters|metres|米)\s*/\s*(?:min|分钟))", re.I)),
    (
        "Drying System",
        re.compile(
            r"\b(UV(?:[\s-]?LED|\s*(?:drying|curing|dryers?|lamps?))?|IR\s*drying|hot[\s-]air\s*drying)\b", re.I
        ),
    ),
    (
        "Die-cutting",
        re.compile(r"\b(\d\s*(?:x\s*)?die[\s-]?cut(?:ting)?\s*(?:stations?|units?))\b", re.I),
    ),
    (
        "Condition",
        re.compile(
            r"(second[\s-]?hand|refurbished|reconditioned|overhauled|excellent\s+condition|very\s+good\s+condition|"
            r"good\s+condition|working\s+condition|under\s+power|in\s+production|九成新|八成新|翻新)",
            re.I,
        ),
    ),
    (
        "Location",
        re.compile(r"(?:machine\s*location|location|located\s*in|standort|所在地|设备位置)\s*[:：]\s*([^|•;:：]{2,30})", re.I),
    ),
    ("Running Hours", re.compile(r"(\d{1,3}(?:[,.]\d{3})*\s*(?:operating\s*|running\s*)?(?:hours|hrs))\b", re.I)),
]

PRICE_PATTERN = re.compile(
    r"(?:US\s*\$|USD\s*|\$|€|EUR\s*|£|GBP\s*|CNY\s*|RMB\s*|¥|￥|JPY\s*|₫|VND\s*)\s?\d{1,3}(?:[,.]\d{3})*(?:[.,]\d{1,2})?(?:\s*万)?"
)
CN_PRICE_PATTERN = re.compile(r"(\d+(?:\.\d+)?\s*万?\s*元)")
PRICE_ON_REQUEST_PATTERN = re.compile(
    r"(price\s+on\s+request|price\s+upon\s+request|request\s+(?:a\s+)?price|\bPOA\b|preis\s+auf\s+anfrage|价格面议|面议|电议)",
    re.I,
)

# Chinese / English requirement synonyms so Chinese input can still match English pages
REQUIREMENT_SYNONYMS: dict[str, list[str]] = {
    "不锈钢": ["stainless steel", "stainless"],
    "铝": ["aluminum", "aluminium"],
    "黄铜": ["brass"],
    "防水": ["waterproof", "ip67", "ip68", "ip65"],
    "密封": ["sealed", "2rs", "seal"],
    "模切": ["die-cut", "die cut", "diecut", "die-cutting", "die cutting"],
    "烫金": ["hot foil", "foil stamping", "hot-foil"],
    "冷烫": ["cold foil"],
    "丝印": ["screen printing", "rotary screen", "screen unit"],
    "柔印": ["flexo", "flexographic"],
    "凸版": ["letterpress"],
    "伺服": ["servo"],
    "二手": ["used", "second hand", "second-hand", "pre-owned"],
    "欧洲": ["europe", "germany", "italy", "spain", "france", "netherlands", "switzerland", "belgium", "uk"],
    "德国": ["germany", "deutschland"],
    "意大利": ["italy"],
    "瑞士": ["switzerland"],
    "中国": ["china"],
    "越南": ["vietnam", "viet nam"],
    "die-cut": ["die cut", "diecut", "die-cutting", "模切"],
    "die cut": ["die-cut", "diecut", "die-cutting", "模切"],
    "used": ["second hand", "second-hand", "pre-owned", "二手"],
}

_COLOUR_REQ = re.compile(r"^(\d{1,2})\s*-?\s*(?:colou?rs?|色组?|farben|print\s*units?)$", re.I)


def _ssl_context() -> ssl.SSLContext:
    return ssl.create_default_context()


def _clean_text(value: str) -> str:
    text = html.unescape(value or "")
    return re.sub(r"\s+", " ", text).strip()


def _extract_domain(url: str) -> str:
    try:
        host = urllib.parse.urlparse(url).netloc.lower()
        return re.sub(r"^www\.", "", host)
    except Exception:
        return ""


def _first_group(match: re.Match[str]) -> str:
    for group in match.groups():
        if group:
            return _clean_text(group)
    return _clean_text(match.group(0))


def _normalize_units(text: str) -> str:
    """Lowercase and normalize spacing between numbers and units ('20 mm' -> '20mm', '8-colour' -> '8colour')."""
    lowered = text.lower()
    lowered = re.sub(r"(\d)\s*-\s*([a-z%°\u4e00-\u9fff])", r"\1\2", lowered)
    lowered = re.sub(r"(\d)\s+([a-z%°\u4e00-\u9fff])", r"\1\2", lowered)
    lowered = re.sub(r"\bip\s+(\d{2}k?)\b", r"ip\1", lowered)
    return lowered


def _squash(text: str) -> str:
    return re.sub(r"[\s\-_/]+", "", text)


def _parse_requirements(requirements_text: str) -> list[str]:
    if not requirements_text.strip():
        return []
    parts = re.split(r"[,;，；、\n]+", requirements_text)
    cleaned: list[str] = []
    seen: set[str] = set()
    for part in parts:
        item = part.strip()
        if item and item.lower() not in seen:
            cleaned.append(item)
            seen.add(item.lower())
    return cleaned


def _expand_requirement(req: str) -> list[str]:
    """Returns normalized alternative phrasings (incl. Chinese/English synonyms) for one requirement."""
    base = _normalize_units(req.strip())
    candidates = {base}
    colour = _COLOUR_REQ.match(req.strip())
    if colour:
        n = colour.group(1)
        candidates.update({f"{n}colour", f"{n}color", f"{n}色", f"{n}farben", f"{n}print"})
    for key, alts in REQUIREMENT_SYNONYMS.items():
        if key in base:
            for alt in alts:
                candidates.add(_normalize_units(base.replace(key, alt)))
                candidates.add(_normalize_units(alt))
    return [c for c in candidates if c]


def _evaluate_requirements(requirements: list[str], searchable_text: str) -> tuple[list[str], list[str], int]:
    if not requirements:
        return [], [], 100
    norm_haystack = _normalize_units(searchable_text)
    squashed_haystack = _squash(norm_haystack)
    matched: list[str] = []
    unconfirmed: list[str] = []

    for req in requirements:
        hit = False
        for candidate in _expand_requirement(req):
            if candidate in norm_haystack or (len(candidate) >= 4 and _squash(candidate) in squashed_haystack):
                hit = True
                break
            tokens = [t for t in re.split(r"[\s/\-_]+", candidate) if len(t) >= 2]
            if len(tokens) > 1 and all(t in norm_haystack for t in tokens):
                hit = True
                break
        (matched if hit else unconfirmed).append(req)

    score = int(round((len(matched) / len(requirements)) * 100))
    return matched, unconfirmed, score


def _relevance(component: str, text: str) -> int:
    """How strongly the page mentions the searched item itself (handles 'EM 280' vs 'EM280')."""
    norm = _normalize_units(text)
    comp_norm = _normalize_units(component)
    comp_squashed = _squash(comp_norm)
    if comp_squashed and comp_squashed in _squash(norm):
        return 100
    tokens = [t for t in re.split(r"[\s,;/\-_]+", comp_norm) if len(t) >= 2]
    if not tokens:
        return 50
    hits = sum(1 for t in tokens if re.search(rf"(?<![a-z0-9]){re.escape(t)}(?![a-z0-9])", norm))
    # Exact model name not found: cap so exact matches (e.g. "EM 280" vs "EM 410") rank first
    return int(round(hits / len(tokens) * 80))


def _rank_score(match_score: int, relevance: int) -> int:
    return int(round(match_score * 0.55 + relevance * 0.45))


# ---------------------------------------------------------------------------
# HTML parsers
# ---------------------------------------------------------------------------


class _DDGResultParser(HTMLParser):
    """Parses DuckDuckGo HTML search results (html.duckduckgo.com/html/)."""

    def __init__(self) -> None:
        super().__init__()
        self.results: list[dict[str, str]] = []
        self._in_title_link = False
        self._in_snippet = False
        self._current: dict[str, str] | None = None
        self._buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = dict(attrs)
        cls = attr_map.get("class") or ""
        if tag == "a" and "result__a" in cls:
            self._current = {"url": _unwrap_ddg_url(attr_map.get("href") or ""), "title": "", "snippet": ""}
            self._in_title_link = True
            self._buf = []
        elif tag in ("a", "div", "span") and "result__snippet" in cls and self._current is not None:
            self._in_snippet = True
            self._buf = []

    def handle_endtag(self, tag: str) -> None:
        if self._in_title_link and tag == "a":
            self._in_title_link = False
            if self._current is not None:
                self._current["title"] = _clean_text("".join(self._buf))
                self.results.append(self._current)
        elif self._in_snippet and tag in ("a", "div", "span"):
            self._in_snippet = False
            if self._current is not None and not self._current["snippet"]:
                self._current["snippet"] = _clean_text("".join(self._buf))

    def handle_data(self, data: str) -> None:
        if self._in_title_link or self._in_snippet:
            self._buf.append(data)


def _unwrap_ddg_url(href: str) -> str:
    if href.startswith("//"):
        href = "https:" + href
    parsed = urllib.parse.urlparse(href)
    if "duckduckgo.com" in parsed.netloc and parsed.path.startswith("/l/"):
        uddg = urllib.parse.parse_qs(parsed.query).get("uddg")
        if uddg:
            return urllib.parse.unquote(uddg[0])
    return href


class _PageScraperParser(HTMLParser):
    """Extracts title, meta tags, JSON-LD, 2-column spec tables, definition lists, and visible text."""

    SKIP_TAGS = {"script", "style", "noscript", "svg", "iframe", "template"}

    def __init__(self) -> None:
        super().__init__()
        self.title = ""
        self.h1 = ""
        self.meta: dict[str, str] = {}
        self.json_ld_blocks: list[str] = []
        self.table_specs: list[tuple[str, str]] = []
        self.text_chunks: list[str] = []
        self._skip_depth = 0
        self._in_title = False
        self._in_h1 = False
        self._in_json_ld = False
        self._json_ld_buf: list[str] = []
        self._in_tr = False
        self._in_cell = False
        self._current_row: list[str] = []
        self._cell_buf: list[str] = []
        self._in_dt = False
        self._in_dd = False
        self._last_dt = ""
        self._dl_buf: list[str] = []
        self._text_len = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        if tag == "script":
            if "ld+json" in attr_map.get("type", "").lower():
                self._in_json_ld = True
                self._json_ld_buf = []
            self._skip_depth += 1
            return
        if tag in self.SKIP_TAGS:
            self._skip_depth += 1
            return
        if self._skip_depth > 0:
            return
        if tag == "meta":
            key = (attr_map.get("property") or attr_map.get("name") or "").lower()
            content = attr_map.get("content", "")
            if key and content and key not in self.meta:
                self.meta[key] = _clean_text(content)
        elif tag == "title":
            self._in_title = True
        elif tag == "h1" and not self.h1:
            self._in_h1 = True
        elif tag == "tr":
            self._in_tr = True
            self._current_row = []
        elif tag in ("th", "td") and self._in_tr:
            self._in_cell = True
            self._cell_buf = []
        elif tag == "dt":
            self._in_dt = True
            self._dl_buf = []
        elif tag == "dd":
            self._in_dd = True
            self._dl_buf = []

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag == "script":
            if self._in_json_ld:
                self._in_json_ld = False
                self.json_ld_blocks.append("".join(self._json_ld_buf))
            if self._skip_depth > 0:
                self._skip_depth -= 1
            return
        if tag in self.SKIP_TAGS:
            if self._skip_depth > 0:
                self._skip_depth -= 1
            return
        if self._skip_depth > 0:
            return
        if tag == "title":
            self._in_title = False
        elif tag == "h1":
            self._in_h1 = False
        elif tag in ("th", "td") and self._in_cell:
            self._in_cell = False
            self._current_row.append(_clean_text("".join(self._cell_buf)))
        elif tag == "tr" and self._in_tr:
            self._in_tr = False
            if len(self._current_row) == 2:
                k, v = self._current_row
                if 2 <= len(k) <= 45 and 1 <= len(v) <= 90:
                    self.table_specs.append((k.rstrip(":："), v))
        elif tag == "dt" and self._in_dt:
            self._in_dt = False
            self._last_dt = _clean_text("".join(self._dl_buf)).rstrip(":：")
        elif tag == "dd" and self._in_dd:
            self._in_dd = False
            val = _clean_text("".join(self._dl_buf))
            if self._last_dt and 2 <= len(self._last_dt) <= 45 and 1 <= len(val) <= 90:
                self.table_specs.append((self._last_dt, val))
                self._last_dt = ""

    def handle_data(self, data: str) -> None:
        if self._in_json_ld:
            self._json_ld_buf.append(data)
            return
        if self._skip_depth > 0:
            return
        if self._in_title and not self.title:
            self.title += data
        if self._in_h1:
            self.h1 += data
        if self._in_cell:
            self._cell_buf.append(data)
        if self._in_dt or self._in_dd:
            self._dl_buf.append(data)
        if self._text_len < 15000:
            stripped = data.strip()
            if stripped:
                self.text_chunks.append(stripped)
                self._text_len += len(stripped) + 1


# ---------------------------------------------------------------------------
# Network helpers
# ---------------------------------------------------------------------------


class SearchBlockedError(Exception):
    """Raised when the search engine refuses automated requests (rate limit / bot check)."""


def _http_get(url: str, timeout: float = 7.0, max_bytes: int = 350_000, lang: str = "en-US,en;q=0.9") -> str:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": lang,
        },
    )
    with urllib.request.urlopen(req, timeout=timeout, context=_ssl_context()) as resp:
        raw = resp.read(max_bytes)
        charset = resp.headers.get_content_charset() or "utf-8"
        return raw.decode(charset, errors="replace")


def _search_duckduckgo(query: str, max_results: int, region: str = "global") -> list[dict[str, str]]:
    params = {"q": query, "kl": "cn-zh" if region == "cn" else "wt-wt"}
    url = f"https://html.duckduckgo.com/html/?{urllib.parse.urlencode(params)}"
    lang = "zh-CN,zh;q=0.9,en;q=0.6" if region == "cn" else "en-US,en;q=0.9"
    body = _http_get(url, timeout=8.0, max_bytes=400_000, lang=lang)
    parser = _DDGResultParser()
    parser.feed(body)

    if not parser.results and "anomaly" in body.lower():
        raise SearchBlockedError("Search engine is temporarily refusing automated requests")

    cleaned: list[dict[str, str]] = []
    seen_urls: set[str] = set()
    for item in parser.results:
        link = item.get("url", "")
        if not link.startswith(("http://", "https://")):
            continue
        domain = _extract_domain(link)
        if not domain or any(domain == b or domain.endswith("." + b) for b in BLOCKED_DOMAINS):
            continue
        if link in seen_urls:
            continue
        seen_urls.add(link)
        cleaned.append(item)
        if len(cleaned) >= max_results:
            break
    return cleaned


def _extract_json_ld_product(blocks: list[str]) -> dict[str, Any]:
    """Extracts Product / Vehicle-like metadata from JSON-LD blocks."""
    found: dict[str, Any] = {}

    def walk(node: Any) -> None:
        if isinstance(node, list):
            for item in node:
                walk(item)
            return
        if not isinstance(node, dict):
            return
        node_type = node.get("@type")
        types = node_type if isinstance(node_type, list) else [node_type]
        if any(isinstance(t, str) and t.lower() in ("product", "individualproduct", "offer") for t in types):
            if node.get("name") and not found.get("name"):
                found["name"] = _clean_text(str(node["name"]))
            if node.get("description") and not found.get("description"):
                found["description"] = _clean_text(str(node["description"]))
            for key in ("sku", "mpn"):
                if node.get(key) and not found.get(key):
                    found[key] = _clean_text(str(node[key]))
            brand = node.get("brand")
            if isinstance(brand, dict) and brand.get("name"):
                found["brand"] = _clean_text(str(brand["name"]))
            elif isinstance(brand, str):
                found["brand"] = _clean_text(brand)

            image = node.get("image")
            if isinstance(image, list) and image:
                first = image[0]
                found.setdefault("image", first.get("url", "") if isinstance(first, dict) else str(first))
            elif isinstance(image, dict) and image.get("url"):
                found.setdefault("image", str(image["url"]))
            elif isinstance(image, str):
                found.setdefault("image", image)

            offers = node.get("offers")
            offer = offers[0] if isinstance(offers, list) and offers else offers
            if isinstance(offer, dict):
                price = offer.get("price") or offer.get("lowPrice")
                currency = offer.get("priceCurrency", "")
                if price is not None and str(price).strip() and str(price) != "0":
                    found["price"] = f"{currency} {price}".strip()
                avail = str(offer.get("availability", ""))
                if "InStock" in avail:
                    found["availability"] = "in_stock"
                elif "OutOfStock" in avail:
                    found["availability"] = "out_of_stock"
                elif "PreOrder" in avail:
                    found["availability"] = "pre_order"

            props = node.get("additionalProperty")
            if isinstance(props, list):
                extra: dict[str, str] = found.setdefault("specs", {})
                for p in props:
                    if isinstance(p, dict) and p.get("name") and p.get("value") is not None:
                        k, v = _clean_text(str(p["name"])), _clean_text(str(p["value"]))
                        if k and v and len(extra) < 12:
                            extra[k] = v
        for v in node.values():
            if isinstance(v, (dict, list)):
                walk(v)

    for raw in blocks:
        try:
            walk(json.loads(raw))
        except Exception:
            continue
    return found


def _detect_price(text: str) -> tuple[str, str]:
    """Returns (price, price_note). price_note is 'on_request' when the seller hides the price."""
    pm = PRICE_PATTERN.search(text)
    if pm:
        return _clean_text(pm.group(0)), ""
    cm = CN_PRICE_PATTERN.search(text)
    if cm:
        return _clean_text(cm.group(1)), ""
    if PRICE_ON_REQUEST_PATTERN.search(text):
        return "", "on_request"
    return "", ""


def _scrape_single_result(
    search_item: dict[str, str],
    requirements: list[str],
    component: str,
    search_type: str,
) -> dict[str, Any]:
    url = search_item["url"]
    domain = _extract_domain(url)
    fallback_title = search_item.get("title") or domain
    fallback_snippet = search_item.get("snippet") or ""
    patterns = MACHINE_SPEC_PATTERNS if search_type == "machines" else PART_SPEC_PATTERNS
    max_specs = 14 if search_type == "machines" else 12

    scrape_status = "scraped"
    title = fallback_title
    description = fallback_snippet
    specs: dict[str, str] = {}
    price, price_note, availability, brand, part_number, image_url = "", "", "", "", "", ""
    full_text = f"{fallback_title} {fallback_snippet}"

    try:
        body = _http_get(url, timeout=6.0, max_bytes=300_000)
        parser = _PageScraperParser()
        parser.feed(body)
        ld = _extract_json_ld_product(parser.json_ld_blocks)

        title = (
            ld.get("name")
            or parser.meta.get("og:title")
            or _clean_text(parser.h1)
            or _clean_text(parser.title)
            or fallback_title
        )[:160]
        description = (
            ld.get("description") or parser.meta.get("og:description") or parser.meta.get("description") or fallback_snippet
        )[:320]

        brand = ld.get("brand", "")
        part_number = ld.get("mpn") or ld.get("sku") or ""
        price = ld.get("price", "")
        availability = ld.get("availability", "")
        image_url = ld.get("image") or parser.meta.get("og:image") or ""
        if image_url.startswith("//"):
            image_url = "https:" + image_url
        elif image_url.startswith("/"):
            p = urllib.parse.urlparse(url)
            image_url = f"{p.scheme}://{p.netloc}{image_url}"

        for k, v in (ld.get("specs") or {}).items():
            specs[k] = v
        for k, v in parser.table_specs:
            if len(specs) >= max_specs:
                break
            if k not in specs and not any(s in k.lower() for s in ("cookie", "privacy", "javascript", "menu", "cart", "login")):
                specs[k] = v

        visible_text = " ".join(parser.text_chunks)
        full_text = (
            f"{title} {description} {fallback_snippet} "
            + " ".join(f"{k} {v}" for k, v in specs.items())
            + " "
            + visible_text
        )

        for label, pattern in patterns:
            if len(specs) >= max_specs:
                break
            if any(label.lower() in existing.lower() for existing in specs):
                continue
            m = pattern.search(full_text)
            if m:
                specs[label] = _first_group(m)

        if not price:
            price, price_note = _detect_price(f"{fallback_snippet} {description} {visible_text[:4000]}")

    except Exception:
        scrape_status = "summary_only"
        for label, pattern in patterns:
            m = pattern.search(full_text)
            if m and len(specs) < 8:
                specs[label] = _first_group(m)
        price, price_note = _detect_price(full_text)

    if part_number and "Part Number" not in specs:
        specs = {"Part Number": part_number, **specs}
    if brand and "Brand" not in specs:
        specs = {"Brand": brand, **specs}

    matched, unconfirmed, match_score = _evaluate_requirements(requirements, full_text)
    relevance = _relevance(component, f"{title} {description} {fallback_title} {fallback_snippet} {full_text[:3000]}")

    return {
        "id": f"live-{abs(hash(url)) % 10_000_000}",
        "search_type": search_type,
        "title": title,
        "supplier": brand or domain,
        "domain": domain,
        "url": url,
        "description": description,
        "price": price,
        "price_note": price_note,
        "availability": availability or scrape_status,
        "image": image_url,
        "specs": specs,
        "matched_requirements": matched,
        "unconfirmed_requirements": unconfirmed,
        "match_score": match_score,
        "relevance": relevance,
        "rank_score": _rank_score(match_score, relevance),
        "scrape_status": scrape_status,
        "is_sample": False,
    }


# ---------------------------------------------------------------------------
# Sample (demo) data — clearly flagged with is_sample=True in the UI
# ---------------------------------------------------------------------------


def _demo_parts_catalog() -> list[dict[str, Any]]:
    return [
        {
            "id": "demo-6204-2rs-ss",
            "title": "6204-2RS Stainless Steel Deep Groove Ball Bearing (20x47x14 mm)",
            "supplier": "SKF",
            "domain": "skf.com",
            "url": "https://www.skf.com/group/products/rolling-bearings/ball-bearings/deep-groove-ball-bearings",
            "description": "Corrosion-resistant 440C stainless steel deep groove ball bearing with double rubber seals (2RS).",
            "price": "$14.80",
            "availability": "in_stock",
            "specs": {
                "Part Number": "W 6204-2RS1",
                "Bore / Diameter": "20 mm (ID) × 47 mm (OD)",
                "Width": "14 mm",
                "Material": "Stainless Steel 440C",
                "Sealing": "Double Rubber Sealed (2RS)",
                "Speed": "9,500 RPM",
            },
        },
        {
            "id": "demo-6204-zz-nsk",
            "title": "NSK 6204ZZ Shielded Radial Ball Bearing — 20mm Bore, Chrome Steel",
            "supplier": "MISUMI",
            "domain": "us.misumi-ec.com",
            "url": "https://us.misumi-ec.com/",
            "description": "High-speed double metal-shielded 6204 bearing for motors, conveyors, and general machinery.",
            "price": "$8.45",
            "availability": "in_stock",
            "specs": {
                "Part Number": "6204ZZCM",
                "Bore / Diameter": "20 mm (ID) × 47 mm (OD)",
                "Width": "14 mm",
                "Material": "Chrome Steel (52100)",
                "Sealing": "Double Metal Shield (ZZ)",
                "Speed": "15,000 RPM",
            },
        },
        {
            "id": "demo-nema23-motor",
            "title": "NEMA 23 Bipolar Stepper Motor — 24V-48V, 2.8 Nm, 8mm Shaft",
            "supplier": "StepperOnline",
            "domain": "omc-stepperonline.com",
            "url": "https://www.omc-stepperonline.com/",
            "description": "High-torque 2-phase NEMA 23 stepper motor for CNC routers, feeders, and linear actuators.",
            "price": "$34.90",
            "availability": "in_stock",
            "specs": {
                "Part Number": "23HE45-4204S",
                "Voltage": "24V - 48V DC",
                "Current": "4.2 A",
                "Torque": "2.8 Nm",
                "Dimensions": "57 × 57 × 113 mm",
                "Shaft": "8 mm D-Cut",
            },
        },
        {
            "id": "demo-prox-m12",
            "title": "M12 Inductive Proximity Sensor — 24V DC, IP67 Waterproof, PNP NO",
            "supplier": "RS Components",
            "domain": "rs-online.com",
            "url": "https://www.rs-online.com/",
            "description": "Flush-mount M12 stainless-steel proximity switch with 4 mm sensing distance, IP67.",
            "price": "$26.50",
            "availability": "in_stock",
            "specs": {
                "Part Number": "E2E-X4MD1-M1G",
                "Thread": "M12 × 1",
                "Voltage": "12V - 24V DC",
                "IP Rating": "IP67",
                "Sensing Distance": "4 mm",
                "Material": "Stainless Steel",
            },
        },
        {
            "id": "demo-pneumatic-cyl",
            "title": "ISO 15552 Double-Acting Pneumatic Cylinder — 40mm Bore, 100mm Stroke",
            "supplier": "Festo",
            "domain": "festo.com",
            "url": "https://www.festo.com/",
            "description": "Adjustable cushioning air cylinder with magnetic piston, anodized aluminum barrel.",
            "price": "$68.00",
            "availability": "in_stock",
            "specs": {
                "Part Number": "DSBC-40-100-PPVA-N3",
                "Bore / Diameter": "40 mm",
                "Stroke": "100 mm",
                "Pressure": "0.6 - 10 bar",
                "Material": "Aluminum",
            },
        },
    ]


def _demo_machines_catalog() -> list[dict[str, Any]]:
    return [
        {
            "id": "demo-em280-2004",
            "title": "Gallus EM 280 — 8-Colour UV Flexo Label Press (2004)",
            "supplier": "Machineseeker",
            "domain": "machineseeker.com",
            "url": "https://www.machineseeker.com/",
            "description": "Narrow-web label press, 8 flexo print units with UV curing, 2 die-cut stations, cold foil. Under power, can be inspected.",
            "price": "€ 95,000",
            "availability": "demo",
            "specs": {
                "Year": "2004",
                "Colours / Print Units": "8 colours",
                "Web Width": "280 mm",
                "Drying System": "UV curing",
                "Die-cutting": "2 die-cut stations",
                "Condition": "Under power",
                "Location": "Germany",
            },
        },
        {
            "id": "demo-em280-1998",
            "title": "Gallus EM 280 — 6-Colour Flexo with Hot Foil & Die-Cut (1998)",
            "supplier": "Exapro",
            "domain": "exapro.com",
            "url": "https://www.exapro.com/",
            "description": "Used Gallus EM 280 with 6 print units, hot foil unit, die-cutting station and matrix rewind. Price on request.",
            "price": "",
            "price_note": "on_request",
            "availability": "demo",
            "specs": {
                "Year": "1998",
                "Colours / Print Units": "6 colours",
                "Web Width": "280 mm",
                "Drying System": "UV drying",
                "Condition": "Working condition",
                "Location": "Italy",
            },
        },
        {
            "id": "demo-em280-2007",
            "title": "Gallus EM 280 — 10-Colour with Rotary Screen Unit (2007)",
            "supplier": "Machinio",
            "domain": "machinio.com",
            "url": "https://www.machinio.com/",
            "description": "10 print units including rotary screen, UV-LED retrofit, turret rewinder. Excellent condition, still in production.",
            "price": "US$ 165,000",
            "availability": "demo",
            "specs": {
                "Year": "2007",
                "Colours / Print Units": "10 colours",
                "Web Width": "280 mm",
                "Drying System": "UV-LED",
                "Condition": "Excellent condition",
                "Location": "Spain",
            },
        },
        {
            "id": "demo-em280-cn",
            "title": "二手 Gallus EM 280 8色 UV 标签印刷机 (2003)",
            "supplier": "1688",
            "domain": "1688.com",
            "url": "https://www.1688.com/",
            "description": "二手 Gallus EM280 8色柔版标签印刷机，UV 干燥，带模切，九成新，可上门看机。",
            "price": "¥ 420,000",
            "availability": "demo",
            "specs": {
                "Year": "2003",
                "Colours / Print Units": "8色",
                "Web Width": "280 mm",
                "Drying System": "UV",
                "Condition": "九成新",
                "Location": "广东 东莞",
            },
        },
        {
            "id": "demo-em410-2006",
            "title": "Gallus EM 410 — 8-Colour Narrow Web Press (2006)",
            "supplier": "Surplus Record",
            "domain": "surplusrecord.com",
            "url": "https://www.surplusrecord.com/",
            "description": "Wider sister model of the EM 280. 8 colours, UV, 2 die-cut stations, laminating unit.",
            "price": "US$ 120,000",
            "availability": "demo",
            "specs": {
                "Year": "2006",
                "Colours / Print Units": "8 colours",
                "Web Width": "410 mm",
                "Drying System": "UV curing",
                "Location": "USA",
            },
        },
        {
            "id": "demo-ecs340-2012",
            "title": "Gallus ECS 340 — 8-Colour Servo Label Press (2012)",
            "supplier": "Gallus Pre-owned",
            "domain": "gallus-group.com",
            "url": "https://www.gallus-group.com/",
            "description": "Manufacturer-checked pre-owned press. Servo driven, 8 colours, UV, die-cutting. Price on request.",
            "price": "",
            "price_note": "on_request",
            "availability": "demo",
            "specs": {
                "Year": "2012",
                "Colours / Print Units": "8 colours",
                "Web Width": "340 mm",
                "Drying System": "UV curing",
                "Condition": "Refurbished",
                "Location": "Switzerland",
            },
        },
    ]


def _run_demo_search(component: str, requirements: list[str], max_results: int, search_type: str) -> list[dict[str, Any]]:
    catalog = _demo_machines_catalog() if search_type == "machines" else _demo_parts_catalog()
    scored: list[dict[str, Any]] = []
    for item in catalog:
        searchable = (
            f"{item['title']} {item['description']} {item['supplier']} "
            + " ".join(f"{k} {v}" for k, v in item["specs"].items())
        )
        matched, unconfirmed, req_score = _evaluate_requirements(requirements, searchable)
        relevance = _relevance(component, searchable)
        enriched = {
            "price_note": "",
            "image": "",
            "search_type": search_type,
            "scrape_status": "demo",
            "is_sample": True,
            **item,
            "matched_requirements": matched,
            "unconfirmed_requirements": unconfirmed,
            "match_score": req_score,
            "relevance": relevance,
            "rank_score": _rank_score(req_score, relevance),
        }
        scored.append(enriched)
    scored.sort(key=lambda r: r["rank_score"], reverse=True)
    return scored[:max_results]


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------


def _build_query(component: str, requirements: list[str], search_type: str, region: str, site_clause: str) -> str:
    parts: list[str] = []
    if search_type == "machines":
        parts += (["二手", component, "出售"] if region == "cn" else ["used", component, "for sale"])
    else:
        parts += [component, "规格 参数" if region == "cn" else "specifications"]
    if requirements:
        parts.append(" ".join(requirements[:4]))
    if site_clause:
        parts.append(site_clause)
    return " ".join(p for p in parts if p).strip()


def search_and_scrape(
    component: str,
    requirements_text: str = "",
    max_results: int = 8,
    supplier_filter: str = "all",
    mode: str = "live",
    search_type: str = "parts",
    region: str = "global",
) -> dict[str, Any]:
    """Searches the web for machine parts or used machines and scrapes each result page."""
    started = time.perf_counter()
    component = component.strip()
    search_type = "machines" if search_type == "machines" else "parts"
    region = "cn" if region == "cn" else "global"
    requirements = _parse_requirements(requirements_text)
    max_results = max(3, min(max_results, 15))

    def demo_response(notice_code: str, detail: str = "") -> dict[str, Any]:
        return {
            "query": component,
            "requirements": requirements,
            "search_type": search_type,
            "mode_used": "demo" if notice_code == "demo_mode" else "demo_fallback",
            "notice_code": notice_code,
            "notice_detail": detail,
            "elapsed_seconds": round(time.perf_counter() - started, 2),
            "results": _run_demo_search(component, requirements, max_results, search_type),
        }

    if mode == "demo":
        return demo_response("demo_mode")

    filters = MACHINE_SITE_FILTERS if search_type == "machines" else PART_SITE_FILTERS
    site_clause = filters.get(supplier_filter, "")
    full_query = _build_query(component, requirements, search_type, region, site_clause)

    try:
        raw_links = _search_duckduckgo(full_query, max_results, region)
        if not raw_links and (site_clause or requirements):
            raw_links = _search_duckduckgo(_build_query(component, [], search_type, region, ""), max_results, region)
        if not raw_links:
            raw_links = _search_duckduckgo(component, max_results, region)
    except SearchBlockedError:
        return demo_response("fallback_blocked")
    except Exception as exc:
        return demo_response("fallback_error", exc.__class__.__name__)

    if not raw_links:
        return demo_response("fallback_empty")

    results: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=min(6, len(raw_links))) as pool:
        futures = {
            pool.submit(_scrape_single_result, item, requirements, component, search_type): idx
            for idx, item in enumerate(raw_links)
        }
        ordered: list[tuple[int, dict[str, Any]]] = []
        for fut in as_completed(futures):
            try:
                ordered.append((futures[fut], fut.result()))
            except Exception:
                continue
    ordered.sort(key=lambda pair: (-pair[1]["rank_score"], pair[0]))
    results = [item for _, item in ordered]

    return {
        "query": component,
        "requirements": requirements,
        "search_type": search_type,
        "search_query_sent": full_query,
        "mode_used": "live",
        "notice_code": "",
        "notice_detail": "",
        "elapsed_seconds": round(time.perf_counter() - started, 2),
        "results": results,
    }
