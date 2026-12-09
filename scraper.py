"""
Web search and scraper for machine parts AND used (second-hand) machines.

v3 upgrades:
1. Country-oriented search (Global, China, Germany/Europe, Japan, USA, Vietnam, Taiwan)
   with localized queries, Accept-Language headers, country marketplaces, and optional
   per-country proxy routing (PROXY_CN, PROXY_EU, PROXY_JP, PROXY_US, PROXY_VN, PROXY_TW, PROXY_ALL).
2. Multi-engine search (Serper.dev Google API when SERPER_API_KEY is set, plus DuckDuckGo
   and Bing HTML fallbacks) + deep-listing URL scoring that filters out generic homepages.
3. Automatic seller contact extraction (emails, phone/WhatsApp, WeChat, contact page links)
   for the built-in Ask Price Inquiry Agent.
"""

from __future__ import annotations

import html
import json
import os
import re
import ssl
import time
import urllib.error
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
    "bing.com",
    "microsoft.com",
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
    "wikipedia.org",
    "zhihu.com",
    "baidu.com",
}

GENERIC_PATH_SEGMENTS = {
    "",
    "en",
    "zh",
    "cn",
    "de",
    "ja",
    "jp",
    "vi",
    "vn",
    "us",
    "uk",
    "home",
    "index",
    "index.html",
    "index.htm",
    "index.php",
    "about",
    "contact",
    "login",
    "register",
}

# Country profiles for country-oriented search + proxy routing
COUNTRY_PROFILES: dict[str, dict[str, str]] = {
    "global": {
        "ddg_kl": "wt-wt",
        "serper_gl": "us",
        "serper_hl": "en",
        "bing_cc": "US",
        "accept_lang": "en-US,en;q=0.9",
        "used_prefix": "used",
        "used_suffix": "for sale",
        "part_suffix": "specifications",
        "proxy_env": "PROXY_ALL",
        "default_inquiry_lang": "en",
    },
    "cn": {
        "ddg_kl": "cn-zh",
        "serper_gl": "cn",
        "serper_hl": "zh-cn",
        "bing_cc": "CN",
        "accept_lang": "zh-CN,zh;q=0.9,en;q=0.6",
        "used_prefix": "二手",
        "used_suffix": "出售 转让 价格",
        "part_suffix": "规格 参数 报价",
        "proxy_env": "PROXY_CN",
        "default_inquiry_lang": "zh",
    },
    "eu": {
        "ddg_kl": "de-de",
        "serper_gl": "de",
        "serper_hl": "en",
        "bing_cc": "DE",
        "accept_lang": "en-GB,de-DE;q=0.8,en;q=0.7",
        "used_prefix": "used",
        "used_suffix": "for sale Europe Germany",
        "part_suffix": "specifications datasheet",
        "proxy_env": "PROXY_EU",
        "default_inquiry_lang": "en",
    },
    "jp": {
        "ddg_kl": "jp-jp",
        "serper_gl": "jp",
        "serper_hl": "ja",
        "bing_cc": "JP",
        "accept_lang": "ja-JP,ja;q=0.9,en;q=0.6",
        "used_prefix": "中古",
        "used_suffix": "販売 価格 Japan",
        "part_suffix": "仕様 価格",
        "proxy_env": "PROXY_JP",
        "default_inquiry_lang": "en",
    },
    "us": {
        "ddg_kl": "us-en",
        "serper_gl": "us",
        "serper_hl": "en",
        "bing_cc": "US",
        "accept_lang": "en-US,en;q=0.9",
        "used_prefix": "used",
        "used_suffix": "for sale USA",
        "part_suffix": "specifications price",
        "proxy_env": "PROXY_US",
        "default_inquiry_lang": "en",
    },
    "vn": {
        "ddg_kl": "wt-wt",
        "serper_gl": "vn",
        "serper_hl": "vi",
        "bing_cc": "VN",
        "accept_lang": "vi-VN,vi;q=0.9,en;q=0.7",
        "used_prefix": "bán máy cũ",
        "used_suffix": "used Vietnam",
        "part_suffix": "thông số giá",
        "proxy_env": "PROXY_VN",
        "default_inquiry_lang": "en",
    },
    "tw": {
        "ddg_kl": "tw-tzh",
        "serper_gl": "tw",
        "serper_hl": "zh-tw",
        "bing_cc": "TW",
        "accept_lang": "zh-TW,zh;q=0.9,en;q=0.6",
        "used_prefix": "二手 中古",
        "used_suffix": "出售 台灣",
        "part_suffix": "規格 價格",
        "proxy_env": "PROXY_TW",
        "default_inquiry_lang": "zh",
    },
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
    "machineseeker": "site:machineseeker.com OR site:maschinensucher.de",
    "machinio": "site:machinio.com",
    "exapro": "site:exapro.com",
    "surplusrecord": "site:surplusrecord.com",
    "presscity": "site:presscity.com",
    "machinepoint": "site:machinepoint.com",
    "gallus": "site:gallus-group.com",
    "1688": "site:1688.com",
    "made_in_china": "site:made-in-china.com",
    "alibaba": "site:alibaba.com",
}

