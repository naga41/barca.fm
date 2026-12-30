#!/usr/bin/env python3
"""Fetch FC Barcelona news RSS/Atom feeds, optionally summarize/translate with Gemini API,
and store monthly JSON archives under content/data/news/."""

from __future__ import annotations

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

FEEDS = [
    {
        "name": "FCバルセロナ公式 (JP)",
        "url": "https://news.google.com/rss/search?q=site:fcbarcelona.jp+when:14d&hl=ja&gl=JP&ceid=JP:ja",
        "category": "official",
        "lang": "ja",
        "is_google_news": True,
        "limit": 20,
    },
    {
        "name": "FCバルセロナ公式 (EN)",
        "url": "https://news.google.com/rss/search?q=site:fcbarcelona.com/en/football/first-team/news+when:14d&hl=en&gl=US&ceid=US:en",
        "category": "official",
        "lang": "en",
        "is_google_news": True,
        "limit": 20,
    },
    {
        "name": "FC Barcelona YouTube",
        "url": "https://www.youtube.com/feeds/videos.xml?channel_id=UC14UlmYlSNiQCBe9Eookf_A",
        "category": "video",
        "lang": "en",
        "is_youtube": True,
        "limit": 20,
    },
    {
        "name": "サッカーキング",
        "url": "https://www.soccer-king.jp/feed",
        "category": "jp",
        "lang": "ja",
        "require_barca_jp": True,
        "limit": 20,
    },
    {
        "name": "フットボールチャンネル",
        "url": "https://www.footballchannel.jp/feed/",
        "category": "jp",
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
        "category": "jp",
        "lang": "ja",
        "is_google_news": True,
        "limit": 15,
    },
    {
        "name": "Mundo Deportivo",
        "url": "https://www.mundodeportivo.com/rss/futbol/fc-barcelona",
        "category": "local",
        "lang": "es",
        "limit": 20,
    },
    {
        "name": "Marca",
        "url": "https://e00-marca.uecdn.es/rss/futbol/barcelona.xml",
        "category": "local",
        "lang": "es",
        "limit": 20,
    },
    {
        "name": "Football Espana",
        "url": "https://www.football-espana.net/category/barcelona/feed",
        "category": "local",
        "lang": "en",
        "limit": 20,
    },
    {
        "name": "Barca Blaugranes",
        "url": "https://www.barcablaugranes.com/rss/current.xml",
        "category": "local",
        "lang": "en",
        "limit": 20,
    },
]

CATEGORY_LABELS = {
    "official": "公式",
    "interview": "会見・発言",
    "jp": "日本語",
    "local": "現地報道",
    "video": "動画",
}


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
    if netloc.startswith("www.") and netloc != "www.youtube.com":
        pass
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


def item_quality_key(item: dict) -> tuple:
    title = item.get("title", "")
    ja_ok = 1 if has_japanese(title) and not is_untranslated_title(title) else 0
    official_ja = (
        1
        if (item.get("lang") == "ja" and item.get("category") == "official" and ja_ok)
        else 0
    )
    has_summary = 1 if (item.get("summary") or "").strip() else 0
    ai_tr = 1 if item.get("ai_translated") else 0
    return (ja_ok, official_ja, has_summary, ai_tr, item.get("published_at", ""))


def _published_delta_hours(a: dict, b: dict) -> float | None:
    dt_a = parse_datetime_jst(a.get("published_at", ""))
    dt_b = parse_datetime_jst(b.get("published_at", ""))
    if dt_a is None or dt_b is None:
        return None
    return abs((dt_a - dt_b).total_seconds()) / 3600.0


