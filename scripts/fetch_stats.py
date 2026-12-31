#!/usr/bin/env python3
"""Fetch FC Barcelona season statistics, standings, and match-level player stats
from ESPN's public soccer API and write content/data/stats.json.

Uses only Python 3.12 standard library modules.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import date, datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

JST = ZoneInfo("Asia/Tokyo")
REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "content" / "data"
SQUAD_PROFILE_PATH = DATA_DIR / "squad_profile.json"
MATCH_CACHE_PATH = DATA_DIR / "stats_matches_cache.json"
OUTPUT_PATH = DATA_DIR / "stats.json"
STATS_ARCHIVE_DIR = DATA_DIR / "stats"
STATS_INDEX_PATH = STATS_ARCHIVE_DIR / "index.json"

BARCA_TEAM_ID = "83"
ESPN_BASE = "https://site.api.espn.com/apis"

ENDPOINTS = {
    "laliga_standings": f"{ESPN_BASE}/v2/sports/soccer/esp.1/standings",
    "ucl_standings": f"{ESPN_BASE}/v2/sports/soccer/uefa.champions/standings",
    "schedule": f"{ESPN_BASE}/site/v2/sports/soccer/all/teams/{BARCA_TEAM_ID}/schedule",
    "roster": f"{ESPN_BASE}/site/v2/sports/soccer/esp.1/teams/{BARCA_TEAM_ID}/roster",
}

OFFICIAL_COMPETITIONS: dict[str, tuple[str, str]] = {
    "esp.1": ("laliga", "ラ・リーガ"),
    "uefa.champions": ("ucl", "UEFA CL"),
    "esp.copa_del_rey": ("copa", "コパ・デル・レイ"),
    "esp.super_cup": ("supercopa", "スーペルコパ"),
}

COMP_ORDER = ["laliga", "ucl", "copa", "supercopa"]
COMP_LABELS = {
    "laliga": "ラ・リーガ",
    "ucl": "UEFA CL",
    "copa": "コパ・デル・レイ",
    "supercopa": "スーペルコパ",
}

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0 Safari/537.36"
)
REQUEST_TIMEOUT = 20
MAX_RETRIES = 3

RETRYABLE_HTTP_CODES = {429, 500, 502, 503, 504}

TIMING_BUCKETS = [
    ("1-15'", 1, 15),
    ("16-30'", 16, 30),
    ("31-45+'", 31, 45),
    ("46-60'", 46, 60),
    ("61-75'", 61, 75),
    ("76-90+'", 76, 999),
]

TEAM_NAME_JA: dict[str, str] = {
    # La Liga / Spain
    "Barcelona": "FCバルセロナ",
    "FC Barcelona": "FCバルセロナ",
    "Real Madrid": "レアル・マドリー",
    "Atlético Madrid": "アトレティコ・マドリー",
    "Atletico Madrid": "アトレティコ・マドリー",
    "Real Betis": "ベティス",
    "Sevilla": "セビージャ",
    "Villarreal": "ビジャレアル",
    "Real Sociedad": "レアル・ソシエダ",
    "Athletic Club": "アスレティック・ビルバオ",
    "Athletic Bilbao": "アスレティック・ビルバオ",
    "Celta Vigo": "セルタ",
    "Espanyol": "エスパニョール",
    "Osasuna": "オサスナ",
    "Valencia": "バレンシア",
    "Getafe": "ヘタフェ",
    "Rayo Vallecano": "ラージョ",
    "Alavés": "アラベス",
    "Deportivo Alavés": "アラベス",
    "Elche": "エルチェ",
    "Levante": "レバンテ",
    "Málaga": "マラガ",
    "Malaga": "マラガ",
    "Deportivo": "デポルティーボ",
    "Deportivo La Coruña": "デポルティーボ",
    "Racing Santander": "ラシン・サンタンデール",
    "Real Zaragoza": "レアル・サラゴサ",
    "Mallorca": "マジョルカ",
    "Girona": "ジローナ",
    "Las Palmas": "ラス・パルマス",
    "Leganés": "レガネス",
    "Real Valladolid": "バジャドリー",
    "Real Oviedo": "オビエド",
    "Sporting Gijón": "スポルティング・ヒホン",
    "Almería": "アルメリア",
    "Cádiz": "カディス",
    "Granada": "グラナダ",
    "Eibar": "エイバル",
    "Mirandés": "ミランデス",
    # UEFA Champions League / Europe
    "Paris Saint-Germain": "PSG",
    "Manchester City": "マンチェスター・シティ",
    "Liverpool": "リヴァプール",
    "Arsenal": "アーセナル",
    "Aston Villa": "アストン・ヴィラ",
    "Chelsea": "チェルシー",
    "Newcastle United": "ニューカッスル",
    "Tottenham Hotspur": "トッテナム",
    "Manchester United": "マンチェスター・ユナイテッド",
    "Borussia Dortmund": "ドルトムント",
    "Bayern Munich": "バイエルン",
    "Bayer Leverkusen": "レヴァークーゼン",
    "RB Leipzig": "ライプツィヒ",
    "Eintracht Frankfurt": "フランクフルト",
    "VfB Stuttgart": "シュトゥットガルト",
    "Como": "コモ",
    "Internazionale": "インテル",
    "Inter Milan": "インテル",
    "AC Milan": "ミラン",
    "Juventus": "ユヴェントス",
    "Napoli": "ナポリ",
    "Atalanta": "アタランタ",
    "AS Roma": "ローマ",
    "Lazio": "ラツィオ",
    "Bologna": "ボローニャ",
    "Fiorentina": "フィオレンティーナ",
    "Sporting CP": "スポルティングCP",
    "Benfica": "ベンフィカ",
    "FC Porto": "ポルト",
    "Feyenoord Rotterdam": "フェイエノールト",
    "Feyenoord": "フェイエノールト",
    "PSV Eindhoven": "PSV",
    "Ajax": "アヤックス",
    "Club Brugge": "クラブ・ブルッヘ",
    "Galatasaray": "ガラタサライ",
    "Fenerbahçe": "フェネルバフチェ",
    "Sabah FK": "サバフ",
    "AS Monaco": "モナコ",
    "Lille": "リール",
    "Marseille": "マルセイユ",
    "Lyon": "リヨン",
    "Celtic": "セルティック",
    "Rangers": "レンジャーズ",
    "RB Salzburg": "ザルツブルク",
    "Shakhtar Donetsk": "シャフタール",
    "Dinamo Zagreb": "ディナモ・ザグレブ",
    "Red Star Belgrade": "ツルヴェナ・ズヴェズダ",
    "Slavia Prague": "スラヴィア・プラハ",
    "Sparta Prague": "スパルタ・プラハ",
    "Young Boys": "ヤングボーイズ",
    "Bodo/Glimt": "ボデ/グリムト",
    "Bodø/Glimt": "ボデ/グリムト",
    "Viking FK": "ヴィキング",
    "Olympiacos": "オリンピアコス",
    "Panathinaikos": "パナシナイコス",
    "Qarabag": "カラバフ",
    "Qarabağ": "カラバフ",
    "Kairat Almaty": "カイラト",
    "Pafos": "パフォス",
    "Union Saint-Gilloise": "ユニオンSG",
    "FC Copenhagen": "コペンハーゲン",
    "Midtjylland": "ミッティラン",
    "Sturm Graz": "シュトゥルム・グラーツ",
    "Brest": "ブレスト",
    "Lens": "ランス",
    "Strasbourg": "ストラスブール",
    "Nottingham Forest": "ノッティンガム・フォレスト",
    "Sunderland": "サンダーランド",
    "Hoffenheim": "ホッフェンハイム",
    "LASK": "LASK",
    "AEK Athens": "AEKアテネ",
    "Barbastro": "バルバストロ",
    "UD Barbastro": "バルバストロ",
    "Guadalajara": "グアダラハラ",
    "CD Guadalajara": "グアダラハラ",
    "Albacete": "アルバセテ",
    "Burgos": "ブルゴス",
    "Celta Fortuna": "セルタ・フォルトゥナ",
    "Elche CF": "エルチェ",
    "RCD Espanyol": "エスパニョール",
    "FC Andorra": "アンドラ",
    "Córdoba": "コルドバ",
    "Tenerife": "テネリフェ",
    "Málaga CF": "マラガ",
    "Real Sporting": "スポルティング・ヒホン",
}

HISTORICAL_PLAYERS: dict[str, dict[str, Any]] = {
    "125824": {"name_ja": "ロベルト・レヴァンドフスキ", "la_masia": False, "la_masia_label": ""},
    "265869": {"name_ja": "フェラン・トーレス", "la_masia": False, "la_masia_label": ""},
    "165562": {"name_ja": "イニゴ・マルティネス", "la_masia": False, "la_masia_label": ""},
    "270821": {"name_ja": "ロナルド・アラウホ", "la_masia": False, "la_masia_label": ""},
    "140740": {"name_ja": "マルク＝アンドレ・テア・シュテーゲン", "la_masia": False, "la_masia_label": ""},
    "282680": {"name_ja": "イニャキ・ペーニャ", "la_masia": True, "la_masia_label": "ラ・マシア"},
    "345489": {"name_ja": "マルク・カサド", "la_masia": True, "la_masia_label": "ラ・マシア"},
    "230945": {"name_ja": "マーカス・ラッシュフォード", "la_masia": False, "la_masia_label": ""},
    "292957": {"name_ja": "アンス・ファティ", "la_masia": True, "la_masia_label": "ラ・マシア"},
    "363039": {"name_ja": "エクトル・フォルト", "la_masia": True, "la_masia_label": "ラ・マシア"},
    "206110": {"name_ja": "パブロ・トーレ", "la_masia": False, "la_masia_label": ""},
    "303808": {"name_ja": "パウ・ビクトル", "la_masia": False, "la_masia_label": ""},
    "388284": {"name_ja": "セルジ・ドミンゲス", "la_masia": True, "la_masia_label": "ラ・マシア"},
    "388285": {"name_ja": "トニ・フェルナンデス", "la_masia": True, "la_masia_label": "ラ・マシア"},
    "388286": {"name_ja": "ギジェ・フェルナンデス", "la_masia": True, "la_masia_label": "ラ・マシア"},
    "363041": {"name_ja": "ダニ・ロドリゲス", "la_masia": True, "la_masia_label": "ラ・マシア"},
    "376421": {"name_ja": "アンドレス・クエンカ", "la_masia": True, "la_masia_label": "ラ・マシア"},
    "403588": {"name_ja": "ホフレ・トレンツ", "la_masia": True, "la_masia_label": "ラ・マシア"},
    "403590": {"name_ja": "トミー・マルケス", "la_masia": True, "la_masia_label": "ラ・マシア"},
    "300377": {"name_ja": "アルバロ・コルテス", "la_masia": True, "la_masia_label": "ラ・マシア"},
    "388287": {"name_ja": "アレクシス・オルメド", "la_masia": True, "la_masia_label": "ラ・マシア"},
    "368359": {"name_ja": "ディエゴ・コチェン", "la_masia": True, "la_masia_label": "ラ・マシア"},
    "358303": {"name_ja": "アンデル・アストララガ", "la_masia": True, "la_masia_label": "ラ・マシア"},
    "377529": {"name_ja": "アロン・ヤアコビシュヴィリ", "la_masia": True, "la_masia_label": "ラ・マシア"},
    "372032": {"name_ja": "ノア・ダルビッシュ", "la_masia": False, "la_masia_label": ""},
    "371565": {"name_ja": "フアン・エルナンデス", "la_masia": True, "la_masia_label": "ラ・マシア"},
    "403309": {"name_ja": "ランドリー・ファレ", "la_masia": True, "la_masia_label": "ラ・マシア"},
    "403578": {"name_ja": "ドロ・フェルナンデス", "la_masia": True, "la_masia_label": "ラ・マシア"},
}


def season_label_from_year(year: int) -> str:
    return f"{year}-{str(year + 1)[-2:]}"


CLOCK_RE = re.compile(r"(\d+)(?:\s*\+\s*(\d+))?'?")


def fetch_json(url: str) -> dict[str, Any]:
    """Fetch JSON from URL with retry and exponential backoff."""
    last_error: Exception | None = None
    for attempt in range(1, MAX_RETRIES + 1):
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": USER_AGENT,
                "Accept": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as err:
            last_error = err
            if err.code in RETRYABLE_HTTP_CODES and attempt < MAX_RETRIES:
                wait = 2 ** (attempt - 1)
                print(
                    f"[warn] HTTP {err.code} for {url}, retrying in {wait}s ({attempt}/{MAX_RETRIES})",
                    file=sys.stderr,
                )
                time.sleep(wait)
                continue
            raise
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as err:
            last_error = err
            if attempt < MAX_RETRIES:
                wait = 2 ** (attempt - 1)
                print(
                    f"[warn] {err} for {url}, retrying in {wait}s ({attempt}/{MAX_RETRIES})",
                    file=sys.stderr,
                )
                time.sleep(wait)
                continue
            raise
    if last_error:
        raise last_error
    raise RuntimeError(f"Failed to fetch {url}")


def to_team_ja(name: str) -> str:
    if not name:
        return ""
    if name in TEAM_NAME_JA:
        return TEAM_NAME_JA[name]
    for en, ja in TEAM_NAME_JA.items():
        if en.lower() == name.lower():
            return ja
    return name


def parse_clock_minute(display_value: str) -> int | None:
    """Return base regulation/extra-time minute from clock text like '45\'+2\''."""
    if not display_value:
        return None
    m = CLOCK_RE.search(display_value)
    if not m:
        return None
    return int(m.group(1))


def clamp_sub_minute(display_value: str, full_minutes: int) -> int:
    minute = parse_clock_minute(display_value)
    if minute is None:
        return full_minutes
    if minute < 0:
        return 0
    if minute > full_minutes:
        return full_minutes
    return minute


def stat_num(stats_map: dict[str, Any], key: str) -> float:
    raw = stats_map.get(key)
    if raw is None or raw == "":
        return 0.0
    try:
        return float(raw)
    except (TypeError, ValueError):
        return 0.0


def safe_int(value: Any) -> int:
    try:
        return int(round(float(value)))
    except (TypeError, ValueError):
        return 0


def parse_dob(dob_raw: str | None) -> str:
    if not dob_raw:
        return ""
    return str(dob_raw)[:10]


def calculate_age(dob_str: str, ref_date: date) -> int | None:
    if not dob_str or len(dob_str) < 10:
        return None
    try:
        born = date.fromisoformat(dob_str[:10])
    except ValueError:
        return None
    years = ref_date.year - born.year
    if (ref_date.month, ref_date.day) < (born.month, born.day):
        years -= 1
    return years


def extract_standings_zone(comp_key: str, rank: int, note_desc: str) -> str:
    desc = (note_desc or "").lower()
    if comp_key == "laliga":
        if "champions league" in desc:
            return "cl"
        if "europa league" in desc:
            return "el"
        if "conference" in desc:
            return "conf"
        if "relegat" in desc:
            return "rel"
        if rank <= 4:
            return "cl"
        if rank == 5:
            return "el"
        if rank == 6:
            return "conf"
        if rank >= 18:
            return "rel"
        return "none"
    # UEFA Champions League league phase
    if "round of 16" in desc:
        return "r16"
    if "playoff" in desc and "unseeded" in desc:
        return "po_unseeded"
    if "playoff" in desc:
        return "po_seeded"
    if "eliminat" in desc:
        return "elim"
    if rank <= 8:
        return "r16"
    if rank <= 16:
        return "po_seeded"
    if rank <= 24:
        return "po_unseeded"
    return "elim"


def parse_standings(raw: dict[str, Any], comp_key: str) -> dict[str, Any]:
    entries = []
    children = raw.get("children") or []
    if children:
        entries = (children[0].get("standings") or {}).get("entries") or []
    rows: list[dict[str, Any]] = []
    barca_rank: int | None = None
    barca_points: int | None = None

    for entry in entries:
        team = entry.get("team") or {}
        team_id = str(team.get("id", ""))
        team_en = str(team.get("displayName") or team.get("name") or "")
        stats_map = {s.get("name"): s.get("value") for s in (entry.get("stats") or [])}
        rank = safe_int(stats_map.get("rank") or (len(rows) + 1))
        played = safe_int(stats_map.get("gamesPlayed"))
        wins = safe_int(stats_map.get("wins"))
        draws = safe_int(stats_map.get("ties"))
        losses = safe_int(stats_map.get("losses"))
        gf = safe_int(stats_map.get("pointsFor"))
        ga = safe_int(stats_map.get("pointsAgainst"))
        gd = safe_int(stats_map.get("pointDifferential"))
        points = safe_int(stats_map.get("points"))
        note_desc = str((entry.get("note") or {}).get("description") or "")
        is_barca = team_id == BARCA_TEAM_ID
        if is_barca:
            barca_rank = rank
            barca_points = points

        rows.append(
            {
                "rank": rank,
                "team_id": team_id,
                "team_ja": to_team_ja(team_en),
                "team_en": team_en,
                "is_barca": is_barca,
                "played": played,
                "wins": wins,
                "draws": draws,
                "losses": losses,
                "gf": gf,
                "ga": ga,
                "gd": gd,
                "points": points,
                "zone": extract_standings_zone(comp_key, rank, note_desc),
            }
        )

    rows.sort(key=lambda r: r["rank"])

    result: dict[str, Any] = {
        "barca_rank": barca_rank,
        "barca_points": barca_points,
        "rows": rows,
    }

    if comp_key == "laliga" and barca_rank is not None and barca_points is not None:
        if barca_rank == 1 and len(rows) >= 2:
            diff = barca_points - rows[1]["points"]
            result["gap_label"] = f"2位と+{diff}pt差"
        elif barca_rank > 1 and rows:
            diff = rows[0]["points"] - barca_points
            result["gap_label"] = f"首位と-{diff}pt差"
        else:
            result["gap_label"] = ""
    elif comp_key == "ucl":
        top8 = next((r["points"] for r in rows if r["rank"] == 8), None)
        top24 = next((r["points"] for r in rows if r["rank"] == 24), None)
        result["top8_cutoff_points"] = top8
        result["top24_cutoff_points"] = top24
        if barca_rank is not None and barca_points is not None and top8 is not None:
            if barca_rank <= 8:
                diff = barca_points - top8
                result["gap_label"] = f"8位ラインと+{diff}pt"
            else:
                diff = top8 - barca_points
                result["gap_label"] = f"8位ラインまであと{diff}pt"
        else:
            result["gap_label"] = ""

    return result


def bucket_index_for_minute(minute: int) -> int:
    for idx, (_label, lo, hi) in enumerate(TIMING_BUCKETS):
        if lo <= minute <= hi:
            return idx
    return len(TIMING_BUCKETS) - 1


def parse_match_summary(event: dict[str, Any], summary: dict[str, Any]) -> dict[str, Any]:
    event_id = str(event.get("id", ""))
    league = event.get("league") or {}
    league_slug = str(league.get("slug", ""))
    comp_key, comp_ja = OFFICIAL_COMPETITIONS[league_slug]
    match_date = str(event.get("date", ""))[:10]

    comp = (event.get("competitions") or [{}])[0]
    competitors = comp.get("competitors") or []
    barca_comp = next(
        (c for c in competitors if str((c.get("team") or {}).get("id")) == BARCA_TEAM_ID),
        None,
    )
    opp_comp = next(
        (c for c in competitors if str((c.get("team") or {}).get("id")) != BARCA_TEAM_ID),
        None,
    )
    if not barca_comp or not opp_comp:
        raise ValueError(f"Could not locate Barcelona/opponent in event {event_id}")

    venue_raw = str(barca_comp.get("homeAway") or "home").lower()
    venue = "H" if venue_raw == "home" else "A"
    if comp.get("neutralSite"):
        venue = "N"

    opp_en = str(
        (opp_comp.get("team") or {}).get("displayName")
        or (opp_comp.get("team") or {}).get("name")
        or ""
    )
    gf = safe_int((barca_comp.get("score") or {}).get("value", (barca_comp.get("score") or {}).get("displayValue")))
    ga = safe_int((opp_comp.get("score") or {}).get("value", (opp_comp.get("score") or {}).get("displayValue")))
    if gf > ga:
        result = "W"
    elif gf < ga:
        result = "L"
    else:
        result = "D"

    key_events = summary.get("keyEvents") or []
    has_extra_time = False
    for ke in key_events:
        ke_type = str((ke.get("type") or {}).get("text") or "").lower()
        minute = parse_clock_minute(str((ke.get("clock") or {}).get("displayValue") or ""))
        if "extra time" in ke_type or (minute is not None and minute > 90 and "+" not in str((ke.get("clock") or {}).get("displayValue") or "")):
            has_extra_time = True
            break
    full_minutes = 120 if has_extra_time else 90

    # Parse player appearances & minutes
    rosters = summary.get("rosters") or []
    barca_roster_block = next(
        (r for r in rosters if str((r.get("team") or {}).get("id")) == BARCA_TEAM_ID),
        None,
    )
    roster_entries = (barca_roster_block or {}).get("roster") or []

    # Track [start_min, end_min] for players who actually played
    player_stints: dict[str, list[int]] = {}
    players_data: dict[str, dict[str, Any]] = {}

    for entry in roster_entries:
        athlete = entry.get("athlete") or {}
        pid = str(athlete.get("id") or "")
        if not pid:
            continue
        stats_map = {s.get("name"): s.get("value") for s in (entry.get("stats") or [])}
        starter = bool(entry.get("starter"))
        subbed_in = bool(entry.get("subbedIn"))
        subbed_out = bool(entry.get("subbedOut"))
        apps = safe_int(stat_num(stats_map, "appearances"))
        played = starter or subbed_in or apps > 0

        if starter:
            player_stints[pid] = [0, full_minutes]
        elif subbed_in:
            player_stints[pid] = [full_minutes, full_minutes]

        players_data[pid] = {
            "name_en": str(athlete.get("displayName") or athlete.get("shortName") or ""),
            "played": played,
            "starter": starter,
            "subbed_in": subbed_in,
            "subbed_out": subbed_out,
            "minutes": 0,
            "goals": safe_int(stat_num(stats_map, "totalGoals")),
            "assists": safe_int(stat_num(stats_map, "goalAssists")),
            "yellow_cards": safe_int(stat_num(stats_map, "yellowCards")),
            "red_cards": safe_int(stat_num(stats_map, "redCards")),
            "shots": safe_int(stat_num(stats_map, "totalShots")),
            "shots_on_target": safe_int(stat_num(stats_map, "shotsOnTarget")),
            "saves": safe_int(stat_num(stats_map, "saves")),
            "goals_conceded": safe_int(stat_num(stats_map, "goalsConceded")),
        }

    # Walk keyEvents for substitutions and red cards to refine exact minutes
    # Sort keyEvents chronologically by base minute
    def ke_sort_key(ke: dict[str, Any]) -> int:
        m = parse_clock_minute(str((ke.get("clock") or {}).get("displayValue") or ""))
        return m if m is not None else 0

    for ke in sorted(key_events, key=ke_sort_key):
        ke_type = str((ke.get("type") or {}).get("text") or "")
        ke_type_l = ke_type.lower()
        team_id = str((ke.get("team") or {}).get("id") or "")
        clock_str = str((ke.get("clock") or {}).get("displayValue") or "")
        if team_id != BARCA_TEAM_ID:
            continue

        if ke_type_l == "substitution":
            parts = ke.get("participants") or []
            if len(parts) >= 2:
                in_id = str((parts[0].get("athlete") or {}).get("id") or "")
                out_id = str((parts[1].get("athlete") or {}).get("id") or "")
                sub_min = clamp_sub_minute(clock_str, full_minutes)
                if out_id in player_stints:
                    player_stints[out_id][1] = max(player_stints[out_id][0], sub_min)
                if in_id in players_data:
                    player_stints[in_id] = [sub_min, full_minutes]
                    players_data[in_id]["played"] = True
                    players_data[in_id]["subbed_in"] = True
        elif "red card" in ke_type_l:
            parts = ke.get("participants") or []
            if parts:
                rc_id = str((parts[0].get("athlete") or {}).get("id") or "")
                rc_min = clamp_sub_minute(clock_str, full_minutes)
                if rc_id in player_stints:
                    player_stints[rc_id][1] = max(player_stints[rc_id][0], rc_min)

    for pid, pdata in players_data.items():
        if pid in player_stints:
            start_m, end_m = player_stints[pid]
            if pdata["played"]:
                pdata["minutes"] = max(1, min(full_minutes, end_m - start_m))
        elif pdata["played"]:
            # Fallback if appearance recorded without substitution event
            pdata["minutes"] = full_minutes if pdata["starter"] else 15

    # Keep only players who actually appeared to keep cache lean
    active_players = {pid: pdata for pid, pdata in players_data.items() if pdata["played"]}

    def is_scoring_event(event_type_lower: str) -> bool:
        if "shootout" in event_type_lower:
            return False
        if "disallowed" in event_type_lower or "saved" in event_type_lower or "missed" in event_type_lower:
            return False
        return "goal" in event_type_lower or event_type_lower == "penalty - scored"

    # Parse goal timing buckets (exclude penalty shootout)
    gf_buckets = [0] * len(TIMING_BUCKETS)
    ga_buckets = [0] * len(TIMING_BUCKETS)
    for ke in key_events:
        ke_type = str((ke.get("type") or {}).get("text") or "")
        ke_type_l = ke_type.lower()
        if not is_scoring_event(ke_type_l):
            continue
        clock_str = str((ke.get("clock") or {}).get("displayValue") or "")
        minute = parse_clock_minute(clock_str)
        if minute is None:
            continue
        b_idx = bucket_index_for_minute(minute)
        team_id = str((ke.get("team") or {}).get("id") or "")
        is_own_goal = "own goal" in ke_type_l
        # Check text for own goal team attribution safely:
        # In ESPN soccer commentary, "Own Goal by X, Opponent. Barcelona 3, Villarreal 2."
        # team_id usually indicates the scoring team; verify totals after loop.
        if team_id == BARCA_TEAM_ID:
            gf_buckets[b_idx] += 1
        elif team_id:
            ga_buckets[b_idx] += 1
        else:
            # Ignore unattributed event
            if is_own_goal:
                continue

    # Verify parsed goal bucket totals against final score; if mismatched (e.g. inverted OG attribution),
    # try flipping own goal attribution only if it makes totals match exactly.
    if sum(gf_buckets) != gf or sum(ga_buckets) != ga:
        alt_gf = [0] * len(TIMING_BUCKETS)
        alt_ga = [0] * len(TIMING_BUCKETS)
        for ke in key_events:
            ke_type_l = str((ke.get("type") or {}).get("text") or "").lower()
            if not is_scoring_event(ke_type_l):
                continue
            minute = parse_clock_minute(str((ke.get("clock") or {}).get("displayValue") or ""))
            if minute is None:
                continue
            b_idx = bucket_index_for_minute(minute)
            team_id = str((ke.get("team") or {}).get("id") or "")
            is_barca = team_id == BARCA_TEAM_ID
            if "own goal" in ke_type_l:
                is_barca = not is_barca
            if is_barca:
                alt_gf[b_idx] += 1
            elif team_id:
                alt_ga[b_idx] += 1
        if sum(alt_gf) == gf and sum(alt_ga) == ga:
            gf_buckets, ga_buckets = alt_gf, alt_ga

    return {
        "event_id": event_id,
        "date": match_date,
        "datetime": str(event.get("date", "")),
        "league_slug": league_slug,
        "competition_key": comp_key,
        "competition_ja": comp_ja,
        "opponent_en": opp_en,
        "opponent_ja": to_team_ja(opp_en),
        "venue": venue,
        "gf": gf,
        "ga": ga,
        "score": f"{gf}-{ga}",
        "result": result,
        "full_minutes": full_minutes,
        "timing_gf": gf_buckets,
        "timing_ga": ga_buckets,
        "players": active_players,
    }


def empty_stat_block() -> dict[str, Any]:
    return {
        "apps": 0,
        "starts": 0,
        "sub_ins": 0,
        "minutes": 0,
        "goals": 0,
        "assists": 0,
        "ga": 0,
        "goals_per_90": 0.0,
        "yellow_cards": 0,
        "red_cards": 0,
        "shots": 0,
        "shots_on_target": 0,
        "saves": 0,
        "goals_conceded": 0,
    }


def finalize_stat_block(block: dict[str, Any]) -> dict[str, Any]:
    block["ga"] = block["goals"] + block["assists"]
    if block["minutes"] >= 90:
        block["goals_per_90"] = round(block["goals"] * 90.0 / block["minutes"], 2)
    elif block["minutes"] > 0:
        block["goals_per_90"] = round(block["goals"] * 90.0 / block["minutes"], 2)
    else:
        block["goals_per_90"] = 0.0
    return block


def build_stats(
    squad_profile: dict[str, Any],
    laliga_standings: dict[str, Any],
    ucl_standings: dict[str, Any],
    roster_raw: dict[str, Any],
    matches: list[dict[str, Any]],
    season_year: int | None = None,
    is_completed: bool = False,
    frozen: bool = False,
    ref_date: date | None = None,
) -> dict[str, Any]:
    now_jst = datetime.now(JST)
    effective_year = season_year if season_year is not None else int(str(squad_profile.get("season", "2026-27"))[:4])
    season_str = season_label_from_year(effective_year)
    today_jst = ref_date if ref_date is not None else (date(effective_year + 1, 5, 31) if is_completed else now_jst.date())

    matches_sorted = sorted(matches, key=lambda m: (m["date"], m.get("datetime", ""), m["event_id"]))

    # Overview aggregation
    total_played = len(matches_sorted)
    wins = sum(1 for m in matches_sorted if m["result"] == "W")
    draws = sum(1 for m in matches_sorted if m["result"] == "D")
    losses = sum(1 for m in matches_sorted if m["result"] == "L")
    goals_for = sum(m["gf"] for m in matches_sorted)
    goals_against = sum(m["ga"] for m in matches_sorted)
    clean_sheets = sum(1 for m in matches_sorted if m["ga"] == 0)

    # Current streak
    streak_type = ""
    streak_count = 0
    for m in reversed(matches_sorted):
        if not streak_type:
            streak_type = m["result"]
            streak_count = 1
        elif m["result"] == streak_type:
            streak_count += 1
        else:
            break
    streak_labels = {"W": f"{streak_count}連勝中", "D": f"{streak_count}連続引分", "L": f"{streak_count}連敗"}
    current_streak = {
        "type": streak_type,
        "count": streak_count,
        "label": streak_labels.get(streak_type, "-"),
    }

    unbeaten_streak = 0
    for m in reversed(matches_sorted):
        if m["result"] in ("W", "D"):
            unbeaten_streak += 1
        else:
            break

    # Biggest win
    win_matches = [m for m in matches_sorted if m["result"] == "W"]
    biggest_win = None
    if win_matches:
        bw = max(win_matches, key=lambda m: (m["gf"] - m["ga"], m["gf"], m["date"]))
        biggest_win = {
            "score": bw["score"],
            "opponent": bw["opponent_ja"],
            "venue": bw["venue"],
            "date": bw["date"],
            "competition_ja": bw["competition_ja"],
        }

    # Home / Away split
    def venue_summary(predicate) -> dict[str, Any]:
        sub = [m for m in matches_sorted if predicate(m)]
        p = len(sub)
        w = sum(1 for m in sub if m["result"] == "W")
        d = sum(1 for m in sub if m["result"] == "D")
        lo = sum(1 for m in sub if m["result"] == "L")
        gf_v = sum(m["gf"] for m in sub)
        ga_v = sum(m["ga"] for m in sub)
        return {
            "played": p,
            "wins": w,
            "draws": d,
            "losses": lo,
            "goals_for": gf_v,
            "goals_against": ga_v,
            "win_rate": round(w * 100.0 / p, 1) if p else 0.0,
        }

    home_stats = venue_summary(lambda m: m["venue"] == "H")
    away_stats = venue_summary(lambda m: m["venue"] == "A")

    # By competition
    by_comp: dict[str, dict[str, Any]] = {}
    max_minutes_by_comp: dict[str, int] = {"all": sum(m["full_minutes"] for m in matches_sorted)}
    for ck in COMP_ORDER:
        sub = [m for m in matches_sorted if m["competition_key"] == ck]
        p = len(sub)
        w = sum(1 for m in sub if m["result"] == "W")
        d = sum(1 for m in sub if m["result"] == "D")
        lo = sum(1 for m in sub if m["result"] == "L")
        gf_c = sum(m["gf"] for m in sub)
        ga_c = sum(m["ga"] for m in sub)
        max_minutes_by_comp[ck] = sum(m["full_minutes"] for m in sub)
        entry: dict[str, Any] = {
            "key": ck,
            "label": COMP_LABELS[ck],
            "played": p,
            "wins": w,
            "draws": d,
            "losses": lo,
            "goals_for": gf_c,
            "goals_against": ga_c,
            "goal_diff": gf_c - ga_c,
        }
        if ck == "laliga" and laliga_standings.get("barca_rank") is not None:
            entry["points"] = laliga_standings.get("barca_points")
            entry["rank"] = laliga_standings.get("barca_rank")
        elif ck == "ucl" and ucl_standings.get("barca_rank") is not None:
            entry["points"] = ucl_standings.get("barca_points")
            entry["rank"] = ucl_standings.get("barca_rank")
        elif ck == "copa":
            if is_completed:
                entry["stage"] = ""
            else:
                entry["stage"] = "ベスト16進出" if p >= 1 else "開幕前"
        elif ck == "supercopa":
            if is_completed:
                entry["stage"] = ""
            else:
                entry["stage"] = "準決勝予定" if p == 0 else ""
        by_comp[ck] = entry

    # Recent 15 matches (chronological oldest -> newest so latest is on the right)
    recent_form = [
        {
            "date": m["date"],
            "competition_key": m["competition_key"],
            "competition_ja": m["competition_ja"],
            "opponent": m["opponent_ja"],
            "venue": m["venue"],
            "score": m["score"],
            "result": m["result"],
        }
        for m in matches_sorted[-15:]
    ]

    # Scoring timing buckets
    timing_gf_total = [0] * len(TIMING_BUCKETS)
    timing_ga_total = [0] * len(TIMING_BUCKETS)
    for m in matches_sorted:
        for i in range(len(TIMING_BUCKETS)):
            timing_gf_total[i] += m["timing_gf"][i]
            timing_ga_total[i] += m["timing_ga"][i]
    scoring_timing = [
        {
            "bucket": TIMING_BUCKETS[i][0],
            "goals_for": timing_gf_total[i],
            "goals_against": timing_ga_total[i],
        }
        for i in range(len(TIMING_BUCKETS))
    ]

    # Build ESPN roster lookup for DOB / fallback names
    espn_roster_map: dict[str, dict[str, Any]] = {}
    for athlete in roster_raw.get("athletes") or []:
        aid = str(athlete.get("id") or "")
        if aid:
            espn_roster_map[aid] = athlete

    # Index squad profile + reserve profiles
    first_team_profiles: dict[str, dict[str, Any]] = {
        str(p["espn_id"]): p for p in squad_profile.get("players") or []
    }
    reserve_profiles: dict[str, dict[str, Any]] = {
        str(p["espn_id"]): p for p in squad_profile.get("reserve_profiles") or []
    }

    # Aggregate player stats across matches
    agg_stats: dict[str, dict[str, dict[str, Any]]] = {}
    seen_match_names: dict[str, str] = {}
    for m in matches_sorted:
        ck = m["competition_key"]
        for pid, pdata in (m.get("players") or {}).items():
            if pid not in agg_stats:
                agg_stats[pid] = {k: empty_stat_block() for k in ["all"] + COMP_ORDER}
            if pdata.get("name_en"):
                seen_match_names[pid] = pdata["name_en"]
            for scope in ("all", ck):
                blk = agg_stats[pid][scope]
                blk["apps"] += 1
                if pdata.get("starter"):
                    blk["starts"] += 1
                else:
                    blk["sub_ins"] += 1
                blk["minutes"] += safe_int(pdata.get("minutes"))
                blk["goals"] += safe_int(pdata.get("goals"))
                blk["assists"] += safe_int(pdata.get("assists"))
                blk["yellow_cards"] += safe_int(pdata.get("yellow_cards"))
                blk["red_cards"] += safe_int(pdata.get("red_cards"))
                blk["shots"] += safe_int(pdata.get("shots"))
                blk["shots_on_target"] += safe_int(pdata.get("shots_on_target"))
                blk["saves"] += safe_int(pdata.get("saves"))
                blk["goals_conceded"] += safe_int(pdata.get("goals_conceded"))

    # Finalize stat blocks
    for pid, scopes in agg_stats.items():
        for scope in scopes:
            finalize_stat_block(scopes[scope])

    # Assemble players list: all 25 first-team players + reserves with official appearances
    pos_group_map = {"G": "GK", "D": "DF", "M": "MF", "F": "FW"}
    players_out: list[dict[str, Any]] = []
    included_ids: set[str] = set()

    def build_player_record(pid: str, profile: dict[str, Any] | None, is_reserve: bool) -> dict[str, Any]:
        espn_ath = espn_roster_map.get(pid) or {}
        dob = (profile or {}).get("dob") or parse_dob(espn_ath.get("dateOfBirth"))
        age = calculate_age(dob, today_jst)
        if age is None and espn_ath.get("age") is not None:
            age = safe_int(espn_ath.get("age"))
        number = (profile or {}).get("number")
        if number is None and espn_ath.get("jersey"):
            number = safe_int(espn_ath.get("jersey"))
        pos_group = (profile or {}).get("position_group")
        if not pos_group:
            abbr = str((espn_ath.get("position") or {}).get("abbreviation") or "")
            pos_group = pos_group_map.get(abbr, "MF")
        hist = HISTORICAL_PLAYERS.get(pid) or {}
        name_en = (
            (profile or {}).get("name_en")
            or espn_ath.get("displayName")
            or seen_match_names.get(pid)
            or pid
        )
        name_ja = (profile or {}).get("name_ja") or hist.get("name_ja") or name_en
        la_masia = bool((profile or {}).get("la_masia")) if profile else bool(hist.get("la_masia", False))
        la_masia_label = (profile or {}).get("la_masia_label") if profile else (hist.get("la_masia_label") or "")
        p_stats = agg_stats.get(pid) or {k: finalize_stat_block(empty_stat_block()) for k in ["all"] + COMP_ORDER}
        return {
            "espn_id": pid,
            "name_ja": name_ja,
            "name_en": name_en,
            "number": number,
            "position_group": pos_group,
            "role": (profile or {}).get("role") or pos_group,
            "age": age,
            "dob": dob,
            "nationality_ja": (profile or {}).get("nationality_ja") or str(espn_ath.get("citizenship") or ""),
            "la_masia": la_masia,
            "la_masia_label": la_masia_label,
            "contract_until": None if is_completed else (profile or {}).get("contract_until"),
            "captain_rank": None if is_completed else (profile or {}).get("captain_rank"),
            "is_reserve": is_reserve,
            "injury_match_key": (profile or {}).get("injury_match_key") or name_ja,
            "stats": p_stats,
        }

    is_current_profile_season = (not is_completed) and (season_str == squad_profile.get("season"))
    if is_current_profile_season:
        for p in squad_profile.get("players") or []:
            pid = str(p["espn_id"])
            players_out.append(build_player_record(pid, p, is_reserve=False))
            included_ids.add(pid)

        for pid in sorted(agg_stats.keys()):
            if pid in included_ids:
                continue
            if agg_stats[pid]["all"]["apps"] <= 0:
                continue
            prof = reserve_profiles.get(pid)
            players_out.append(build_player_record(pid, prof, is_reserve=True))
            included_ids.add(pid)
    else:
        for pid in sorted(agg_stats.keys()):
            if agg_stats[pid]["all"]["apps"] <= 0:
                continue
            prof = first_team_profiles.get(pid) or reserve_profiles.get(pid)
            # In historical seasons, treat players with >=5 apps or known first-team/historical profiles as non-reserve
            is_res = (prof is None and pid not in HISTORICAL_PLAYERS and agg_stats[pid]["all"]["apps"] < 5)
            players_out.append(build_player_record(pid, prof, is_reserve=is_res))
            included_ids.add(pid)

    # Discipline watch (yellow card suspension risk; empty for completed seasons)
    laliga_risk = []
    ucl_risk = []
    if not is_completed:
        for p in players_out:
            ll_yc = p["stats"]["laliga"]["yellow_cards"]
            if ll_yc > 0:
                mod = ll_yc % 5
                if mod in (3, 4):
                    laliga_risk.append(
                        {
                            "espn_id": p["espn_id"],
                            "name_ja": p["name_ja"],
                            "number": p["number"],
                            "position_group": p["position_group"],
                            "yellow_cards": ll_yc,
                            "cycle_count": mod,
                            "level": "danger" if mod == 4 else "watch",
                            "label": "あと1枚で出場停止" if mod == 4 else "あと2枚で出場停止",
                        }
                    )
            ucl_yc = p["stats"]["ucl"]["yellow_cards"]
            if ucl_yc == 2:
                ucl_risk.append(
                    {
                        "espn_id": p["espn_id"],
                        "name_ja": p["name_ja"],
                        "number": p["number"],
                        "position_group": p["position_group"],
                        "yellow_cards": ucl_yc,
                        "cycle_count": ucl_yc,
                        "level": "danger",
                        "label": "あと1枚で出場停止",
                    }
                )

        laliga_risk.sort(key=lambda r: (-r["cycle_count"], -r["yellow_cards"], r["number"] or 99))
        ucl_risk.sort(key=lambda r: (-r["yellow_cards"], r["number"] or 99))

    # Squad analytics (first team for squad count/age/contracts; all official apps for shares)
    first_team_out = [p for p in players_out if not p["is_reserve"]]
    ages = [p["age"] for p in first_team_out if p["age"] is not None]
    avg_age = round(sum(ages) / len(ages), 1) if ages else 0.0

    total_min_weighted = 0
    weighted_age_sum = 0.0
    for p in players_out:
        mins = p["stats"]["all"]["minutes"]
        if mins > 0 and p["age"] is not None:
            total_min_weighted += mins
            weighted_age_sum += mins * p["age"]
    weighted_avg_age = round(weighted_age_sum / total_min_weighted, 1) if total_min_weighted else 0.0

    bucket_defs = [
        ("〜21歳", lambda a: a <= 21),
        ("22〜25歳", lambda a: 22 <= a <= 25),
        ("26〜29歳", lambda a: 26 <= a <= 29),
        ("30歳〜", lambda a: a >= 30),
    ]
    age_buckets = []
    for label, pred in bucket_defs:
        members = [p["name_ja"] for p in first_team_out if p["age"] is not None and pred(p["age"])]
        age_buckets.append(
            {
                "label": label,
                "count": len(members),
                "players": members,
            }
        )

    lm_squad_count = sum(1 for p in first_team_out if p["la_masia"])
    lm_squad_total = len(first_team_out)
    total_player_minutes = sum(p["stats"]["all"]["minutes"] for p in players_out)
    lm_minutes = sum(p["stats"]["all"]["minutes"] for p in players_out if p["la_masia"])
    total_player_goals = sum(p["stats"]["all"]["goals"] for p in players_out)
    lm_goals = sum(p["stats"]["all"]["goals"] for p in players_out if p["la_masia"])

    la_masia_analytics = {
        "squad_count": lm_squad_count,
        "squad_total": lm_squad_total,
        "squad_pct": round(lm_squad_count * 100.0 / lm_squad_total, 1) if lm_squad_total else 0.0,
        "minutes": lm_minutes,
        "total_minutes": total_player_minutes,
        "minutes_share_pct": round(lm_minutes * 100.0 / total_player_minutes, 1) if total_player_minutes else 0.0,
        "goals": lm_goals,
        "total_goals": total_player_goals,
        "goals_share_pct": round(lm_goals * 100.0 / total_player_goals, 1) if total_player_goals else 0.0,
    }

    # Contract expiry timeline (current season only)
    contracts_out = []
    if is_current_profile_season:
        contracts_map: dict[int, list[dict[str, Any]]] = {}
        for p in first_team_out:
            yr = p.get("contract_until")
            if not yr:
                continue
            contracts_map.setdefault(int(yr), []).append(
                {
                    "espn_id": p["espn_id"],
                    "name_ja": p["name_ja"],
                    "number": p["number"],
                    "position_group": p["position_group"],
                    "age": p["age"],
                    "la_masia": p["la_masia"],
                }
            )
        for yr in sorted(contracts_map.keys()):
            members = sorted(contracts_map[yr], key=lambda x: x["number"] or 99)
            if yr <= effective_year + 1:
                urgency = "critical"
            elif yr == effective_year + 2:
                urgency = "warning"
            else:
                urgency = "normal"
            contracts_out.append(
                {
                    "year": yr,
                    "urgency": urgency,
                    "count": len(members),
                    "players": members,
                }
            )

    return {
        "updated_at": now_jst.isoformat(timespec="seconds"),
        "updated_at_label": now_jst.strftime("%Y-%m-%d %H:%M JST"),
        "season": season_str,
        "season_year": effective_year,
        "status": "completed" if is_completed else "in_progress",
        "frozen": bool(frozen),
        "manager": squad_profile.get("manager", "ハンジ・フリック"),
        "source": "ESPN Public Soccer API",
        "max_minutes_by_comp": max_minutes_by_comp,
        "overview": {
            "all": {
                "played": total_played,
                "wins": wins,
                "draws": draws,
                "losses": losses,
                "win_rate": round(wins * 100.0 / total_played, 1) if total_played else 0.0,
                "goals_for": goals_for,
                "goals_against": goals_against,
                "goal_diff": goals_for - goals_against,
                "goals_per_game": round(goals_for / total_played, 2) if total_played else 0.0,
                "conceded_per_game": round(goals_against / total_played, 2) if total_played else 0.0,
                "clean_sheets": clean_sheets,
                "clean_sheet_rate": round(clean_sheets * 100.0 / total_played, 1) if total_played else 0.0,
                "current_streak": current_streak,
                "unbeaten_streak": unbeaten_streak,
                "biggest_win": biggest_win,
            },
            "home": home_stats,
            "away": away_stats,
            "by_competition": by_comp,
            "recent_form": recent_form,
        },
        "scoring_timing": scoring_timing,
        "standings": {
            "laliga": laliga_standings,
            "ucl": ucl_standings,
        },
        "players": players_out,
        "discipline_watch": {
            "laliga_risk": laliga_risk,
            "ucl_risk": ucl_risk,
        },
        "squad_analytics": {
            "first_team_count": lm_squad_total,
            "avg_age": avg_age,
            "weighted_avg_age": weighted_avg_age,
            "age_buckets": age_buckets,
            "la_masia": la_masia_analytics,
            "contracts": contracts_out,
        },
    }


def load_json_file(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def save_json_file(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    with tmp_path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    tmp_path.replace(path)


def payload_without_timestamps(data: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in data.items() if k not in ("updated_at", "updated_at_label")}


def summarize_season_for_index(data: dict[str, Any]) -> dict[str, Any]:
    ov = (data.get("overview") or {}).get("all") or {}
    ll = (data.get("standings") or {}).get("laliga") or {}
    ucl = (data.get("standings") or {}).get("ucl") or {}
    sq = data.get("squad_analytics") or {}
    lm = sq.get("la_masia") or {}
    players = data.get("players") or []

    top_scorer = None
    if players:
        ts = max(players, key=lambda p: (((p.get("stats") or {}).get("all") or {}).get("goals", 0), ((p.get("stats") or {}).get("all") or {}).get("assists", 0)))
        ts_all = (ts.get("stats") or {}).get("all") or {}
        if ts_all.get("goals", 0) > 0:
            top_scorer = {"name_ja": ts.get("name_ja", ""), "goals": ts_all.get("goals", 0), "assists": ts_all.get("assists", 0)}

    top_assister = None
    if players:
        ta = max(players, key=lambda p: (((p.get("stats") or {}).get("all") or {}).get("assists", 0), ((p.get("stats") or {}).get("all") or {}).get("goals", 0)))
        ta_all = (ta.get("stats") or {}).get("all") or {}
        if ta_all.get("assists", 0) > 0:
            top_assister = {"name_ja": ta.get("name_ja", ""), "assists": ta_all.get("assists", 0)}

    return {
        "season": data.get("season", ""),
        "season_year": data.get("season_year"),
        "status": data.get("status", "in_progress"),
        "frozen": bool(data.get("frozen", False)),
        "manager": data.get("manager", "ハンジ・フリック"),
        "played": ov.get("played", 0),
        "wins": ov.get("wins", 0),
        "draws": ov.get("draws", 0),
        "losses": ov.get("losses", 0),
        "win_rate": ov.get("win_rate", 0.0),
        "goals_for": ov.get("goals_for", 0),
        "goals_against": ov.get("goals_against", 0),
        "goal_diff": ov.get("goal_diff", 0),
        "goals_per_game": ov.get("goals_per_game", 0.0),
        "conceded_per_game": ov.get("conceded_per_game", 0.0),
        "clean_sheets": ov.get("clean_sheets", 0),
        "clean_sheet_rate": ov.get("clean_sheet_rate", 0.0),
        "laliga_rank": ll.get("barca_rank"),
        "laliga_points": ll.get("barca_points"),
        "laliga_played": next((r.get("played") for r in (ll.get("rows") or []) if r.get("is_barca")), None),
        "ucl_rank": ucl.get("barca_rank"),
        "ucl_points": ucl.get("barca_points"),
        "top_scorer": top_scorer,
        "top_assister": top_assister,
        "la_masia_minutes_pct": lm.get("minutes_share_pct", 0.0),
        "la_masia_goals_pct": lm.get("goals_share_pct", 0.0),
        "avg_age": sq.get("avg_age", 0.0),
        "weighted_avg_age": sq.get("weighted_avg_age", 0.0),
    }


def build_and_save_index(current_season: str) -> None:
    STATS_ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
    seasons_list: list[dict[str, Any]] = []
    for p in sorted(STATS_ARCHIVE_DIR.glob("*.json")):
        if p.name == "index.json":
            continue
        if not re.match(r"^\d{4}-\d{2}\.json$", p.name):
            continue
        sdata = load_json_file(p)
        if not sdata or not sdata.get("season"):
            continue
        seasons_list.append(summarize_season_for_index(sdata))

    seasons_list.sort(key=lambda s: int(s.get("season_year") or 0), reverse=True)
    now_jst = datetime.now(JST)
    index_payload = {
        "updated_at": now_jst.isoformat(timespec="seconds"),
        "updated_at_label": now_jst.strftime("%Y-%m-%d %H:%M JST"),
        "current_season": current_season,
        "seasons": seasons_list,
    }
    existing = load_json_file(STATS_INDEX_PATH)
    if existing and payload_without_timestamps(existing) == payload_without_timestamps(index_payload):
        print("No stats index changes detected; keeping index.json untouched.")
        return
    save_json_file(STATS_INDEX_PATH, index_payload)
    print(f"Wrote {STATS_INDEX_PATH} ({len(seasons_list)} seasons: {[s['season'] for s in seasons_list]})")


def fetch_season_data(
    squad_profile: dict[str, Any],
    season_year: int | None,
    is_completed: bool,
    frozen: bool,
    use_cache: bool,
    refresh_cache: bool,
) -> tuple[dict[str, Any], dict[str, Any], int]:
    """Fetch standings, schedule, roster, and match summaries for one season."""
    qs = f"?season={season_year}" if season_year is not None else ""
    print(f"Fetching La Liga standings{qs}...")
    laliga_raw = fetch_json(ENDPOINTS["laliga_standings"] + qs)
    laliga_standings = parse_standings(laliga_raw, "laliga")

    detected_year = season_year if season_year is not None else int((laliga_raw.get("season") or {}).get("year") or 2026)

    print(f"Fetching UEFA Champions League standings{qs}...")
    ucl_raw = fetch_json(ENDPOINTS["ucl_standings"] + qs)
    ucl_standings = parse_standings(ucl_raw, "ucl")

    print(f"Fetching FC Barcelona schedule{qs}...")
    schedule_raw = fetch_json(ENDPOINTS["schedule"] + qs)

    print(f"Fetching FC Barcelona roster{qs}...")
    roster_raw = fetch_json(ENDPOINTS["roster"] + qs)

    events = schedule_raw.get("events") or []
    official_completed: list[dict[str, Any]] = []
    for ev in events:
        league_slug = str((ev.get("league") or {}).get("slug") or "")
        if league_slug not in OFFICIAL_COMPETITIONS:
            continue
        comp = (ev.get("competitions") or [{}])[0]
        completed = bool(((comp.get("status") or {}).get("type") or {}).get("completed"))
        if completed:
            official_completed.append(ev)

    print(f"Season {season_label_from_year(detected_year)}: found {len(official_completed)} completed official matches.")

    match_cache: dict[str, Any] = {}
    if use_cache and not refresh_cache:
        match_cache = load_json_file(MATCH_CACHE_PATH)

    parsed_matches: list[dict[str, Any]] = []
    new_cached = 0
    for ev in official_completed:
        eid = str(ev.get("id") or "")
        if not eid:
            continue
        if eid in match_cache and not refresh_cache:
            parsed_matches.append(match_cache[eid])
            continue
        league_slug = str((ev.get("league") or {}).get("slug") or "")
        summ_url = f"{ESPN_BASE}/site/v2/sports/soccer/{league_slug}/summary?event={eid}"
        try:
            print(f"  Fetching match summary {eid} ({league_slug} {str(ev.get('date',''))[:10]})...")
            summary_raw = fetch_json(summ_url)
            parsed = parse_match_summary(ev, summary_raw)
            match_cache[eid] = parsed
            parsed_matches.append(parsed)
            new_cached += 1
            time.sleep(0.10)
        except Exception as err:
            if eid in match_cache:
                print(f"[warn] Using cached match {eid} after error: {err}", file=sys.stderr)
                parsed_matches.append(match_cache[eid])
            else:
                raise RuntimeError(f"Failed to fetch new match {eid}: {err}") from err

    if not parsed_matches:
        raise RuntimeError(f"No completed official matches parsed for {season_label_from_year(detected_year)}")

    stats_output = build_stats(
        squad_profile=squad_profile,
        laliga_standings=laliga_standings,
        ucl_standings=ucl_standings,
        roster_raw=roster_raw,
        matches=parsed_matches,
        season_year=detected_year,
        is_completed=is_completed,
        frozen=frozen,
    )
    return stats_output, match_cache, new_cached


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch FC Barcelona stats from ESPN API.")
    parser.add_argument(
        "--refresh-cache",
        action="store_true",
        help="Re-fetch summaries for all completed official matches.",
    )
    parser.add_argument(
        "--backfill",
        type=int,
        nargs="+",
        metavar="YEAR",
        help="Backfill historical season start years (e.g. --backfill 2024 2025) as frozen archive files.",
    )
    parser.add_argument(
        "--season",
        type=int,
        metavar="YEAR",
        help="Fetch a single specific season start year (e.g. --season 2024).",
    )
    parser.add_argument(
        "--force-frozen",
        action="store_true",
        help="Allow overwriting a season archive file already marked frozen=true.",
    )
    args = parser.parse_args()

    if not SQUAD_PROFILE_PATH.exists():
        print(f"[error] Missing {SQUAD_PROFILE_PATH}", file=sys.stderr)
        return 1

    squad_profile = load_json_file(SQUAD_PROFILE_PATH)
    STATS_ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)

    # Determine explicit backfill/single-season mode
    target_years: list[int] = []
    if args.backfill:
        target_years.extend(args.backfill)
    if args.season is not None:
        if args.season not in target_years:
            target_years.append(args.season)

    if target_years:
        # Detect real current season year first so we know which are historical/completed
        try:
            ll_cur = fetch_json(ENDPOINTS["laliga_standings"])
            live_year = int((ll_cur.get("season") or {}).get("year") or 2026)
        except Exception:
            live_year = int(str(squad_profile.get("season", "2026-27"))[:4])

        for yr in sorted(set(target_years)):
            s_label = season_label_from_year(yr)
            archive_path = STATS_ARCHIVE_DIR / f"{s_label}.json"
            if archive_path.exists() and not args.force_frozen:
                ex = load_json_file(archive_path)
                if ex.get("frozen"):
                    print(f"[skip] {archive_path} is already frozen (use --force-frozen to rebuild).")
                    continue
            is_hist = yr < live_year
            try:
                sdata, _cache, _new = fetch_season_data(
                    squad_profile=squad_profile,
                    season_year=yr,
                    is_completed=is_hist,
                    frozen=is_hist,
                    use_cache=(not is_hist),
                    refresh_cache=args.refresh_cache,
                )
            except Exception as err:
                print(f"[error] Failed season {s_label}: {err}", file=sys.stderr)
                return 1
            save_json_file(archive_path, sdata)
            ov = sdata["overview"]["all"]
            print(
                f"Wrote archive {archive_path}: {ov['played']} matches ({ov['wins']}W-{ov['draws']}D-{ov['losses']}L, "
                f"{ov['goals_for']}-{ov['goals_against']}, frozen={is_hist})"
            )

        existing_index = load_json_file(STATS_INDEX_PATH)
        cur_label = existing_index.get("current_season") or season_label_from_year(live_year)
        build_and_save_index(cur_label)
        return 0

    # Normal daily update run for live/current season
    try:
        ll_cur = fetch_json(ENDPOINTS["laliga_standings"])
        live_year = int((ll_cur.get("season") or {}).get("year") or 2026)
    except Exception as err:
        print(f"[error] Failed to detect current ESPN season: {err}", file=sys.stderr)
        return 1

    current_season_label = season_label_from_year(live_year)
    current_archive_path = STATS_ARCHIVE_DIR / f"{current_season_label}.json"

    # Rollover: if index.json points to an older season, freeze the previous season file and clear match cache
    existing_index = load_json_file(STATS_INDEX_PATH)
    prev_season_label = existing_index.get("current_season") if existing_index else None
    rolled_over = False
    if prev_season_label and prev_season_label != current_season_label:
        prev_year = int(prev_season_label[:4])
        if live_year > prev_year:
            prev_path = STATS_ARCHIVE_DIR / f"{prev_season_label}.json"
            if prev_path.exists():
                prev_data = load_json_file(prev_path)
                if prev_data and not prev_data.get("frozen"):
                    prev_data["status"] = "completed"
                    prev_data["frozen"] = True
                    prev_data["discipline_watch"] = {"laliga_risk": [], "ucl_risk": []}
                    save_json_file(prev_path, prev_data)
                    print(f"[rollover] Froze completed season archive: {prev_path}")
            rolled_over = True

    if current_archive_path.exists() and not args.force_frozen:
        existing_cur = load_json_file(current_archive_path)
        if existing_cur.get("frozen"):
            print(f"[skip] Current archive {current_archive_path} is frozen.")
            build_and_save_index(current_season_label)
            return 0

    try:
        stats_output, match_cache, new_cached = fetch_season_data(
            squad_profile=squad_profile,
            season_year=None,
            is_completed=False,
            frozen=False,
            use_cache=(not rolled_over),
            refresh_cache=(args.refresh_cache or rolled_over),
        )
    except Exception as err:
        print(f"[error] Failed to fetch current season stats: {err}", file=sys.stderr)
        return 1

    # Filter cache to only include matches belonging to the current season year window (>= July 1)
    if new_cached > 0 or args.refresh_cache or rolled_over or not MATCH_CACHE_PATH.exists():
        cutoff = f"{live_year}-07-01"
        filtered_cache = {k: v for k, v in match_cache.items() if v.get("date", "") >= cutoff}
        sorted_cache = dict(
            sorted(
                filtered_cache.items(),
                key=lambda kv: (kv[1].get("date", ""), kv[0]),
            )
        )
        save_json_file(MATCH_CACHE_PATH, sorted_cache)
        print(f"Saved match cache ({len(sorted_cache)} matches, {new_cached} newly fetched).")

    # Preserve existing updated_at if content payload (excluding timestamps) is unchanged
    existing = load_json_file(OUTPUT_PATH)
    changed = True
    if existing and payload_without_timestamps(existing) == payload_without_timestamps(stats_output):
        print("No stats changes detected; keeping existing stats.json untouched.")
        changed = False
    else:
        save_json_file(OUTPUT_PATH, stats_output)
        ov = stats_output["overview"]["all"]
        print(
            f"Wrote {OUTPUT_PATH}: {ov['played']} matches ({ov['wins']}W-{ov['draws']}D-{ov['losses']}L, "
            f"{ov['goals_for']}-{ov['goals_against']}, {ov['current_streak']['label']})"
        )

    existing_arch = load_json_file(current_archive_path)
    if changed or not existing_arch or payload_without_timestamps(existing_arch) != payload_without_timestamps(stats_output):
        save_json_file(current_archive_path, stats_output)
        print(f"Wrote archive {current_archive_path}")

    build_and_save_index(current_season_label)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