# ---------------------------------------------------------------------------
# Specification & Contact extraction patterns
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
            r"built\s*in|baujahr|出厂年份|生产年份|年份|year)\s*[:：\-]?\s*"
            + _YEAR
            + r"|\("
            + _YEAR
            + r"\)|"
            + _YEAR
            + r"\s*年",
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
            r"\b(UV(?:[\s-]?LED|\s*(?:drying|curing|dryers?|lamps?))?|IR\s*drying|hot[\s-]air\s*drying)\b",
            re.I,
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
    r"(price\s+on\s+request|price\s+upon\s+request|request\s+(?:a\s+)?price|\bPOA\b|preis\s+auf\s+anfrage|价格面议|面议|电议|询价)",
    re.I,
)

EMAIL_REGEX = re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,10}\b")
IGNORED_EMAIL_SUFFIXES = (".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".js", ".css")
IGNORED_EMAIL_DOMAINS = {"example.com", "sentry.io", "wixpress.com", "schema.org", "w3.org", "yourdomain.com"}
PHONE_REGEX = re.compile(r"(?:(?:\+|00)\d{1,3}[\s\-().]{0,2})(?:\d[\s\-().]{0,2}){7,13}\d")
CN_MOBILE_REGEX = re.compile(r"(?:联系电话|电话|手机|Tel|Phone)[\s:：]*((?:\+?86[\s\-]?)?1[3-9]\d[\s\-]?\d{4}[\s\-]?\d{4})", re.I)
WECHAT_REGEX = re.compile(r"(?:微信|微信号|WeChat|VX)[\s:：号码ID]*([A-Za-z0-9_\-]{5,24})", re.I)
WHATSAPP_URL_REGEX = re.compile(r"(?:wa\.me/|api\.whatsapp\.com/send\?phone=)(\d{7,15})", re.I)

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
    "二手": ["used", "second hand", "second-hand", "pre-owned", "中古"],
    "欧洲": ["europe", "germany", "italy", "spain", "france", "netherlands", "switzerland", "belgium", "uk"],
    "德国": ["germany", "deutschland"],
    "意大利": ["italy"],
    "瑞士": ["switzerland"],
    "日本": ["japan"],
    "中国": ["china"],
    "台湾": ["taiwan"],
    "越南": ["vietnam", "viet nam"],
    "die-cut": ["die cut", "diecut", "die-cutting", "模切"],
    "die cut": ["die-cut", "diecut", "die-cutting", "模切"],
    "used": ["second hand", "second-hand", "pre-owned", "二手", "中古"],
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


def get_country_profile(country: str) -> dict[str, str]:
    return COUNTRY_PROFILES.get(country, COUNTRY_PROFILES["global"])


def get_proxy_for_country(country: str) -> str:
    """Returns configured proxy URL for the target country, falling back to PROXY_ALL if set."""
    profile = get_country_profile(country)
    specific = os.environ.get(profile["proxy_env"], "").strip()
    if specific:
        return specific
    return os.environ.get("PROXY_ALL", "").strip()


def get_configured_capabilities() -> dict[str, Any]:
    """Reports which optional integrations are active (without exposing secret values)."""
    proxies_active = [
        code for code, prof in COUNTRY_PROFILES.items() if code != "global" and os.environ.get(prof["proxy_env"], "").strip()
    ]
    return {
        "serper_search": bool(os.environ.get("SERPER_API_KEY", "").strip()),
        "smtp_email": bool(
            os.environ.get("SMTP_HOST", "").strip()
            and os.environ.get("SMTP_USER", "").strip()
            and os.environ.get("SMTP_PASS", "").strip()
        ),
        "global_proxy": bool(os.environ.get("PROXY_ALL", "").strip()),
        "country_proxies": proxies_active,
        "gemini_ai": bool(os.environ.get("GEMINI_API_KEY", "").strip()),
    }


# ---------------------------------------------------------------------------
# Deep-link URL evaluation (prevents returning bare homepages!)
# ---------------------------------------------------------------------------


def is_generic_homepage(url: str) -> bool:
    """True when a URL is just a website root homepage (e.g. https://www.exapro.com/ or /en/)."""
    try:
        parsed = urllib.parse.urlparse(url)
        segments = [seg.lower() for seg in parsed.path.split("/") if seg]
        if not segments and not parsed.query:
            return True
        if len(segments) == 1 and segments[0] in GENERIC_PATH_SEGMENTS and not parsed.query:
            return True
        return False
    except Exception:
        return True


def url_listing_depth_score(url: str, component: str = "") -> int:
    """Scores how likely a URL is a specific product/machine listing page (0..30)."""
    if is_generic_homepage(url):
        return 0
    try:
        parsed = urllib.parse.urlparse(url)
        path_lower = urllib.parse.unquote(parsed.path).lower()
        full_lower = (path_lower + "?" + urllib.parse.unquote(parsed.query).lower()).strip("?")
    except Exception:
        return 5

    score = 8
    segments = [s for s in path_lower.split("/") if s]
    if len(segments) >= 2:
        score += 6
    # Listing ID / product slug indicators
    if re.search(r"(/i-\d+|/p-\d+|/item/|/product/|/products/|/listing/|/machine/|/machines/|/offer/|/detail/|\d{4,})", full_lower):
        score += 10
    if path_lower.endswith((".html", ".htm", ".shtml")):
        score += 5
    # Model name present right inside the URL
    comp_tokens = [t for t in re.split(r"[\s\-_/]+", component.lower()) if len(t) >= 2]
    if comp_tokens and sum(1 for t in comp_tokens if t in full_lower) >= min(2, len(comp_tokens)):
        score += 8
    # Penalize generic search/category index pages slightly vs direct item pages
    if any(k in full_lower for k in ("/category/", "/categories/", "/tags/", "/blog/", "/news/")):
        score -= 6
    return max(1, min(score, 30))


def build_direct_marketplace_links(component: str, search_type: str, country: str = "global") -> list[dict[str, str]]:
    """Direct deep search links on major marketplaces so the user can jump straight to listings."""
    q = urllib.parse.quote_plus(component.strip())
    q_slug = urllib.parse.quote(re.sub(r"\s+", "_", component.strip()))
    if search_type == "machines":
        links = [
            {"name": "Machineseeker", "url": f"https://www.machineseeker.com/s/?q={q}"},
            {"name": "Exapro", "url": f"https://www.exapro.com/search/?q={q}"},
            {"name": "Machinio", "url": f"https://www.machinio.com/?q={q}"},
            {"name": "Made-in-China", "url": f"https://www.made-in-china.com/products-search/hot-china-products/{q_slug}.html"},
            {"name": "1688 (中国)", "url": f"https://s.1688.com/selloffer/offer_search.htm?keywords={q}"},
            {"name": "Alibaba", "url": f"https://www.alibaba.com/trade/search?SearchText=used+{q}"},
        ]
        if country == "cn":
            links.sort(key=lambda x: 0 if ("1688" in x["name"] or "China" in x["name"]) else 1)
        return links
    return [
        {"name": "MISUMI", "url": f"https://us.misumi-ec.com/vona2/result/?Keyword={q}"},
        {"name": "McMaster-Carr", "url": f"https://www.mcmaster.com/products/?q={q}"},
        {"name": "RS Components", "url": f"https://uk.rs-online.com/web/c/?searchTerm={q}"},
        {"name": "DigiKey", "url": f"https://www.digikey.com/en/products/result?keywords={q}"},
        {"name": "Made-in-China", "url": f"https://www.made-in-china.com/products-search/hot-china-products/{q_slug}.html"},
        {"name": "1688 (中国)", "url": f"https://s.1688.com/selloffer/offer_search.htm?keywords={q}"},
    ]


# ---------------------------------------------------------------------------
# Requirement & Relevance scoring
# ---------------------------------------------------------------------------


def _expand_requirement(req: str) -> list[str]:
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
    norm = _normalize_units(text)
    comp_norm = _normalize_units(component)
    comp_squashed = _squash(comp_norm)
    if comp_squashed and comp_squashed in _squash(norm):
        return 100
    tokens = [t for t in re.split(r"[\s,;/\-_]+", comp_norm) if len(t) >= 2]
    if not tokens:
        return 50
    hits = sum(1 for t in tokens if re.search(rf"(?<![a-z0-9]){re.escape(t)}(?![a-z0-9])", norm))
    return int(round(hits / len(tokens) * 80))


def _rank_score(match_score: int, relevance: int, depth_score: int = 15) -> int:
    # Combines requirement match, model relevance, and deep-listing URL quality
    return int(round(match_score * 0.48 + relevance * 0.40 + (depth_score / 30 * 100) * 0.12))


# ---------------------------------------------------------------------------
# HTML parsers
# ---------------------------------------------------------------------------


class _DDGResultParser(HTMLParser):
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
        if tag == "a" and ("result__a" in cls or "result-link" in cls):
            self._current = {"url": _unwrap_ddg_url(attr_map.get("href") or ""), "title": "", "snippet": ""}
            self._in_title_link = True
            self._buf = []
        elif tag in ("a", "div", "span", "td") and ("result__snippet" in cls or "result-snippet" in cls) and self._current is not None:
            self._in_snippet = True
            self._buf = []

    def handle_endtag(self, tag: str) -> None:
        if self._in_title_link and tag == "a":
            self._in_title_link = False
            if self._current is not None:
                self._current["title"] = _clean_text("".join(self._buf))
                self.results.append(self._current)
        elif self._in_snippet and tag in ("a", "div", "span", "td"):
            self._in_snippet = False
            if self._current is not None and not self._current["snippet"]:
                self._current["snippet"] = _clean_text("".join(self._buf))

    def handle_data(self, data: str) -> None:
        if self._in_title_link or self._in_snippet:
            self._buf.append(data)


class _BingResultParser(HTMLParser):
    """Parses Bing standard HTML search results (<li class='b_algo'>) as a backup engine."""

    def __init__(self) -> None:
        super().__init__()
        self.results: list[dict[str, str]] = []
        self._in_algo = False
        self._algo_depth = 0
        self._in_h2 = False
        self._in_link = False
        self._in_p = False
        self._current: dict[str, str] | None = None
        self._buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = dict(attrs)
        cls = attr_map.get("class") or ""
        if tag == "li" and "b_algo" in cls.split():
            self._in_algo = True
            self._algo_depth = 1
            self._current = None
            return
        if not self._in_algo:
            return
        if tag == "li":
            self._algo_depth += 1
        elif tag == "h2":
            self._in_h2 = True
        elif tag == "a" and self._in_h2 and self._current is None:
            href = _unwrap_bing_url(attr_map.get("href") or "")
            self._current = {"url": href, "title": "", "snippet": ""}
            self._in_link = True
            self._buf = []
        elif tag == "p" and self._current is not None and not self._current["snippet"]:
            self._in_p = True
            self._buf = []

    def handle_endtag(self, tag: str) -> None:
        if not self._in_algo:
            return
        if tag == "a" and self._in_link:
            self._in_link = False
            if self._current is not None:
                self._current["title"] = _clean_text("".join(self._buf))
                self.results.append(self._current)
        elif tag == "h2":
            self._in_h2 = False
        elif tag == "p" and self._in_p:
            self._in_p = False
            if self._current is not None and not self._current["snippet"]:
                self._current["snippet"] = _clean_text("".join(self._buf))
        elif tag == "li":
            self._algo_depth -= 1
            if self._algo_depth <= 0:
                self._in_algo = False

    def handle_data(self, data: str) -> None:
        if self._in_link or self._in_p:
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


def _unwrap_bing_url(href: str) -> str:
    parsed = urllib.parse.urlparse(href)
    if "bing.com" in parsed.netloc and parsed.path.startswith("/ck/a"):
        import base64

        u_vals = urllib.parse.parse_qs(parsed.query).get("u")
        if u_vals and u_vals[0].startswith("a1"):
            raw = u_vals[0][2:]
            pad = "=" * ((4 - len(raw) % 4) % 4)
            try:
                return base64.urlsafe_b64decode(raw + pad).decode("utf-8", errors="ignore")
            except Exception:
                return href
    return href


class PageScraperParser(HTMLParser):
    """Extracts title, meta tags, JSON-LD, 2-col spec tables, visible text, and seller contact links."""

    SKIP_TAGS = {"script", "style", "noscript", "svg", "iframe", "template"}

    def __init__(self, base_url: str = "") -> None:
        super().__init__()
        self.base_url = base_url
        self.title = ""
        self.h1 = ""
        self.canonical_url = ""
        self.meta: dict[str, str] = {}
        self.json_ld_blocks: list[str] = []
        self.table_specs: list[tuple[str, str]] = []
        self.text_chunks: list[str] = []
        self.mailto_emails: list[str] = []
        self.tel_numbers: list[str] = []
        self.whatsapp_numbers: list[str] = []
        self.contact_links: list[str] = []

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
        elif tag == "link":
            rel = attr_map.get("rel", "").lower()
            href = attr_map.get("href", "").strip()
            if "canonical" in rel and href.startswith(("http://", "https://")) and not self.canonical_url:
                self.canonical_url = href
        elif tag == "a":
            href = attr_map.get("href", "").strip()
            low = href.lower()
            if low.startswith("mailto:"):
                addr = href[7:].split("?")[0].strip()
                if addr and addr not in self.mailto_emails:
                    self.mailto_emails.append(addr)
            elif low.startswith("tel:"):
                num = urllib.parse.unquote(href[4:]).strip()
                if num and num not in self.tel_numbers:
                    self.tel_numbers.append(num)
            else:
                wa = WHATSAPP_URL_REGEX.search(href)
                if wa and wa.group(1) not in self.whatsapp_numbers:
                    self.whatsapp_numbers.append(wa.group(1))
                if any(k in low for k in ("contact", "inquiry", "inquire", "enquiry", "quote", "anfrage", "lianxi")):
                    resolved = urllib.parse.urljoin(self.base_url, href) if self.base_url else href
                    if resolved.startswith(("http://", "https://")) and len(self.contact_links) < 4:
                        self.contact_links.append(resolved)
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
        if self._text_len < 16000:
            stripped = data.strip()
            if stripped:
                self.text_chunks.append(stripped)
                self._text_len += len(stripped) + 1


# ---------------------------------------------------------------------------
# Network & Multi-Engine Search
# ---------------------------------------------------------------------------


class SearchBlockedError(Exception):
    """Raised when automated search engines refuse requests."""


def http_get(
    url: str,
    timeout: float = 7.0,
    max_bytes: int = 350_000,
    lang: str = "en-US,en;q=0.9",
    proxy_url: str = "",
) -> str:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": lang,
        },
    )
    handlers: list[urllib.request.BaseHandler] = [urllib.request.HTTPSHandler(context=_ssl_context())]
    if proxy_url:
        handlers.insert(0, urllib.request.ProxyHandler({"http": proxy_url, "https": proxy_url}))
    opener = urllib.request.build_opener(*handlers)
    with opener.open(req, timeout=timeout) as resp:
        raw = resp.read(max_bytes)
        charset = resp.headers.get_content_charset() or "utf-8"
        return raw.decode(charset, errors="replace")


