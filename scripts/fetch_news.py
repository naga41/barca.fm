#!/usr/bin/env python3
"""Fetch FC Barcelona news RSS/Atom feeds, classify/cluster/rate items,
optionally summarize/translate with Gemini API, and store monthly JSON archives
under content/data/news/.

CLI flags:
  (none)            Fetch feeds, merge with existing archives (protecting Muse /
                    verified / excluded items), optionally translate via Gemini,
                    cluster related reports, auto-assign reliability, and save.
  --normalize-only  Normalize existing archives, re-cluster, and re-assign
                    reliability without fetching feeds or calling Gemini.
  --validate        Validate schema, unique IDs, required fields, and enum values
                    across all content/data/news/*.json files (exit 1 on error).
"""

from __future__ import annotations

import argparse
import difflib
import email.utils
import hashlib
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

JST = ZoneInfo("Asia/Tokyo")
REPO_ROOT = Path(__file__).resolve().parent.parent
NEWS_DIR = REPO_ROOT / "content" / "data" / "news"

SCHEMA_VERSION = 2

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0 Safari/537.36"
)
REQUEST_TIMEOUT = 15
MAX_AGE_DAYS = 30
MAX_ITEMS_PER_MONTH = 300
DEFAULT_MAX_AI_ITEMS = 60
AI_BATCH_SIZE = 10
DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"

WEEKDAYS_JA = ["月", "火", "水", "木", "金", "土", "日"]

ATOM_NS = "{http://www.w3.org/2005/Atom}"
MEDIA_NS = "{http://search.yahoo.com/mrss/}"
CONTENT_NS = "{http://purl.org/rss/1.0/modules/content/}"

TRACKING_PARAMS = {
    "fbclid",
    "gclid",
    "mc_cid",
    "mc_eid",
    "ref",
    "ref_src",
    "spm",
    "oc",
}

NON_FOOTBALL_PATH_TOKENS = (
    "/baloncesto/",
    "/balonmano/",
    "/futbol-sala/",
    "/hockey/",
    "/basketball/",
    "/handball/",
    "/futsal/",
)

SKIP_TITLE_EXACT = {
    "official fc barcelona website",
    "fc barcelona official website",
}

BARCA_JP_KEYWORDS = ("バルセロナ", "バルサ")

CATEGORY_LABELS = {
    "team": "チーム・試合",
    "interview": "会見・発言",
    "transfer": "移籍・契約",
    "club": "クラブ運営",
    "lamasia": "ラ・マシア",
    "trivia": "小ネタ・SNS",
    "video": "動画",
}

CATEGORY_ALIASES = {
    "team": "team",
    "チーム・試合": "team",
    "チーム": "team",
    "試合": "team",
    "interview": "interview",
    "会見・発言": "interview",
    "会見": "interview",
    "transfer": "transfer",
    "移籍・契約": "transfer",
    "移籍": "transfer",
    "契約": "transfer",
    "club": "club",
    "クラブ運営": "club",
    "クラブ": "club",
    "lamasia": "lamasia",
    "la_masia": "lamasia",
    "ラ・マシア": "lamasia",
    "ラ・マシア・若手": "lamasia",
    "trivia": "trivia",
    "小ネタ・SNS": "trivia",
    "小ネタ": "trivia",
    "sns": "trivia",
    "video": "video",
    "動画": "video",
}

LEGACY_CATEGORIES = {"official", "jp", "local"}

RELIABILITY_LABELS = {
    "confirmed": "確定",
    "reported": "報道",
    "rumor": "噂・単独報道",
    "unverified": "未検証",
}

RELIABILITY_ALIASES = {
    "confirmed": "confirmed",
    "確定": "confirmed",
    "reported": "reported",
    "報道": "reported",
    "rumor": "rumor",
    "噂・単独報道": "rumor",
    "噂": "rumor",
    "単独報道": "rumor",
    "unverified": "unverified",
    "未検証": "unverified",
}

VERIFICATION_LABELS = {
    "unverified": "未検証",
    "verified": "確認済み",
    "excluded": "除外",
}

VERIFICATION_ALIASES = {
    "unverified": "unverified",
    "未検証": "unverified",
    "verified": "verified",
    "確認済み": "verified",
    "excluded": "excluded",
    "除外": "excluded",
}

VERIFICATION_STATES = ("unverified", "verified", "excluded")

USAGE_STATUSES = ("unused", "used", "skipped")

USAGE_ALIASES = {
    "unused": "unused",
    "未使用": "unused",
    "used": "used",
    "使用済み": "used",
    "使用": "used",
    "skipped": "skipped",
    "見送り": "skipped",
}

ADDED_BY_VALUES = ("actions", "muse")

OFFICIAL_DOMAINS = (
    "fcbarcelona.com",
    "fcbarcelona.jp",
    "fcbarcelona.cat",
    "fcbarcelona.es",
    "fcbarcelona.fr",
)

OFFICIAL_SOURCE_NAMES = (
    "fcバルセロナ公式",
    "fcバルセロナ公式サイト",
    "fc barcelona",
    "fc barcelona official",
    "fc barcelona youtube",
)

JA_INTERVIEW_TERMS = (
    "会見",
    "インタビュー",
    "語る",
    "明かす",
    "発言",
    "コメント",
    "断言",
    "言及",
    "強調",
)

JA_KEY_FIGURES = (
    "フリック",
    "監督",
    "ヤマル",
    "ペドリ",
    "ラフィーニャ",
    "ハフィーニャ",
    "ガビ",
    "デ・ヨング",
    "クバルシ",
    "フェルミン",
    "オルモ",
    "バルデ",
    "クンデ",
    "アラウホ",
    "ラポルタ",
    "デコ",
    "ユステ",
    "レヴァンドフスキ",
    "カンセロ",
    "シュチェスニー",
    "ジェズス",
    "アデイェミ",
)

FOREIGN_INTERVIEW_PHRASES = (
    "press conference",
    "interview",
    "rueda de prensa",
    "entrevista",
    "hansi flick:",
    "flick:",
    "flick on",
    "talks ",
    "confirms",
    "explains",
    "explica",
    "confirma",
    "habla",
    "asegura",
    "desvela",
    "avisa",
    "reconoce",
    "analiza",
)

FOREIGN_KEY_FIGURES = (
    "flick",
    "yamal",
    "pedri",
    "raphinha",
    "gavi",
    "de jong",
    "cubarsi",
    "cubarsí",
    "fermin",
    "fermín",
    "olmo",
    "balde",
    "kounde",
    "koundé",
    "araujo",
    "laporta",
    "deco",
    "yuste",
    "cancelo",
    "szczesny",
    "szczęsny",
    "gordon",
    "adeyemi",
    "jesus",
    "jesús",
    "eric garcia",
    "eric garcía",
    "ter stegen",
)

LAMASIA_KEYWORDS = (
    "ラ・マシア",
    "ラマシア",
    "la masia",
    "barça atlètic",
    "barca atletic",
    "barça atletic",
    "bチーム",
    "バルサb",
    "フベニール",
    "juvenil",
    "カンテラ",
    "cantera",
    "下部組織",
    "ユース",
    "u-19",
    "u19",
    "u-18",
    "u-17",
    "filial",
    "atletic",
    "atlètic",
)

TRANSFER_KEYWORDS = (
    "移籍",
    "補強",
    "獲得",
    "放出",
    "退団",
    "加入",
    "新加入",
    "ローン",
    "レンタル",
    "買取",
    "契約延長",
    "契約更新",
    "契約解除",
    "違約金",
    "フリートランスファー",
    "オファー",
    "交渉",
    "関心",
    "リストアップ",
    "ターゲット",
    "冬の市場",
    "夏の市場",
    "市場",
    "transfer",
    "signing",
    "sign ",
    "fichaje",
    "fichar",
    "cesión",
    "cesion",
    "loan ",
    "renewal",
    "renew",
    "renovación",
    "renovacion",
    "contract",
    "contrato",
    "release clause",
    "cláusula",
    "clausula",
    "exit",
    "salida",
    "venta",
    "mercato",
    "mercado",
    "rumor",
    "rumour",
    "swap deal",
)