def is_duplicate_item(a: dict, b: dict) -> bool:
    url_a = canonical_url_key(a.get("url", ""))
    url_b = canonical_url_key(b.get("url", ""))
    if url_a and url_b and url_a == url_b:
        return True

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

    if a.get("category") == "video" and b.get("category") == "video":
        return False

    delta_h = _published_delta_hours(a, b)
    if delta_h is None or delta_h > 72.0:
        return False

    ta = normalize_title_for_similarity(a.get("title", ""))
    tb = normalize_title_for_similarity(b.get("title", ""))
    if len(ta) >= 6 and len(tb) >= 6:
        r_t, j_t = title_similarity(a.get("title", ""), b.get("title", ""))
        if r_t >= 0.72 or j_t >= 0.55:
            return True
        if (
            a.get("category") == "official"
            and b.get("category") == "official"
            and a.get("lang") != b.get("lang")
            and delta_h <= 48.0
            and (r_t >= 0.55 or j_t >= 0.45)
        ):
            return True

    oa = normalize_title_for_similarity(a.get("original_title", ""))
    ob = normalize_title_for_similarity(b.get("original_title", ""))
    if len(oa) >= 12 and len(ob) >= 12:
        r_orig = difflib.SequenceMatcher(None, oa, ob).ratio()
        if r_orig >= 0.75:
            return True

    return False


def deduplicate_month_items(items: list[dict]) -> tuple[list[dict], int]:
    ordered = sorted(
        items,
        key=lambda x: x.get("published_at", ""),
        reverse=True,
    )
    kept: list[dict] = []
    removed = 0
    for cand in ordered:
        dup_idx = None
        for idx, existing in enumerate(kept):
            if is_duplicate_item(cand, existing):
                dup_idx = idx
                break
        if dup_idx is None:
            kept.append(cand)
        else:
            removed += 1
            if item_quality_key(cand) > item_quality_key(kept[dup_idx]):
                kept[dup_idx] = cand
    kept.sort(key=lambda x: x.get("published_at", ""), reverse=True)
    if len(kept) > MAX_ITEMS_PER_MONTH:
        removed += len(kept) - MAX_ITEMS_PER_MONTH
        kept = kept[:MAX_ITEMS_PER_MONTH]
    return kept, removed


def deduplicate_months(months: dict[str, list[dict]]) -> tuple[dict[str, list[dict]], int]:
    deduped_months: dict[str, list[dict]] = {}
    total_removed = 0
    for month, items in months.items():
        deduped, removed = deduplicate_month_items(items)
        deduped_months[month] = deduped
        total_removed += removed
    return deduped_months, total_removed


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


def clean_google_news_title(title: str, source_name: str) -> str:
    t = (title or "").strip()
    for suffix in (
        f" - {source_name}",
        " - FCバルセロナ公式サイト",
        " - FC Barcelona",
    ):
        if suffix and t.endswith(suffix):
            t = t[: -len(suffix)].strip()
    # Also strip trailing " - <Source>" generically if present and reasonable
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
        # Google News RSS descriptions are usually just HTML repeats of title + source name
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

        category = feed["category"]
        if (
            feed["name"] == "Google News (JP)"
            and ("fcbarcelona.jp" in source_url.lower() or "fcバルセロナ公式" in source_name.lower())
        ):
            category = "official"

        lang = feed["lang"]
        if category != "video" and is_interview_entry(raw_title, raw_summary, lang):
            category = "interview"

        date_str = pub_dt.strftime("%Y-%m-%d")
        month_str = pub_dt.strftime("%Y-%m")
        time_str = pub_dt.strftime("%H:%M")

        summary_display = ""
        if lang == "ja" and raw_summary:
            summary_display = raw_summary if len(raw_summary) <= 130 else raw_summary[:127].rstrip() + "…"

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
            "translate_url": build_translate_url(link, lang),
            "ai_translated": False,
        }
        # Keep raw_summary only transiently for AI summarization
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
            for item in data.get("items", []):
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
    added_count = 0

    for item in fetched_items:
        month = item["month"]
        item_id = item["id"]
        month_map = merged.setdefault(month, {})
        existing = month_map.get(item_id)
        if existing is not None:
            # Keep already AI-translated or Japanese entries intact
            if existing.get("ai_translated") or existing.get("lang") == "ja":
                continue
            # Refresh transient _raw_summary on untranslated foreign items
            if item.get("_raw_summary") and not existing.get("_raw_summary"):
                existing["_raw_summary"] = item["_raw_summary"]
            continue
        month_map[item_id] = item
        added_count += 1

    # Deduplicate by canonical URL, exact title, and title similarity within each month
    final_months: dict[str, list[dict]] = {}
    for month, item_map in merged.items():
        deduped, _ = deduplicate_month_items(list(item_map.values()))
        final_months[month] = deduped

    return final_months, added_count