def _filter_search_items(raw_items: list[dict[str, str]], max_results: int, component: str = "") -> list[dict[str, str]]:
    """Deduplicates URLs, drops blocked domains & bare homepages, and prioritizes deep listing URLs."""
    candidates: list[tuple[int, int, dict[str, str]]] = []
    seen_urls: set[str] = set()
    for idx, item in enumerate(raw_items):
        link = (item.get("url") or "").strip()
        if not link.startswith(("http://", "https://")):
            continue
        domain = _extract_domain(link)
        if not domain or any(domain == b or domain.endswith("." + b) for b in BLOCKED_DOMAINS):
            continue
        if is_generic_homepage(link):
            continue
        norm_link = link.rstrip("/")
        if norm_link in seen_urls:
            continue
        seen_urls.add(norm_link)
        depth = url_listing_depth_score(link, component)
        candidates.append((depth, -idx, item))

    # Keep strong deep-link pages ahead of shallow category pages while preserving top search order
    candidates.sort(key=lambda t: (1 if t[0] >= 14 else 0, t[1]), reverse=True)
    return [item for _, _, item in candidates[:max_results]]


def _search_serper(query: str, max_results: int, country: str) -> list[dict[str, str]]:
    api_key = os.environ.get("SERPER_API_KEY", "").strip()
    if not api_key:
        return []
    prof = get_country_profile(country)
    payload = json.dumps(
        {
            "q": query,
            "gl": prof["serper_gl"],
            "hl": prof["serper_hl"],
            "num": min(max_results + 6, 20),
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        "https://google.serper.dev/search",
        data=payload,
        headers={"X-API-KEY": api_key, "Content-Type": "application/json", "User-Agent": USER_AGENT},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=8.0, context=_ssl_context()) as resp:
        data = json.loads(resp.read().decode("utf-8", errors="replace"))
    items = [
        {"url": r.get("link", ""), "title": r.get("title", ""), "snippet": r.get("snippet", "")}
        for r in (data.get("organic") or [])
    ]
    return items


def _search_duckduckgo(query: str, country: str, proxy_url: str = "") -> list[dict[str, str]]:
    prof = get_country_profile(country)
    params = {"q": query, "kl": prof["ddg_kl"]}
    url = f"https://html.duckduckgo.com/html/?{urllib.parse.urlencode(params)}"
    body = http_get(url, timeout=8.0, max_bytes=400_000, lang=prof["accept_lang"], proxy_url=proxy_url)
    parser = _DDGResultParser()
    parser.feed(body)
    if not parser.results and "anomaly" in body.lower():
        raise SearchBlockedError("DuckDuckGo rate-limited automated requests")
    return parser.results


def _search_bing(query: str, country: str, proxy_url: str = "") -> list[dict[str, str]]:
    prof = get_country_profile(country)
    params = {"q": query, "cc": prof["bing_cc"], "count": "15"}
    url = f"https://www.bing.com/search?{urllib.parse.urlencode(params)}"
    body = http_get(url, timeout=8.0, max_bytes=450_000, lang=prof["accept_lang"], proxy_url=proxy_url)
    parser = _BingResultParser()
    parser.feed(body)
    return parser.results


def _discover_links(query: str, max_results: int, country: str, component: str, proxy_url: str) -> tuple[list[dict[str, str]], str]:
    """Tries Serper (Google API) -> DuckDuckGo -> Bing so cloud hosts like Render get real deep links."""
    errors: list[str] = []

    # 1. Serper.dev Google API (best reliability on Render if configured)
    if os.environ.get("SERPER_API_KEY", "").strip():
        try:
            raw = _search_serper(query, max_results, country)
            filtered = _filter_search_items(raw, max_results, component)
            if filtered:
                return filtered, "google_serper"
        except Exception as exc:
            errors.append(f"serper:{exc.__class__.__name__}")

    # 2. DuckDuckGo HTML
    ddg_blocked = False
    try:
        raw = _search_duckduckgo(query, country, proxy_url)
        filtered = _filter_search_items(raw, max_results, component)
        if filtered:
            return filtered, "duckduckgo"
    except SearchBlockedError:
        ddg_blocked = True
    except Exception as exc:
        errors.append(f"ddg:{exc.__class__.__name__}")

    # 3. Bing HTML fallback
    try:
        raw = _search_bing(query, country, proxy_url)
        filtered = _filter_search_items(raw, max_results, component)
        if filtered:
            return filtered, "bing"
    except Exception as exc:
        errors.append(f"bing:{exc.__class__.__name__}")

    if ddg_blocked:
        raise SearchBlockedError("Search engines rate-limited requests")
    if errors:
        raise RuntimeError(", ".join(errors))
    return [], "none"


# ---------------------------------------------------------------------------
# Seller Contact & Product Metadata Extraction
# ---------------------------------------------------------------------------


def extract_contacts_from_parsed(parser: PageScraperParser, visible_text: str, page_url: str) -> dict[str, Any]:
    """Extracts seller email, phone, WhatsApp, WeChat, and contact link from a scraped listing."""
    emails: list[str] = []
    for candidate in [*parser.mailto_emails, *EMAIL_REGEX.findall(visible_text[:12000])]:
        clean = candidate.strip().rstrip(".,;:").lower()
        if any(clean.endswith(ext) for ext in IGNORED_EMAIL_SUFFIXES):
            continue
        dom = clean.split("@")[-1]
        if dom in IGNORED_EMAIL_DOMAINS or "noreply" in clean or "no-reply" in clean:
            continue
        if clean not in emails:
            emails.append(clean)
        if len(emails) >= 3:
            break

    phones: list[str] = []
    for raw_phone in [*parser.tel_numbers, *CN_MOBILE_REGEX.findall(visible_text[:10000]), *PHONE_REGEX.findall(visible_text[:8000])]:
        cleaned_p = re.sub(r"\s+", " ", raw_phone).strip()
        digits = re.sub(r"\D", "", cleaned_p)
        if 8 <= len(digits) <= 15 and not re.match(r"^(19|20)\d{6}$", digits):
            if cleaned_p not in phones:
                phones.append(cleaned_p)
        if len(phones) >= 3:
            break

    whatsapp = parser.whatsapp_numbers[0] if parser.whatsapp_numbers else ""
    if not whatsapp and "whatsapp" in visible_text.lower() and phones:
        whatsapp = re.sub(r"\D", "", phones[0])

    wechat = ""
    wm = WECHAT_REGEX.search(visible_text[:10000])
    if wm:
        wechat = wm.group(1)

    contact_url = parser.contact_links[0] if parser.contact_links else page_url
    return {
        "emails": emails,
        "phones": phones,
        "whatsapp": whatsapp,
        "wechat": wechat,
        "contact_url": contact_url,
    }


def _extract_json_ld_product(blocks: list[str]) -> dict[str, Any]:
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
            if isinstance(node.get("url"), str) and node["url"].startswith(("http://", "https://")) and not found.get("product_url"):
                found["product_url"] = node["url"].strip()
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
                if isinstance(offer.get("url"), str) and offer["url"].startswith(("http://", "https://")) and not found.get("product_url"):
                    found["product_url"] = offer["url"].strip()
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
    country: str,
    proxy_url: str,
) -> dict[str, Any]:
    url = search_item["url"]
    domain = _extract_domain(url)
    fallback_title = search_item.get("title") or domain
    fallback_snippet = search_item.get("snippet") or ""
    patterns = MACHINE_SPEC_PATTERNS if search_type == "machines" else PART_SPEC_PATTERNS
    max_specs = 14 if search_type == "machines" else 12
    prof = get_country_profile(country)

    scrape_status = "scraped"
    title = fallback_title
    description = fallback_snippet
    specs: dict[str, str] = {}
    price, price_note, availability, brand, part_number, image_url = "", "", "", "", "", ""
    contacts: dict[str, Any] = {"emails": [], "phones": [], "whatsapp": "", "wechat": "", "contact_url": url}
    full_text = f"{fallback_title} {fallback_snippet}"

    try:
        body = http_get(url, timeout=6.5, max_bytes=320_000, lang=prof["accept_lang"], proxy_url=proxy_url)
        parser = PageScraperParser(base_url=url)
        parser.feed(body)
        ld = _extract_json_ld_product(parser.json_ld_blocks)

        # Upgrade to a deeper product URL if JSON-LD or og:url points to the exact item page on the same domain
        candidate_deep_url = ld.get("product_url") or parser.meta.get("og:url") or parser.canonical_url or ""
        if (
            candidate_deep_url.startswith(("http://", "https://"))
            and _extract_domain(candidate_deep_url) == domain
            and url_listing_depth_score(candidate_deep_url, component) > url_listing_depth_score(url, component)
        ):
            url = candidate_deep_url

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
        contacts = extract_contacts_from_parsed(parser, visible_text, url)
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
    depth = url_listing_depth_score(url, component)

    return {
        "id": f"live-{abs(hash(url)) % 10_000_000}",
        "search_type": search_type,
        "country": country,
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
        "contacts": contacts,
        "matched_requirements": matched,
        "unconfirmed_requirements": unconfirmed,
        "match_score": match_score,
        "relevance": relevance,
        "rank_score": _rank_score(match_score, relevance, depth),
        "scrape_status": scrape_status,
        "is_sample": False,
    }