CLUB_KEYWORDS = (
    "ラポルタ",
    "デコ",
    "ユステ",
    "会長",
    "理事会",
    "総会",
    "選挙",
    "財政",
    "決算",
    "収益",
    "収入",
    "売上",
    "黒字",
    "赤字",
    "予算",
    "スポンサー",
    "ナイキ",
    "nike",
    "spotify",
    "スポティファイ",
    "カンプ・ノウ",
    "カンプノウ",
    "camp nou",
    "エスパイ・バルサ",
    "espai barça",
    "espai barca",
    "ffp",
    "フェアプレー",
    "給与上限",
    "サラリーキャップ",
    "1:1",
    "連帯貢献",
    "クラブ運営",
    "訴訟",
    "ネグレイラ",
    "negreira",
    "会長選",
    "ソシオ",
    "socio",
    "socios",
    "asamblea",
    "junta",
    "elecciones",
    "finanzas",
    "ingresos",
    "presupuesto",
    "patrocinador",
    "solidaridad",
    "fair play",
    "salary cap",
    "UEFA",
    "審判委員会",
    "la liga会長",
    "テバス",
    "tebas",
    "グローバル・サッカー",
    "グローブ・サッカー",
    "アワード",
    "年末行事",
)

FEEDS = [
    {
        "name": "FCバルセロナ公式 (JP)",
        "url": "https://news.google.com/rss/search?q=site:fcbarcelona.jp+when:14d&hl=ja&gl=JP&ceid=JP:ja",
        "category": "team",
        "lang": "ja",
        "is_google_news": True,
        "is_official_feed": True,
        "limit": 20,
    },
    {
        "name": "FCバルセロナ公式 (EN)",
        "url": "https://news.google.com/rss/search?q=site:fcbarcelona.com/en/football/first-team/news+when:14d&hl=en&gl=US&ceid=US:en",
        "category": "team",
        "lang": "en",
        "is_google_news": True,
        "is_official_feed": True,
        "limit": 20,
    },
    {
        "name": "FC Barcelona YouTube",
        "url": "https://www.youtube.com/feeds/videos.xml?channel_id=UC14UlmYlSNiQCBe9Eookf_A",
        "category": "video",
        "lang": "en",
        "is_youtube": True,
        "is_official_feed": True,
        "limit": 20,
    },
    {
        "name": "サッカーキング",
        "url": "https://www.soccer-king.jp/feed",
        "category": "team",
        "lang": "ja",
        "require_barca_jp": True,
        "limit": 20,
    },
    {
        "name": "フットボールチャンネル",
        "url": "https://www.footballchannel.jp/feed/",
        "category": "team",
        "lang": "ja",
        "require_barca_jp": True,
        "limit": 20,
    },
    {
        "name": "Google News (JP)",
        "url": (
            "https://news.google.com/rss/search?"
            "q=%22FC%E3%83%90%E3%83%AB%E3%82%BB%E3%83%AD%E3%83%8A%22+OR+"
            "(%22%E3%83%90%E3%83%AB%E3%82%BB%E3%83%AD%E3%83%8A%22+"
            "(%E3%82%B5%E3%83%83%E3%82%AB%E3%83%BC+OR+%E3%83%AA%E3%83%BC%E3%82%AC+"
            "OR+%E3%83%95%E3%83%AA%E3%83%83%E3%82%AF+OR+%E3%83%A4%E3%83%9E%E3%83%AB))+when:7d"
            "&hl=ja&gl=JP&ceid=JP:ja"
        ),
        "category": "team",
        "lang": "ja",
        "is_google_news": True,
        "limit": 15,
    },
    {
        "name": "Mundo Deportivo",
        "url": "https://www.mundodeportivo.com/rss/futbol/fc-barcelona",
        "category": "team",
        "lang": "es",
        "limit": 20,
    },
    {
        "name": "Marca",
        "url": "https://e00-marca.uecdn.es/rss/futbol/barcelona.xml",
        "category": "team",
        "lang": "es",
        "limit": 20,
    },
    {
        "name": "Football Espana",
        "url": "https://www.football-espana.net/category/barcelona/feed",
        "category": "team",
        "lang": "en",
        "limit": 20,
    },
    {
        "name": "Barca Blaugranes",
        "url": "https://www.barcablaugranes.com/rss/current.xml",
        "category": "team",
        "lang": "en",
        "limit": 20,
    },
]