def apply_gemini_results(items_by_id: dict[str, dict], ai_results: list[dict]) -> int:
    applied = 0
    for rec in ai_results:
        if not isinstance(rec, dict):
            continue
        item_id = rec.get("id")
        if not item_id or item_id not in items_by_id:
            continue
        target = items_by_id[item_id]
        title_ja = strip_html(str(rec.get("title_ja") or "")).strip()
        summary_ja = strip_html(str(rec.get("summary_ja") or "")).strip()
        if not title_ja or not has_japanese(title_ja) or is_untranslated_title(title_ja):
            continue
        target["title"] = title_ja
        target["summary"] = summary_ja
        target["ai_translated"] = True
        if rec.get("is_interview") is True and target.get("category") != "video":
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
        "出力スキーマ: [{\"id\": \"...\", \"title_ja\": \"...\", \"summary_ja\": \"...\", \"is_interview\": true/false}]\n"
        "ルール:\n"
        "- title_ja: 必ず自然な日本語見出し（50文字以内目安）に翻訳・要約すること。英語・スペイン語の原文をそのまま残すことは絶対に禁止。「How to watch ...」「When and where to watch ...」等の視聴ガイド記事は「○○戦の放送予定・視聴方法」のような日本語にする。監督・選手・幹部の会見や発言記事は「フリック監督『〜』」のように発言者が分かる形にする。\n"
        "- summary_ja: 入力の original_title / raw_summary に書かれている事実のみに基づく1〜2文の日本語要約（100文字以内目安）。推測や事実の追加は絶対に禁止。材料が乏しい場合は空文字 \"\" にする。\n"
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
            if (it.get("lang") != "ja" and not it.get("ai_translated")) or is_untranslated_title(
                it.get("title", "")
            ):
                candidates.append(it)

    if not candidates:
        print("[INFO] No new foreign-language items to translate.")
        return 0

    # Prioritize newest items first so the top of the timeline is always translated
    candidates.sort(
        key=lambda it: it.get("published_at", ""),
        reverse=True,
    )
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
        payload = {
            "month": month,
            "label": format_month_label(month),
            "count": len(items),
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
                "count": len(items),
            }
        )

    index_path = news_dir / "index.json"
    old_index = {}
    if index_path.exists():
        try:
            old_index = json.loads(index_path.read_text(encoding="utf-8"))
        except Exception:
            old_index = {}

    # Preserve updated_at if no article content changed
    if not changed and old_index.get("months") == index_months and old_index.get("latest_month") == latest_month:
        return False

    index_payload = {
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


def main() -> int:
    now_jst = datetime.now(JST)
    existing_months = load_existing_months(NEWS_DIR)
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
    merged_months, dedup_removed = deduplicate_months(merged_months)
    changed = save_archives(NEWS_DIR, merged_months, now_jst)

    total_items = sum(len(v) for v in merged_months.values())
    cat_counts: dict[str, int] = {}
    for items in merged_months.values():
        for it in items:
            cat = it.get("category", "local")
            cat_counts[cat] = cat_counts.get(cat, 0) + 1

    print(
        f"[DONE] feeds={ok_feeds}/{len(FEEDS)}, added={added_count}, "
        f"ai_translated={translated_count}, dedup_removed={dedup_removed}, "
        f"total={total_items}, changed={changed}, categories={cat_counts}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