# ---------------------------------------------------------------------------
# Sample (demo) data — uses direct marketplace search deep-links, NEVER bare homepages!
# ---------------------------------------------------------------------------


def _demo_parts_catalog(component: str = "") -> list[dict[str, Any]]:
    q_6204 = urllib.parse.quote_plus(component or "6204-2RS bearing")
    return [
        {
            "id": "demo-6204-2rs-ss",
            "title": "6204-2RS Stainless Steel Deep Groove Ball Bearing (20x47x14 mm)",
            "supplier": "SKF",
            "domain": "skf.com",
            "url": "https://www.skf.com/group/search-results?q=W+6204-2RS1",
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
            "url": f"https://us.misumi-ec.com/vona2/result/?Keyword={q_6204}",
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
            "url": "https://www.omc-stepperonline.com/search?search=23HE45-4204S",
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
            "url": "https://uk.rs-online.com/web/c/?searchTerm=E2E-X4MD1",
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
            "url": "https://www.festo.com/us/en/search/?text=DSBC-40-100",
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


def _demo_machines_catalog(component: str = "") -> list[dict[str, Any]]:
    q = urllib.parse.quote_plus(component.strip() or "Gallus EM 280")
    q_slug = urllib.parse.quote(re.sub(r"\s+", "_", component.strip() or "Gallus EM 280"))
    return [
        {
            "id": "demo-em280-2004",
            "title": "Gallus EM 280 — 8-Colour UV Flexo Label Press (2004)",
            "supplier": "Machineseeker",
            "domain": "machineseeker.com",
            "url": f"https://www.machineseeker.com/s/?q={q}",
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
            "url": f"https://www.exapro.com/search/?q={q}",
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
            "url": f"https://www.machinio.com/?q={q}",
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
            "supplier": "1688 / 中国二手设备",
            "domain": "1688.com",
            "url": f"https://s.1688.com/selloffer/offer_search.htm?keywords={q}",
            "description": "二手 Gallus EM280 8色柔版标签印刷机，UV 干燥，带模切，九成新，可上门看机。价格面议。",
            "price": "",
            "price_note": "on_request",
            "availability": "demo",
            "specs": {
                "Year": "2003",
                "Colours / Print Units": "8色",
                "Web Width": "280 mm",
                "Drying System": "UV",
                "Condition": "九成新",
                "Location": "中国 广东东莞",
            },
        },
        {
            "id": "demo-em280-mic",
            "title": "Used / Refurbished Gallus EM 280 Flexo Label Printing Machine",
            "supplier": "Made-in-China",
            "domain": "made-in-china.com",
            "url": f"https://www.made-in-china.com/products-search/hot-china-products/{q_slug}.html",
            "description": "Pre-owned & refurbished narrow web label press listings from verified Chinese machinery dealers.",
            "price": "US$ 58,000",
            "availability": "demo",
            "specs": {
                "Year": "2005",
                "Colours / Print Units": "8 colours",
                "Web Width": "280 mm",
                "Drying System": "UV",
                "Condition": "Refurbished",
                "Location": "China",
            },
        },
        {
            "id": "demo-em410-2006",
            "title": "Gallus EM 410 — 8-Colour Narrow Web Press (2006)",
            "supplier": "Surplus Record",
            "domain": "surplusrecord.com",
            "url": "https://www.surplusrecord.com/search/?s=Gallus+EM+410",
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
    ]


def _run_demo_search(
    component: str,
    requirements: list[str],
    max_results: int,
    search_type: str,
    country: str = "global",
) -> list[dict[str, Any]]:
    catalog = _demo_machines_catalog(component) if search_type == "machines" else _demo_parts_catalog(component)
    scored: list[dict[str, Any]] = []
    for item in catalog:
        searchable = (
            f"{item['title']} {item['description']} {item['supplier']} "
            + " ".join(f"{k} {v}" for k, v in item["specs"].items())
        )
        matched, unconfirmed, req_score = _evaluate_requirements(requirements, searchable)
        relevance = _relevance(component, searchable)
        country_bonus = 8 if (country == "cn" and ("1688" in item["domain"] or "china" in item["domain"])) else 0
        enriched = {
            "price_note": "",
            "image": "",
            "contacts": {"emails": [], "phones": [], "whatsapp": "", "wechat": "", "contact_url": item["url"]},
            "search_type": search_type,
            "country": country,
            "scrape_status": "demo",
            "is_sample": True,
            **item,
            "matched_requirements": matched,
            "unconfirmed_requirements": unconfirmed,
            "match_score": req_score,
            "relevance": relevance,
            "rank_score": _rank_score(req_score, relevance, 20) + country_bonus,
        }
        scored.append(enriched)
    scored.sort(key=lambda r: r["rank_score"], reverse=True)
    return scored[:max_results]


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------


def _build_query(component: str, requirements: list[str], search_type: str, country: str, site_clause: str) -> str:
    prof = get_country_profile(country)
    parts: list[str] = []
    if search_type == "machines":
        parts += [prof["used_prefix"], component, prof["used_suffix"]]
    else:
        parts += [component, prof["part_suffix"]]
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
    country: str = "",
) -> dict[str, Any]:
    """Searches the web for machine parts or used machines in the target country and scrapes deep listing pages."""
    started = time.perf_counter()
    component = component.strip()
    search_type = "machines" if search_type == "machines" else "parts"
    target_country = (country or region or "global").lower()
    if target_country not in COUNTRY_PROFILES:
        target_country = "global"
    requirements = _parse_requirements(requirements_text)
    max_results = max(3, min(max_results, 15))
    proxy_url = get_proxy_for_country(target_country)
    direct_links = build_direct_marketplace_links(component, search_type, target_country)

    def demo_response(notice_code: str, detail: str = "") -> dict[str, Any]:
        return {
            "query": component,
            "requirements": requirements,
            "search_type": search_type,
            "country": target_country,
            "proxy_used": bool(proxy_url),
            "engine_used": "sample",
            "direct_marketplace_links": direct_links,
            "mode_used": "demo" if notice_code == "demo_mode" else "demo_fallback",
            "notice_code": notice_code,
            "notice_detail": detail,
            "elapsed_seconds": round(time.perf_counter() - started, 2),
            "results": _run_demo_search(component, requirements, max_results, search_type, target_country),
        }

    if mode == "demo":
        return demo_response("demo_mode")

    filters = MACHINE_SITE_FILTERS if search_type == "machines" else PART_SITE_FILTERS
    site_clause = filters.get(supplier_filter, "")
    full_query = _build_query(component, requirements, search_type, target_country, site_clause)

    try:
        raw_links, engine_used = _discover_links(full_query, max_results, target_country, component, proxy_url)
        if not raw_links and (site_clause or requirements):
            broader = _build_query(component, [], search_type, target_country, "")
            raw_links, engine_used = _discover_links(broader, max_results, target_country, component, proxy_url)
        if not raw_links:
            raw_links, engine_used = _discover_links(component, max_results, target_country, component, proxy_url)
    except SearchBlockedError:
        return demo_response("fallback_blocked")
    except Exception as exc:
        return demo_response("fallback_error", str(exc))

    if not raw_links:
        return demo_response("fallback_empty")

    results: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=min(6, len(raw_links))) as pool:
        futures = {
            pool.submit(_scrape_single_result, item, requirements, component, search_type, target_country, proxy_url): idx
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
        "country": target_country,
        "proxy_used": bool(proxy_url),
        "engine_used": engine_used,
        "direct_marketplace_links": direct_links,
        "search_query_sent": full_query,
        "mode_used": "live",
        "notice_code": "",
        "notice_detail": "",
        "elapsed_seconds": round(time.perf_counter() - started, 2),
        "results": results,
    }