def strip_html(text: str) -> str:
    if not text:
        return ""
    cleaned = html.unescape(text)
    cleaned = re.sub(r"<[^>]+>", " ", cleaned)
    cleaned = html.unescape(cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def normalize_url(url: str) -> str:
    raw = (url or "").strip()
    if not raw:
        return ""
    parsed = urllib.parse.urlsplit(raw)
    scheme = parsed.scheme.lower() or "https"
    netloc = parsed.netloc.lower()
    query_pairs = [
        (k, v)
        for k, v in urllib.parse.parse_qsl(parsed.query, keep_blank_values=False)
        if not k.lower().startswith("utm_") and k.lower() not in TRACKING_PARAMS
    ]
    query_pairs.sort()
    path = parsed.path or "/"
    if len(path) > 1:
        path = path.rstrip("/")
    return urllib.parse.urlunsplit(
        (scheme, netloc, path, urllib.parse.urlencode(query_pairs), "")
    )


def make_item_id(url: str) -> str:
    norm = normalize_url(url)
    return hashlib.sha1(norm.encode("utf-8")).hexdigest()[:12]


def normalize_title_key(title: str) -> str:
    text = (title or "").lower()
    text = re.sub(r"\s+", "", text)
    text = re.sub(r"[「」『』“”\"'‘’・、。,.!！?？:：\-–—\[\]()（）|｜]", "", text)
    return text


_JA_CHAR_RE = re.compile(r"[\u3040-\u309f\u30a0-\u30ff\u4e00-\u9fff]")
_LATIN_CHAR_RE = re.compile(r"[A-Za-z]")
_BOILERPLATE_TITLE_TOKENS = (
    "fcバルセロナ",
    "バルセロナ",
    "バルサ",
    "fc barcelona",
    "barcelona",
    "barça",
    "barca",
    "ラ・リーガ",
    "gossip",
    "preview",
    "速報",
)


def has_japanese(text: str) -> bool:
    return bool(_JA_CHAR_RE.search(text or ""))


def is_untranslated_title(title: str) -> bool:
    t = (title or "").strip()
    if not t:
        return False
    latin_count = len(_LATIN_CHAR_RE.findall(t))
    if latin_count == 0:
        return False
    ja_count = len(_JA_CHAR_RE.findall(t))
    return (ja_count == 0) or (ja_count < 2 and latin_count >= 6)


def canonical_url_key(url: str) -> str:
    raw = (url or "").strip()
    if not raw:
        return ""
    parsed = urllib.parse.urlsplit(raw)
    netloc = parsed.netloc.lower()
    if netloc.startswith("www."):
        netloc = netloc[4:]
    path = parsed.path or "/"
    if netloc in ("youtube.com", "m.youtube.com"):
        qs = dict(urllib.parse.parse_qsl(parsed.query, keep_blank_values=False))
        vid = qs.get("v", "").strip()
        if vid:
            return f"youtube.com/watch?v={vid}"
    if netloc == "youtu.be":
        vid = path.strip("/").split("/", 1)[0]
        if vid:
            return f"youtube.com/watch?v={vid}"
    if len(path) > 1:
        path = path.rstrip("/")
    if path.lower().endswith("/amp"):
        path = path[:-4] or "/"
    if len(path) > 1:
        path = path.rstrip("/")
    query_pairs = [
        (k, v)
        for k, v in urllib.parse.parse_qsl(parsed.query, keep_blank_values=False)
        if not k.lower().startswith("utm_") and k.lower() not in TRACKING_PARAMS
    ]
    query_pairs.sort()
    query_str = urllib.parse.urlencode(query_pairs)
    return f"{netloc}{path}?{query_str}" if query_str else f"{netloc}{path}"


def is_valid_http_url(url: str) -> bool:
    if not isinstance(url, str):
        return False
    lower = url.strip().lower()
    return lower.startswith(("http://", "https://"))


def _url_matches_official_domain(url: str) -> bool:
    if not url:
        return False
    try:
        host = urllib.parse.urlsplit(url.strip()).netloc.lower()
    except Exception:
        return False
    if host.startswith("www."):
        host = host[4:]
    return any(host == d or host.endswith(f".{d}") for d in OFFICIAL_DOMAINS)


def _name_matches_official_source(name: str) -> bool:
    low = (name or "").strip().lower()
    if not low:
        return False
    return any(low == s or low.startswith(s) for s in OFFICIAL_SOURCE_NAMES)


def normalize_source_group(name: str, url: str = "") -> str:
    """Group source aliases so FC Barcelona JP/EN/YouTube count as one official outlet."""
    if _url_matches_official_domain(url) or _name_matches_official_source(name):
        return "official:fcbarcelona"
    low_name = (name or "").strip().lower()
    if low_name:
        low_name = re.sub(r"\s*\((?:jp|en|es|ja)\)\s*$", "", low_name)
        return re.sub(r"\s+", " ", low_name).strip()
    if is_valid_http_url(url):
        host = urllib.parse.urlsplit(url.strip()).netloc.lower()
        return host[4:] if host.startswith("www.") else host
    return ""


def is_official_source(item: dict) -> bool:
    if item.get("_is_official_feed"):
        return True
    if _url_matches_official_domain(item.get("_source_url", "")):
        return True
    if _url_matches_official_domain(item.get("url", "")):
        return True
    if _name_matches_official_source(item.get("source", "")):
        return True
    for src in item.get("sources") or []:
        if not isinstance(src, dict):
            continue
        if _url_matches_official_domain(src.get("url", "")) or _name_matches_official_source(
            src.get("name", "")
        ):
            return True
    return False


def is_protected_item(item: dict) -> bool:
    """Return True if an item must never be overwritten, translated, or dropped by Actions."""
    return (
        item.get("added_by") == "muse"
        or item.get("verification") in ("verified", "excluded")
    )


def normalize_title_for_similarity(title: str) -> str:
    text = (title or "").lower()
    for token in _BOILERPLATE_TITLE_TOKENS:
        text = text.replace(token.lower(), "")
    text = re.sub(r"\s+", "", text)
    text = re.sub(r"[「」『』“”\"'‘’・、。,.!！?？:：\-–—\[\]()（）|｜/／]", "", text)
    return text


def char_bigrams(text: str) -> set[str]:
    if not text:
        return set()
    if len(text) == 1:
        return {text}
    return {text[i : i + 2] for i in range(len(text) - 1)}


def title_similarity(a: str, b: str) -> tuple[float, float]:
    na = normalize_title_for_similarity(a)
    nb = normalize_title_for_similarity(b)
    if not na or not nb:
        return 0.0, 0.0
    ratio = difflib.SequenceMatcher(None, na, nb).ratio()
    ba, bb = char_bigrams(na), char_bigrams(nb)
    jac = len(ba & bb) / max(1, len(ba | bb))
    return ratio, jac


def build_translate_url(url: str, lang: str) -> str:
    if lang not in ("es", "en"):
        return ""
    lower = (url or "").lower()
    if not lower.startswith(("http://", "https://")):
        return ""
    if "news.google.com" in lower or "youtube.com" in lower or "youtu.be" in lower:
        return ""
    encoded = urllib.parse.quote(url, safe="")
    return f"https://translate.google.com/translate?sl={lang}&tl=ja&u={encoded}"


def is_youtube_short(title: str, url: str) -> bool:
    if "/shorts/" in (url or "").lower():
        return True
    if "#shorts" in (title or "").lower():
        return True
    return False


def is_non_football_url(url: str) -> bool:
    lower = (url or "").lower()
    return any(tok in lower for tok in NON_FOOTBALL_PATH_TOKENS)


def is_non_news_entry(title: str, url: str) -> bool:
    lower_title = (title or "").strip().lower()
    lower_url = (url or "").lower()
    if not lower_title:
        return True
    if lower_title in SKIP_TITLE_EXACT:
        return True
    if " | 202" in lower_title and "player page" in lower_title:
        return True
    if "/players/" in lower_url or "選手ページ" in title:
        return True
    return False


def is_interview_entry(title: str, summary: str, lang: str) -> bool:
    combined = f"{title} {summary}".strip()
    if lang == "ja":
        if any(term in title for term in JA_INTERVIEW_TERMS):
            return True
        if ("「" in title or "『" in title) and any(p in title for p in JA_KEY_FIGURES):
            return True
        return False

    lower = combined.lower()
    lower_title = title.lower()
    if any(phrase in lower_title for phrase in FOREIGN_INTERVIEW_PHRASES):
        return True
    has_quote = any(q in title for q in ("'", "‘", "’", '"', "“", "”", "«", "»"))
    if has_quote and any(p in lower for p in FOREIGN_KEY_FIGURES):
        return True
    return False


def _contains_any(text_lower: str, keywords: tuple[str, ...]) -> bool:
    return any(kw.lower() in text_lower for kw in keywords)


def classify_category(
    title: str,
    summary: str,
    lang: str,
    original_title: str = "",
    raw_category: str = "",
) -> str:
    """Classify an item into the unified categories (never auto-assigns 'trivia')."""
    if raw_category == "video":
        return "video"

    combined = f"{title} {summary} {original_title}".strip()
    lower = combined.lower()
    title_only_lower = f"{title} {original_title}".lower()

    if _contains_any(lower, LAMASIA_KEYWORDS):
        # Avoid flagging general first-team match/training articles just because summary mentions a La Masia graduate
        if _contains_any(title_only_lower, LAMASIA_KEYWORDS) or any(
            k in lower for k in ("barça atlètic", "barca atletic", "barça atletic", "bチーム", "バルサb", "下部組織", "フベニール", "juvenil")
        ):
            return "lamasia"
    if _contains_any(title_only_lower, TRANSFER_KEYWORDS):
        return "transfer"
    if _contains_any(lower, CLUB_KEYWORDS):
        if _contains_any(title_only_lower, CLUB_KEYWORDS):
            return "club"
    if is_interview_entry(title, summary, lang) or (
        original_title and is_interview_entry(original_title, summary, lang)
    ):
        return "interview"
    return "team"


def clean_google_news_title(title: str, source_name: str) -> str:
    t = (title or "").strip()
    for suffix in (
        f" - {source_name}",
        " - FCバルセロナ公式サイト",
        " - FC Barcelona",
    ):
        if suffix and t.endswith(suffix):
            t = t[: -len(suffix)].strip()
    if " - " in t:
        head, tail = t.rsplit(" - ", 1)
        if tail.strip() and len(tail.strip()) <= 35 and len(head.strip()) >= 8:
            if source_name and tail.strip().lower() in source_name.lower():
                t = head.strip()
    return t


def parse_datetime_jst(raw: str) -> datetime | None:
    text = (raw or "").strip()
    if not text:
        return None
    try:
        dt = email.utils.parsedate_to_datetime(text)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(JST)
    except Exception:
        pass
    try:
        iso = text.replace("Z", "+00:00")
        dt = datetime.fromisoformat(iso)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(JST)
    except Exception:
        return None


def format_date_label(date_str: str) -> str:
    try:
        dt = datetime.strptime(date_str, "%Y-%m-%d")
        return f"{dt.month}/{dt.day}（{WEEKDAYS_JA[dt.weekday()]}）"
    except Exception:
        return date_str


def format_month_label(month_str: str) -> str:
    try:
        year, month = month_str.split("-")
        return f"{int(year)}年{int(month)}月"
    except Exception:
        return month_str


def normalize_sources(item: dict) -> list[dict]:
    """Normalize item['sources'] list and deduplicate by canonical URL."""
    raw_sources = item.get("sources")
    normalized: list[dict] = []
    seen_urls: set[str] = set()

    def _add_source(entry: dict) -> None:
        if not isinstance(entry, dict):
            return
        name = str(entry.get("name") or entry.get("source") or "").strip()
        url = str(entry.get("url") or "").strip()
        if not name and not url:
            return
        lang = str(entry.get("lang") or "").strip().lower()
        if lang not in ("ja", "en", "es"):
            lang = ""
        tr_url = str(entry.get("translate_url") or "").strip()
        if not tr_url and url and lang in ("en", "es"):
            tr_url = build_translate_url(url, lang)
        key = canonical_url_key(url) if url else f"name:{name.lower()}"
        if key in seen_urls:
            return
        seen_urls.add(key)
        src_obj = {"name": name, "url": url}
        if lang:
            src_obj["lang"] = lang
        if tr_url:
            src_obj["translate_url"] = tr_url
        normalized.append(src_obj)

    if isinstance(raw_sources, list) and raw_sources:
        for s in raw_sources:
            _add_source(s)

    if not normalized:
        top_name = str(item.get("source") or "").strip()
        top_url = str(item.get("url") or "").strip()
        top_lang = str(item.get("lang") or "").strip().lower()
        top_tr = str(item.get("translate_url") or "").strip()
        if top_name or top_url:
            _add_source(
                {
                    "name": top_name,
                    "url": top_url,
                    "lang": top_lang,
                    "translate_url": top_tr,
                }
            )

    return normalized


def normalize_usage(raw_usage) -> dict:
    """Normalize usage field to {'status': 'unused'|'used'|'skipped', 'episode': int|None}."""
    if isinstance(raw_usage, dict):
        raw_status = str(raw_usage.get("status") or "unused").strip()
        status = USAGE_ALIASES.get(raw_status, USAGE_ALIASES.get(raw_status.lower(), "unused"))
        ep = raw_usage.get("episode")
        episode: int | None = None
        if ep is not None and str(ep).strip() != "":
            try:
                episode = int(ep)
            except (TypeError, ValueError):
                episode = None
        if status != "used":
            episode = None
        return {"status": status, "episode": episode}

    if isinstance(raw_usage, str):
        text = raw_usage.strip()
        if not text:
            return {"status": "unused", "episode": None}
        m = re.search(r"第?\s*(\d+)\s*回", text)
        if m:
            return {"status": "used", "episode": int(m.group(1))}
        status = USAGE_ALIASES.get(text, USAGE_ALIASES.get(text.lower(), "unused"))
        return {"status": status, "episode": None}

    return {"status": "unused", "episode": None}


def infer_reliability_for_item(item: dict, cluster_source_count: int = 1) -> str:
    if is_official_source(item):
        return "confirmed"
    own_groups = {
        g
        for g in (
            normalize_source_group(s.get("name", ""), s.get("url", ""))
            for s in (item.get("sources") or [])
        )
        if g
    }
    if max(cluster_source_count, len(own_groups)) >= 2:
        return "reported"
    has_url = any(is_valid_http_url(s.get("url", "")) for s in (item.get("sources") or [])) or is_valid_http_url(
        item.get("url", "")
    )
    has_name = any(bool((s.get("name") or "").strip()) for s in (item.get("sources") or [])) or bool(
        (item.get("source") or "").strip()
    )
    if has_url and has_name:
        return "rumor"
    return "unverified"


def normalize_item(raw: dict, fallback_month: str = "") -> dict:
    """Normalize any news item (legacy, current, or minimal Muse PR entry) to schema v2."""
    item = dict(raw)

    # Transient metadata (prefixed with '_')
    transient = {k: v for k, v in item.items() if k.startswith("_")}

    # Sources & representative source/url sync
    sources = normalize_sources(item)
    primary = sources[0] if sources else {}
    url = str(item.get("url") or primary.get("url") or "").strip()
    source = str(item.get("source") or primary.get("name") or "").strip()
    lang = str(item.get("lang") or primary.get("lang") or "").strip().lower()
    if lang not in ("ja", "en", "es"):
        lang = "ja" if has_japanese(str(item.get("title") or "")) else (lang or "en")
    translate_url = str(item.get("translate_url") or primary.get("translate_url") or "").strip()
    if not translate_url and url and lang in ("en", "es"):
        translate_url = build_translate_url(url, lang)

    if not sources and (source or url):
        src_obj = {"name": source, "url": url}
        if lang in ("ja", "en", "es"):
            src_obj["lang"] = lang
        if translate_url:
            src_obj["translate_url"] = translate_url
        sources = [src_obj]

    # Dates & timestamps
    published_at = str(item.get("published_at") or "").strip()
    date_str = str(item.get("date") or "").strip()
    time_str = str(item.get("time") or "").strip()
    pub_dt = parse_datetime_jst(published_at) if published_at else None
    if pub_dt is None and date_str:
        dt_candidate = f"{date_str}T{time_str or '00:00'}:00+09:00"
        pub_dt = parse_datetime_jst(dt_candidate)
    if pub_dt is not None:
        if not date_str:
            date_str = pub_dt.strftime("%Y-%m-%d")
        if not published_at:
            published_at = pub_dt.isoformat()
        if "time" not in item and time_str == "":
            time_str = pub_dt.strftime("%H:%M")

    month_str = str(item.get("month") or "").strip()
    if not re.match(r"^\d{4}-\d{2}$", month_str):
        if re.match(r"^\d{4}-\d{2}-\d{2}$", date_str):
            month_str = date_str[:7]
        elif re.match(r"^\d{4}-\d{2}$", fallback_month):
            month_str = fallback_month

    date_label = str(item.get("date_label") or "").strip() or (
        format_date_label(date_str) if date_str else ""
    )

    # ID
    item_id = str(item.get("id") or "").strip()
    if not item_id and url:
        item_id = make_item_id(url)

    # Text fields
    title = str(item.get("title") or "").strip()
    original_title = str(item.get("original_title") or title).strip()
    summary = str(item.get("summary") or "").strip()

    # Category normalization (preserve valid v2 categories; migrate legacy ones)
    raw_cat = str(item.get("category") or "").strip()
    if raw_cat in CATEGORY_LABELS:
        category = raw_cat
    elif raw_cat in CATEGORY_ALIASES:
        category = CATEGORY_ALIASES[raw_cat]
    elif raw_cat.lower() in CATEGORY_ALIASES:
        category = CATEGORY_ALIASES[raw_cat.lower()]
    else:
        category = classify_category(
            title=title,
            summary=summary,
            lang=lang,
            original_title=original_title,
            raw_category=raw_cat,
        )

    # Added by
    added_by = str(item.get("added_by") or "actions").strip().lower()
    if added_by not in ADDED_BY_VALUES:
        added_by = "actions"

    # Verification
    raw_ver = str(item.get("verification") or "unverified").strip()
    verification = VERIFICATION_ALIASES.get(
        raw_ver, VERIFICATION_ALIASES.get(raw_ver.lower(), "unverified")
    )

    # Usage
    usage = normalize_usage(item.get("usage"))

    # Reliability
    raw_rel = str(item.get("reliability") or "").strip()
    if raw_rel in RELIABILITY_LABELS:
        reliability = raw_rel
    elif raw_rel in RELIABILITY_ALIASES:
        reliability = RELIABILITY_ALIASES[raw_rel]
    elif raw_rel.lower() in RELIABILITY_ALIASES:
        reliability = RELIABILITY_ALIASES[raw_rel.lower()]
    else:
        reliability = infer_reliability_for_item(
            {
                "source": source,
                "url": url,
                "sources": sources,
                "_is_official_feed": transient.get("_is_official_feed"),
                "_source_url": transient.get("_source_url", ""),
            },
            cluster_source_count=1,
        )

    cluster_id = str(item.get("cluster_id") or "").strip()
    ai_translated = bool(item.get("ai_translated", False))

    result = {
        "id": item_id,
        "month": month_str,
        "date": date_str,
        "date_label": date_label,
        "time": time_str,
        "published_at": published_at,
        "category": category,
        "source": source,
        "lang": lang,
        "title": title,
        "original_title": original_title,
        "summary": summary,
        "url": url,
        "translate_url": translate_url,
        "reliability": reliability,
        "sources": sources,
        "usage": usage,
        "verification": verification,
        "added_by": added_by,
        "cluster_id": cluster_id,
        "ai_translated": ai_translated,
    }
    result.update(transient)
    return result


def collect_item_url_keys(item: dict) -> set[str]:
    keys: set[str] = set()
    for raw_url in [item.get("url", "")] + [
        s.get("url", "") for s in (item.get("sources") or []) if isinstance(s, dict)
    ]:
        k = canonical_url_key(raw_url)
        if k:
            keys.add(k)
    return keys


def item_quality_key(item: dict) -> tuple:
    protected = 1 if is_protected_item(item) else 0
    used = 1 if (item.get("usage") or {}).get("status") == "used" else 0
    verified = 1 if item.get("verification") == "verified" else 0
    rel_rank = {"confirmed": 3, "reported": 2, "rumor": 1, "unverified": 0}.get(
        item.get("reliability", "unverified"), 0
    )
    title = item.get("title", "")
    ja_ok = 1 if has_japanese(title) and not is_untranslated_title(title) else 0
    has_summary = 1 if (item.get("summary") or "").strip() else 0
    ai_tr = 1 if item.get("ai_translated") else 0
    return (
        protected,
        verified,
        used,
        rel_rank,
        ja_ok,
        has_summary,
        ai_tr,
        item.get("published_at", ""),
    )


def _published_delta_hours(a: dict, b: dict) -> float | None:
    dt_a = parse_datetime_jst(a.get("published_at", ""))
    dt_b = parse_datetime_jst(b.get("published_at", ""))
    if dt_a is None or dt_b is None:
        return None
    return abs((dt_a - dt_b).total_seconds()) / 3600.0


def is_same_topic(a: dict, b: dict) -> bool:
    """Return True when two distinct articles clearly cover the same news topic."""
    # Exact canonical URL match counts as same topic (though normally already merged)
    if collect_item_url_keys(a) & collect_item_url_keys(b):
        return True

    # Don't merge unrelated YouTube videos together into a single cluster
    if a.get("category") == "video" and b.get("category") == "video":
        return False

    exact_a = {
        k
        for k in (
            normalize_title_key(a.get("title", "")),
            normalize_title_key(a.get("original_title", "")),
        )
        if k
    }
    exact_b = {
        k
        for k in (
            normalize_title_key(b.get("title", "")),
            normalize_title_key(b.get("original_title", "")),
        )
        if k
    }
    if exact_a & exact_b:
        return True

    delta_h = _published_delta_hours(a, b)
    if delta_h is None or delta_h > 72.0:
        return False

    # Avoid clustering video items loosely with articles unless titles strongly match
    if a.get("category") == "video" or b.get("category") == "video":
        r_t, j_t = title_similarity(a.get("title", ""), b.get("title", ""))
        return r_t >= 0.78 or j_t >= 0.62

    ta = normalize_title_for_similarity(a.get("title", ""))
    tb = normalize_title_for_similarity(b.get("title", ""))
    if len(ta) >= 6 and len(tb) >= 6:
        r_t, j_t = title_similarity(a.get("title", ""), b.get("title", ""))
        if r_t >= 0.68 or j_t >= 0.50:
            return True
        if (
            is_official_source(a)
            and is_official_source(b)
            and a.get("lang") != b.get("lang")
            and delta_h <= 48.0
            and (r_t >= 0.55 or j_t >= 0.45)
        ):
            return True

    oa = normalize_title_for_similarity(a.get("original_title", ""))
    ob = normalize_title_for_similarity(b.get("original_title", ""))
    if len(oa) >= 12 and len(ob) >= 12:
        r_orig = difflib.SequenceMatcher(None, oa, ob).ratio()
        if r_orig >= 0.72:
            return True

    return False


def _merge_exact_duplicates(items: list[dict]) -> tuple[list[dict], int]:
    """Collapse only exact ID or exact canonical URL duplicates; keep distinct URLs."""
    ordered = sorted(
        items,
        key=lambda x: (1 if is_protected_item(x) else 0, x.get("published_at", "")),
        reverse=True,
    )
    kept: list[dict] = []
    id_to_idx: dict[str, int] = {}
    url_to_idx: dict[str, int] = {}
    removed = 0

    for cand in ordered:
        match_idx = None
        cid = cand.get("id", "")
        if cid and cid in id_to_idx:
            match_idx = id_to_idx[cid]
        if match_idx is None:
            for uk in collect_item_url_keys(cand):
                if uk in url_to_idx:
                    match_idx = url_to_idx[uk]
                    break

        if match_idx is None:
            idx = len(kept)
            kept.append(cand)
            if cid:
                id_to_idx[cid] = idx
            for uk in collect_item_url_keys(cand):
                url_to_idx[uk] = idx
        else:
            removed += 1
            existing = kept[match_idx]
            # Protected items (Muse / verified / excluded) must never be replaced
            if is_protected_item(existing):
                continue
            if is_protected_item(cand) or item_quality_key(cand) > item_quality_key(existing):
                kept[match_idx] = cand
                new_cid = cand.get("id", "")
                if new_cid:
                    id_to_idx[new_cid] = match_idx
                for uk in collect_item_url_keys(cand):
                    url_to_idx[uk] = match_idx

    return kept, removed


def assign_clusters_and_reliability(items: list[dict]) -> tuple[list[dict], int]:
    """Keep all non-identical-URL articles, cluster same-topic items, and auto-rate
    non-protected Actions items."""
    deduped, removed = _merge_exact_duplicates(items)

    # Separate excluded items (do not cluster them with visible items)
    active_items = [it for it in deduped if it.get("verification") != "excluded"]
    n = len(active_items)
    parent = list(range(n))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    for i in range(n):
        for j in range(i + 1, n):
            if is_same_topic(active_items[i], active_items[j]):
                union(i, j)

    groups: dict[int, list[dict]] = {}
    for idx, it in enumerate(active_items):
        groups.setdefault(find(idx), []).append(it)

    for members in groups.values():
        # Distinct media group count within the topic cluster
        media_groups: set[str] = set()
        for m in members:
            for src in m.get("sources") or []:
                g = normalize_source_group(src.get("name", ""), src.get("url", ""))
                if g:
                    media_groups.add(g)
            g_top = normalize_source_group(m.get("source", ""), m.get("url", ""))
            if g_top:
                media_groups.add(g_top)

        cluster_source_count = len(media_groups)

        if len(members) >= 2:
            rep = max(members, key=item_quality_key)
            cluster_id = f"cl-{rep.get('id', '')}" if rep.get("id") else ""
        else:
            cluster_id = ""

        for m in members:
            # Keep Muse's explicit cluster_id if it set one and cluster is singleton, else assign
            if not is_protected_item(m) or not m.get("cluster_id"):
                m["cluster_id"] = cluster_id
            elif cluster_id:
                m["cluster_id"] = cluster_id

            # Auto-assign reliability only for non-protected Actions items
            if not is_protected_item(m):
                m["reliability"] = infer_reliability_for_item(
                    m, cluster_source_count=cluster_source_count
                )

    # Sort newest first
    deduped.sort(key=lambda x: x.get("published_at", ""), reverse=True)

    # Enforce monthly cap while protecting Muse / verified / excluded / used items
    if len(deduped) > MAX_ITEMS_PER_MONTH:
        protected_or_used = [
            it
            for it in deduped
            if is_protected_item(it) or (it.get("usage") or {}).get("status") == "used"
        ]
        regular = [
            it
            for it in deduped
            if not is_protected_item(it)
            and (it.get("usage") or {}).get("status") != "used"
        ]
        keep_regular_count = max(0, MAX_ITEMS_PER_MONTH - len(protected_or_used))
        removed += max(0, len(regular) - keep_regular_count)
        deduped = protected_or_used + regular[:keep_regular_count]
        deduped.sort(key=lambda x: x.get("published_at", ""), reverse=True)

    return deduped, removed


def process_months(months: dict[str, list[dict]]) -> tuple[dict[str, list[dict]], int]:
    processed: dict[str, list[dict]] = {}
    total_removed = 0
    for month, items in months.items():
        norm_items = [normalize_item(it, fallback_month=month) for it in items]
        result, removed = assign_clusters_and_reliability(norm_items)
        processed[month] = result
        total_removed += removed
    return processed, total_removed


RETRYABLE_HTTP_STATUSES = {429, 500, 502, 503, 504}
RETRY_DELAYS_SECONDS = (2, 5)


def urlopen_with_retry(req: urllib.request.Request, timeout: int) -> bytes:
    max_attempts = len(RETRY_DELAYS_SECONDS) + 1
    for attempt in range(max_attempts):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except urllib.error.HTTPError as exc:
            if exc.code not in RETRYABLE_HTTP_STATUSES or attempt == max_attempts - 1:
                raise
            delay = RETRY_DELAYS_SECONDS[attempt]
            print(
                f"[WARN] Transient HTTP {exc.code}; retrying in {delay}s ({attempt + 1}/{max_attempts - 1})",
                file=sys.stderr,
            )
            time.sleep(delay)
        except (urllib.error.URLError, TimeoutError) as exc:
            if attempt == max_attempts - 1:
                raise
            delay = RETRY_DELAYS_SECONDS[attempt]
            print(
                f"[WARN] Transient network error ({exc}); retrying in {delay}s ({attempt + 1}/{max_attempts - 1})",
                file=sys.stderr,
            )
            time.sleep(delay)
    raise RuntimeError("Unreachable retry loop exit")


def fetch_url(url: str) -> bytes:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml, */*",
        },
    )
    return urlopen_with_retry(req, timeout=REQUEST_TIMEOUT)


def parse_feed_xml(xml_bytes: bytes, feed: dict, now_jst: datetime) -> list[dict]:
    root = ET.fromstring(xml_bytes)
    cutoff = now_jst - timedelta(days=MAX_AGE_DAYS)
    results: list[dict] = []

    is_atom = root.tag.endswith("feed")
    elements = root.findall(f"{ATOM_NS}entry") if is_atom else root.findall(".//item")
    if not elements and not is_atom:
        elements = root.findall(f".//{ATOM_NS}entry")

    for el in elements:
        if len(results) >= feed.get("limit", 20):
            break

        if is_atom:
            title_el = el.find(f"{ATOM_NS}title")
            link = ""
            for link_el in el.findall(f"{ATOM_NS}link"):
                rel = (link_el.attrib.get("rel") or "alternate").lower()
                if rel == "alternate" and link_el.attrib.get("href"):
                    link = link_el.attrib["href"].strip()
                    break
            if not link:
                link_el = el.find(f"{ATOM_NS}link")
                if link_el is not None:
                    link = (link_el.attrib.get("href") or "").strip()
            pub_el = el.find(f"{ATOM_NS}published")
            if pub_el is None:
                pub_el = el.find(f"{ATOM_NS}updated")
            summary_el = el.find(f"{ATOM_NS}summary")
            if summary_el is None:
                summary_el = el.find(f"{ATOM_NS}content")
            if summary_el is None:
                media_group = el.find(f"{MEDIA_NS}group")
                if media_group is not None:
                    summary_el = media_group.find(f"{MEDIA_NS}description")
            source_name = feed["name"]
            source_url = ""
        else:
            title_el = el.find("title")
            link_el = el.find("link")
            link = (link_el.text or "").strip() if link_el is not None else ""
            pub_el = el.find("pubDate")
            if pub_el is None:
                pub_el = el.find("{http://purl.org/dc/elements/1.1/}date")
            summary_el = el.find("description")
            if summary_el is None:
                summary_el = el.find(f"{CONTENT_NS}encoded")
            source_el = el.find("source")
            if source_el is not None and (source_el.text or "").strip():
                source_name = source_el.text.strip()
                source_url = (source_el.attrib.get("url") or "").strip()
            else:
                source_name = feed["name"]
                source_url = ""

        raw_title = strip_html(title_el.text if title_el is not None and title_el.text else "")
        if not raw_title or not link:
            continue

        if feed.get("is_google_news"):
            raw_title = clean_google_news_title(raw_title, source_name)

        if feed.get("is_youtube") and is_youtube_short(raw_title, link):
            continue

        if is_non_football_url(link) or is_non_news_entry(raw_title, link):
            continue

        raw_summary = strip_html(summary_el.text if summary_el is not None and summary_el.text else "")
        if feed.get("is_google_news"):
            raw_summary = ""
        elif len(raw_summary) > 360:
            raw_summary = raw_summary[:357].rstrip() + "..."

        if feed.get("require_barca_jp"):
            haystack = f"{raw_title} {raw_summary}"
            if not any(kw in haystack for kw in BARCA_JP_KEYWORDS):
                continue

        pub_dt = parse_datetime_jst(pub_el.text if pub_el is not None and pub_el.text else "")
        if pub_dt is None:
            continue
        if pub_dt < cutoff or pub_dt > now_jst + timedelta(days=1):
            continue

        lang = feed["lang"]
        is_official = bool(feed.get("is_official_feed")) or _url_matches_official_domain(
            source_url
        ) or _url_matches_official_domain(link) or _name_matches_official_source(source_name)

        if feed.get("category") == "video":
            category = "video"
        else:
            category = classify_category(
                title=raw_title,
                summary=raw_summary,
                lang=lang,
                original_title=raw_title,
                raw_category=feed.get("category", "team"),
            )

        date_str = pub_dt.strftime("%Y-%m-%d")
        month_str = pub_dt.strftime("%Y-%m")
        time_str = pub_dt.strftime("%H:%M")

        summary_display = ""
        if lang == "ja" and raw_summary:
            summary_display = (
                raw_summary if len(raw_summary) <= 130 else raw_summary[:127].rstrip() + "…"
            )

        tr_url = build_translate_url(link, lang)
        source_entry = {"name": source_name, "url": link}
        if lang in ("ja", "en", "es"):
            source_entry["lang"] = lang
        if tr_url:
            source_entry["translate_url"] = tr_url

        item = {
            "id": make_item_id(link),
            "month": month_str,
            "date": date_str,
            "date_label": format_date_label(date_str),
            "time": time_str,
            "published_at": pub_dt.isoformat(),
            "category": category,
            "source": source_name,
            "lang": lang,
            "title": raw_title,
            "original_title": raw_title,
            "summary": summary_display,
            "url": link,
            "translate_url": tr_url,
            "reliability": "confirmed" if is_official else "rumor",
            "sources": [source_entry],
            "usage": {"status": "unused", "episode": None},
            "verification": "unverified",
            "added_by": "actions",
            "cluster_id": "",
            "ai_translated": False,
        }
        if is_official:
            item["_is_official_feed"] = True
        if source_url:
            item["_source_url"] = source_url
        if lang != "ja" and raw_summary:
            item["_raw_summary"] = raw_summary

        results.append(item)

    return results


def load_existing_months(news_dir: Path) -> dict[str, dict[str, dict]]:
    months: dict[str, dict[str, dict]] = {}
    if not news_dir.exists():
        return months
    for path in sorted(news_dir.glob("????-??.json")):
        month = path.stem
        try:
            with path.open(encoding="utf-8") as f:
                data = json.load(f)
            by_id: dict[str, dict] = {}
            for raw_item in data.get("items", []):
                item = normalize_item(raw_item, fallback_month=month)
                item_id = item.get("id")
                if item_id:
                    by_id[item_id] = item
            months[month] = by_id
        except Exception as exc:
            print(f"[WARN] Failed to load {path}: {exc}", file=sys.stderr)
    return months


def merge_items(
    existing_months: dict[str, dict[str, dict]],
    fetched_items: list[dict],
) -> tuple[dict[str, list[dict]], int]:
    merged: dict[str, dict[str, dict]] = {
        m: dict(items) for m, items in existing_months.items()
    }

    # Build cross-month lookup tables so Muse/verified/excluded items are never duplicated
    # even if a feed reports a slightly different publish date / month.
    existing_by_id: dict[str, dict] = {}
    existing_by_url: dict[str, dict] = {}
    for item_map in merged.values():
        for item_id, ex in item_map.items():
            existing_by_id[item_id] = ex
            for uk in collect_item_url_keys(ex):
                # Prefer protected item in URL map if conflict exists
                prev = existing_by_url.get(uk)
                if prev is None or (is_protected_item(ex) and not is_protected_item(prev)):
                    existing_by_url[uk] = ex

    added_count = 0

    for raw_item in fetched_items:
        item = normalize_item(raw_item)
        item_id = item["id"]
        item_url_keys = collect_item_url_keys(item)

        matched_existing = existing_by_id.get(item_id)
        if matched_existing is None:
            for uk in item_url_keys:
                if uk in existing_by_url:
                    matched_existing = existing_by_url[uk]
                    break

        if matched_existing is not None:
            # Never touch Muse-added, verified, or excluded entries
            if is_protected_item(matched_existing):
                continue
            # Keep already AI-translated or Japanese entries intact
            if matched_existing.get("ai_translated") or matched_existing.get("lang") == "ja":
                continue
            # Refresh transient helper fields on untranslated foreign items
            if item.get("_raw_summary") and not matched_existing.get("_raw_summary"):
                matched_existing["_raw_summary"] = item["_raw_summary"]
            if item.get("_is_official_feed"):
                matched_existing["_is_official_feed"] = True
            if item.get("_source_url") and not matched_existing.get("_source_url"):
                matched_existing["_source_url"] = item["_source_url"]
            continue

        month = item["month"]
        month_map = merged.setdefault(month, {})
        month_map[item_id] = item
        existing_by_id[item_id] = item
        for uk in item_url_keys:
            existing_by_url[uk] = item
        added_count += 1

    final_months: dict[str, list[dict]] = {}
    for month, item_map in merged.items():
        norm_list = list(item_map.values())
        final_months[month], _ = assign_clusters_and_reliability(norm_list)

    return final_months, added_count


def apply_gemini_results(items_by_id: dict[str, dict], ai_results: list[dict]) -> int:
    applied = 0
    allowed_ai_cats = {"team", "interview", "transfer", "club", "lamasia"}
    for rec in ai_results:
        if not isinstance(rec, dict):
            continue
        item_id = rec.get("id")
        if not item_id or item_id not in items_by_id:
            continue
        target = items_by_id[item_id]
        if is_protected_item(target):
            continue
        title_ja = strip_html(str(rec.get("title_ja") or "")).strip()
        summary_ja = strip_html(str(rec.get("summary_ja") or "")).strip()
        if not title_ja or not has_japanese(title_ja) or is_untranslated_title(title_ja):
            continue
        target["title"] = title_ja
        target["summary"] = summary_ja
        target["ai_translated"] = True

        if target.get("category") != "video":
            ai_cat = str(rec.get("category") or "").strip().lower()
            if ai_cat in allowed_ai_cats:
                target["category"] = ai_cat
            elif rec.get("is_interview") is True:
                target["category"] = "interview"
        applied += 1
    return applied


def call_gemini_batch(batch: list[dict], api_key: str, model: str) -> list[dict]:
    payload_items = [
        {
            "id": it["id"],
            "lang": it["lang"],
            "source": it["source"],
            "category": it["category"],
            "original_title": it.get("original_title") or it["title"],
            "raw_summary": it.get("_raw_summary", ""),
        }
        for it in batch
    ]

    prompt = (
        "あなたはFCバルセロナ専門ニュースサイトの編集者です。\n"
        "以下の外国語（英語・スペイン語）記事リストを読み、各記事についてJSON配列で返してください。\n"
        '出力スキーマ: [{"id": "...", "title_ja": "...", "summary_ja": "...", "category": "team|interview|transfer|club|lamasia", "is_interview": true/false}]\n'
        "ルール:\n"
        "- title_ja: 必ず自然な日本語見出し（50文字以内目安）に翻訳・要約すること。英語・スペイン語の原文をそのまま残すことは絶対に禁止。「How to watch ...」「When and where to watch ...」等の視聴ガイド記事は「○○戦の放送予定・視聴方法」のような日本語にする。監督・選手・幹部の会見や発言記事は「フリック監督『〜』」のように発言者が分かる形にする。\n"
        '- summary_ja: 入力の original_title / raw_summary に書かれている事実のみに基づく1〜2文の日本語要約（100文字以内目安）。推測や事実の追加は絶対に禁止。材料が乏しい場合は空文字 "" にする。\n'
        "- category: 以下から最も適切な1つを選ぶ。\n"
        "  - team: 試合結果、戦術、練習、負傷、招集、日程、視聴予定などチーム全般\n"
        "  - interview: 監督・選手・幹部の会見、インタビュー、発言が中心\n"
        "  - transfer: 移籍噂、補強、放出、契約延長、ローン\n"
        "  - club: 会長、理事会、財政、スポンサー、カンプ・ノウ、運営、連帯貢献金など\n"
        "  - lamasia: ラ・マシア、バルサ・アトレティック（Bチーム）、ユース出身若手\n"
        "- is_interview: 監督・選手・クラブ幹部の会見、インタビュー、コメント、発言が中心の記事なら true、それ以外は false。\n"
        "- 選手・監督・幹部名は自然なカタカナ表記にする（ハンジ・フリック、ラミン・ヤマル、ペドリ、ラフィーニャ、フレンキー・デ・ヨング、ガビ、パウ・クバルシ、フェルミン・ロペス、ダニ・オルモ、アレハンドロ・バルデ、ジュール・クンデ、ロナルド・アラウホ、ジョアン・カンセロ、ジョアン・ラポルタ、デコ、ラファ・ユステ、エリック・ガルシア等）。\n"
        "- 入力に含まれるすべての id を1件も漏らさずそのまま維持して返すこと。\n\n"
        f"入力:\n{json.dumps(payload_items, ensure_ascii=False)}"
    )

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "temperature": 0.2,
        },
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
        },
        method="POST",
    )
    raw = urlopen_with_retry(req, timeout=45)
    data = json.loads(raw.decode("utf-8"))

    candidates = data.get("candidates") or []
    if not candidates:
        raise ValueError("No candidates returned from Gemini API")
    parts = candidates[0].get("content", {}).get("parts") or []
    text = "".join(p.get("text", "") for p in parts).strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    parsed = json.loads(text)
    if not isinstance(parsed, list):
        raise ValueError("Gemini API response is not a JSON array")
    return parsed


def translate_with_gemini(months: dict[str, list[dict]]) -> int:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        print("[INFO] GEMINI_API_KEY is not set; skipping AI translation/summarization.")
        return 0

    model = os.environ.get("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL
    try:
        max_items = int(os.environ.get("MAX_AI_ITEMS_PER_RUN", str(DEFAULT_MAX_AI_ITEMS)))
    except ValueError:
        max_items = DEFAULT_MAX_AI_ITEMS

    if max_items <= 0:
        return 0

    candidates: list[dict] = []
    for month in sorted(months.keys(), reverse=True):
        for it in months[month]:
            if is_protected_item(it):
                continue
            if (it.get("lang") != "ja" and not it.get("ai_translated")) or is_untranslated_title(
                it.get("title", "")
            ):
                candidates.append(it)

    if not candidates:
        print("[INFO] No new foreign-language items to translate.")
        return 0

    candidates.sort(key=lambda it: it.get("published_at", ""), reverse=True)
    targets = candidates[:max_items]
    by_id = {it["id"]: it for it in targets}
    total_applied = 0

    print(f"[INFO] Translating {len(targets)} items with {model}...")
    for i in range(0, len(targets), AI_BATCH_SIZE):
        batch = targets[i : i + AI_BATCH_SIZE]
        batch_num = i // AI_BATCH_SIZE + 1
        try:
            ai_results = call_gemini_batch(batch, api_key, model)
            applied = apply_gemini_results(by_id, ai_results)
            total_applied += applied
            print(f"  [OK] Batch {batch_num}: applied {applied}/{len(batch)}")

            missing = [
                it
                for it in batch
                if not it.get("ai_translated") or is_untranslated_title(it.get("title", ""))
            ]
            if missing:
                print(
                    f"  [INFO] Retrying {len(missing)} missing/untranslated item(s) from batch {batch_num}..."
                )
                retry_results = call_gemini_batch(missing, api_key, model)
                retry_applied = apply_gemini_results(by_id, retry_results)
                total_applied += retry_applied
                print(
                    f"  [OK] Batch {batch_num} retry: applied {retry_applied}/{len(missing)}"
                )
        except urllib.error.HTTPError as exc:
            err_body = ""
            try:
                err_body = exc.read().decode("utf-8", errors="replace")[:300]
            except Exception:
                pass
            print(
                f"  [WARN] Gemini batch {batch_num} HTTP {exc.code}: {err_body}",
                file=sys.stderr,
            )
        except Exception as exc:
            print(
                f"  [WARN] Gemini batch {batch_num} failed: {exc}",
                file=sys.stderr,
            )

    return total_applied


def strip_transient_fields(months: dict[str, list[dict]]) -> dict[str, list[dict]]:
    cleaned: dict[str, list[dict]] = {}
    for month, items in months.items():
        cleaned_items = []
        for it in items:
            copy = {k: v for k, v in it.items() if not k.startswith("_")}
            cleaned_items.append(copy)
        cleaned[month] = cleaned_items
    return cleaned


def save_archives(
    news_dir: Path,
    months: dict[str, list[dict]],
    now_jst: datetime,
) -> bool:
    news_dir.mkdir(parents=True, exist_ok=True)
    cleaned_months = strip_transient_fields(months)
    sorted_month_keys = sorted(cleaned_months.keys(), reverse=True)
    latest_month = sorted_month_keys[0] if sorted_month_keys else ""

    changed = False
    index_months = []
    for month in sorted_month_keys:
        items = cleaned_months[month]
        visible_count = sum(1 for it in items if it.get("verification") != "excluded")
        payload = {
            "schema_version": SCHEMA_VERSION,
            "month": month,
            "label": format_month_label(month),
            "count": visible_count,
            "total_count": len(items),
            "items": items,
        }
        month_path = news_dir / f"{month}.json"
        new_text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
        old_text = month_path.read_text(encoding="utf-8") if month_path.exists() else None
        if new_text != old_text:
            month_path.write_text(new_text, encoding="utf-8")
            changed = True
        index_months.append(
            {
                "month": month,
                "label": format_month_label(month),
                "count": visible_count,
            }
        )

    index_path = news_dir / "index.json"
    old_index = {}
    if index_path.exists():
        try:
            old_index = json.loads(index_path.read_text(encoding="utf-8"))
        except Exception:
            old_index = {}

    if (
        not changed
        and old_index.get("schema_version") == SCHEMA_VERSION
        and old_index.get("months") == index_months
        and old_index.get("latest_month") == latest_month
    ):
        return False

    index_payload = {
        "schema_version": SCHEMA_VERSION,
        "updated_at": now_jst.isoformat(timespec="seconds"),
        "updated_at_label": now_jst.strftime("%Y-%m-%d %H:%M JST"),
        "latest_month": latest_month,
        "months": index_months,
    }
    index_path.write_text(
        json.dumps(index_payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return True


def validate_archives(news_dir: Path) -> list[str]:
    errors: list[str] = []
    if not news_dir.exists():
        return [f"News directory not found: {news_dir}"]

    index_path = news_dir / "index.json"
    if not index_path.exists():
        errors.append("Missing content/data/news/index.json")
        index_data = {}
    else:
        try:
            index_data = json.loads(index_path.read_text(encoding="utf-8"))
        except Exception as exc:
            return [f"Invalid JSON in index.json: {exc}"]

    seen_ids: dict[str, str] = {}
    month_files = sorted(news_dir.glob("????-??.json"))
    if not month_files:
        errors.append("No YYYY-MM.json archive files found")

    month_visible_counts: dict[str, int] = {}

    for path in month_files:
        month = path.stem
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:
            errors.append(f"{path.name}: invalid JSON ({exc})")
            continue

        items = data.get("items")
        if not isinstance(items, list):
            errors.append(f"{path.name}: 'items' must be a list")
            continue

        visible = 0
        for idx, it in enumerate(items):
            prefix = f"{path.name}[{idx}]"
            if not isinstance(it, dict):
                errors.append(f"{prefix}: item must be an object")
                continue

            item_id = it.get("id")
            if not isinstance(item_id, str) or not item_id.strip():
                errors.append(f"{prefix}: missing or empty 'id'")
            elif item_id in seen_ids:
                errors.append(f"{prefix}: duplicate id '{item_id}' (already in {seen_ids[item_id]})")
            else:
                seen_ids[item_id] = path.name

            date_val = str(it.get("date") or "")
            if not re.match(r"^\d{4}-\d{2}-\d{2}$", date_val):
                errors.append(f"{prefix} ({item_id}): invalid 'date' '{date_val}'")

            if str(it.get("month") or "") != month:
                errors.append(f"{prefix} ({item_id}): 'month' '{it.get('month')}' != '{month}'")

            title = str(it.get("title") or "").strip()
            if not title:
                errors.append(f"{prefix} ({item_id}): missing 'title'")

            category = it.get("category")
            if category not in CATEGORY_LABELS:
                errors.append(
                    f"{prefix} ({item_id}): invalid 'category' '{category}' "
                    f"(allowed: {sorted(CATEGORY_LABELS.keys())})"
                )

            reliability = it.get("reliability")
            if reliability not in RELIABILITY_LABELS:
                errors.append(
                    f"{prefix} ({item_id}): invalid 'reliability' '{reliability}' "
                    f"(allowed: {sorted(RELIABILITY_LABELS.keys())})"
                )

            verification = it.get("verification")
            if verification not in VERIFICATION_STATES:
                errors.append(
                    f"{prefix} ({item_id}): invalid 'verification' '{verification}' "
                    f"(allowed: {VERIFICATION_STATES})"
                )
            elif verification != "excluded":
                visible += 1

            added_by = it.get("added_by")
            if added_by not in ADDED_BY_VALUES:
                errors.append(
                    f"{prefix} ({item_id}): invalid 'added_by' '{added_by}' "
                    f"(allowed: {ADDED_BY_VALUES})"
                )

            usage = it.get("usage")
            if not isinstance(usage, dict):
                errors.append(f"{prefix} ({item_id}): 'usage' must be an object")
            else:
                ustatus = usage.get("status")
                uep = usage.get("episode")
                if ustatus not in USAGE_STATUSES:
                    errors.append(
                        f"{prefix} ({item_id}): invalid 'usage.status' '{ustatus}' "
                        f"(allowed: {USAGE_STATUSES})"
                    )
                if ustatus == "used":
                    if not isinstance(uep, int) or uep <= 0:
                        errors.append(
                            f"{prefix} ({item_id}): 'usage.episode' must be a positive int when status=='used'"
                        )
                elif uep is not None:
                    errors.append(
                        f"{prefix} ({item_id}): 'usage.episode' must be null when status!='used'"
                    )

            sources = it.get("sources")
            if not isinstance(sources, list) or len(sources) == 0:
                errors.append(f"{prefix} ({item_id}): 'sources' must be a non-empty list")
            else:
                for s_idx, src in enumerate(sources):
                    if not isinstance(src, dict):
                        errors.append(f"{prefix} ({item_id}).sources[{s_idx}]: must be an object")
                        continue
                    sname = str(src.get("name") or "").strip()
                    surl = str(src.get("url") or "").strip()
                    if not sname:
                        errors.append(f"{prefix} ({item_id}).sources[{s_idx}]: missing 'name'")
                    if not is_valid_http_url(surl):
                        errors.append(
                            f"{prefix} ({item_id}).sources[{s_idx}]: invalid URL '{surl}'"
                        )

        month_visible_counts[month] = visible
        if data.get("count") != visible:
            errors.append(
                f"{path.name}: 'count' ({data.get('count')}) does not match non-excluded item count ({visible})"
            )

    # Check index.json consistency
    if isinstance(index_data, dict):
        for entry in index_data.get("months") or []:
            m = entry.get("month")
            if m in month_visible_counts and entry.get("count") != month_visible_counts[m]:
                errors.append(
                    f"index.json: month '{m}' count ({entry.get('count')}) != {month_visible_counts[m]}"
                )

    return errors


def _print_summary(
    prefix: str,
    months: dict[str, list[dict]],
    changed: bool,
    extra: str = "",
) -> None:
    total_items = sum(len(v) for v in months.values())
    cat_counts: dict[str, int] = {}
    rel_counts: dict[str, int] = {}
    clusters: set[str] = set()
    for items in months.values():
        for it in items:
            cat = it.get("category", "team")
            rel = it.get("reliability", "unverified")
            cat_counts[cat] = cat_counts.get(cat, 0) + 1
            rel_counts[rel] = rel_counts.get(rel, 0) + 1
            if it.get("cluster_id"):
                clusters.add(it["cluster_id"])
    print(
        f"[{prefix}] {extra}total={total_items}, clusters={len(clusters)}, "
        f"changed={changed}, categories={cat_counts}, reliability={rel_counts}"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Fetch, normalize, and validate barca.fm news archives.")
    parser.add_argument(
        "--normalize-only",
        action="store_true",
        help="Normalize existing archives, re-cluster, and re-assign reliability without network calls.",
    )
    parser.add_argument(
        "--validate",
        action="store_true",
        help="Validate schema, ID uniqueness, and field values of content/data/news/*.json.",
    )
    args = parser.parse_args(argv)

    if args.validate:
        errors = validate_archives(NEWS_DIR)
        if errors:
            print(f"[ERROR] Validation failed with {len(errors)} error(s):", file=sys.stderr)
            for err in errors:
                print(f"  - {err}", file=sys.stderr)
            return 1
        print("[OK] All news archive files passed validation.")
        return 0

    now_jst = datetime.now(JST)
    existing_months = load_existing_months(NEWS_DIR)

    if args.normalize_only:
        months_as_lists = {m: list(v.values()) for m, v in existing_months.items()}
        processed, removed = process_months(months_as_lists)
        changed = save_archives(NEWS_DIR, processed, now_jst)
        _print_summary("NORMALIZE", processed, changed, extra=f"exact_dedup={removed}, ")
        return 0

    fetched_all: list[dict] = []
    ok_feeds = 0

    for feed in FEEDS:
        try:
            xml_bytes = fetch_url(feed["url"])
            items = parse_feed_xml(xml_bytes, feed, now_jst)
            fetched_all.extend(items)
            ok_feeds += 1
            print(f"[OK] {feed['name']}: {len(items)} items")
        except Exception as exc:
            print(f"[WARN] {feed['name']} failed: {exc}", file=sys.stderr)

    if ok_feeds == 0 and not existing_months:
        print("[ERROR] All feeds failed and no existing data found.", file=sys.stderr)
        return 1

    merged_months, added_count = merge_items(existing_months, fetched_all)
    translated_count = translate_with_gemini(merged_months)
    merged_months, dedup_removed = process_months(merged_months)
    changed = save_archives(NEWS_DIR, merged_months, now_jst)

    _print_summary(
        "DONE",
        merged_months,
        changed,
        extra=(
            f"feeds={ok_feeds}/{len(FEEDS)}, added={added_count}, "
            f"ai_translated={translated_count}, exact_dedup={dedup_removed}, "
        ),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
