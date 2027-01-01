#!/usr/bin/env python
# -*- coding: utf-8 -*- #
from __future__ import unicode_literals
import hashlib
import html
import json
import os
import re

AUTHOR = 'barca.fm'
SITENAME = 'barca.fm'
SITEURL = ''

PATH = 'content'
STATIC_PATHS = ['images', 'extra/CNAME', 'extra/manifest.webmanifest', 'data']
EXTRA_PATH_METADATA = {
    'extra/CNAME': {'path': 'CNAME'},
    'extra/manifest.webmanifest': {'path': 'manifest.webmanifest'},
    }

TIMEZONE = 'Asia/Tokyo'
DEFAULT_LANG = 'ja_JP'
CANONICAL_SITEURL = 'https://barca.fm'
SITE_DESCRIPTION = 'バルサ好きの二人によるFCバルセロナについてのポッドキャスト「barca.fm」。最新ニュース・会見まとめ、試合日程・結果（日本時間）、順位表・選手スタッツ・スカッド分析、負傷者・出場停止情報、移籍噂、エピソードのShow Notesを発信しています。'

# Feed generation is usually not desired when developing
FEED_ALL_ATOM = None
CATEGORY_FEED_ATOM = None
TRANSLATION_FEED_ATOM = None
AUTHOR_FEED_ATOM = None
AUTHOR_FEED_RSS = None

# Podcast subscription links
LINKS = (
    ('Spotify', 'https://open.spotify.com/show/1mQFwZhuNUK5cawwgc8opB'),
    ('Apple Podcasts', 'https://podcasts.apple.com/us/podcast/barca-fm/id1456396781'),  # noqa: E501
    ('Overcast', 'https://overcast.fm/itunes1456396781/barca-fm'),
    ('Pocket Casts', 'https://pca.st/mk89'),
)

# Social widget
# SOCIAL = (('You can add links in your config file', '#'),
#           ('Another social link', '#'),)
SOCIAL = (('twitter', 'https://twitter.com/barca_fm_14'),)

DEFAULT_PAGINATION = 10

# Uncomment following line if you want document-relative URLs when developing
# RELATIVE_URLS = True

THEME = './pelican-clean-blog'
CSS_OVERRIDE = 'theme/css/custom.css'
SITESUBTITLE = 'バルサ好きの二人によるFCバルセロナについてのゆるトーク'
SHOW_FULL_ARTICLE = False
HEADER_COVER = 'images/camp_nou_main.jpg'
OGP_IMAGE = 'images/ogp.jpg'
FAVICON = 'images/favicon.ico'

# set slug source filename
SLUGIFY_SOURCE = 'basename'
# set article's url only slug
ARTICLE_URL = '{slug}'

# Pages and navigation menu
PAGE_URL = '{slug}/'
PAGE_SAVE_AS = '{slug}/index.html'
DISPLAY_PAGES_ON_MENU = False
DISPLAY_CATEGORIES_ON_MENU = False
MENUITEMS = (
    ('Podcast', '/'),
    ('ニュース', '/news/'),
    ('日程・結果', '/schedule/'),
    ('データ', '/stats/'),
    ('負傷者', '/injuries/'),
    ('移籍噂', '/transfers/'),
)
ARTICLE_EXCLUDES = ['data']
PAGE_EXCLUDES = ['data']

# Generated SEO / AI-friendly files
DIRECT_TEMPLATES = ['index', 'tags', 'categories', 'authors', 'archives', 'sitemap', 'robots', 'llms']
SITEMAP_SAVE_AS = 'sitemap.xml'
ROBOTS_SAVE_AS = 'robots.txt'
LLMS_SAVE_AS = 'llms.txt'

# Load centralized team status data
_BASE_DIR = os.path.dirname(os.path.abspath(__file__))
_TEAM_STATUS_PATH = os.path.join(_BASE_DIR, 'content', 'data', 'team_status.json')
if os.path.exists(_TEAM_STATUS_PATH):
    with open(_TEAM_STATUS_PATH, encoding='utf-8') as _f:
        TEAM_STATUS = json.load(_f)
else:
    TEAM_STATUS = {}

# Load monthly news archive index & latest month data
_NEWS_DIR = os.path.join(_BASE_DIR, 'content', 'data', 'news')
_NEWS_INDEX_PATH = os.path.join(_NEWS_DIR, 'index.json')
if os.path.exists(_NEWS_INDEX_PATH):
    with open(_NEWS_INDEX_PATH, encoding='utf-8') as _f:
        NEWS_INDEX = json.load(_f)
else:
    NEWS_INDEX = {}

_LATEST_MONTH = NEWS_INDEX.get('latest_month', '') if isinstance(NEWS_INDEX, dict) else ''
_NEWS_LATEST_PATH = os.path.join(_NEWS_DIR, f'{_LATEST_MONTH}.json') if _LATEST_MONTH else ''
if _NEWS_LATEST_PATH and os.path.exists(_NEWS_LATEST_PATH):
    with open(_NEWS_LATEST_PATH, encoding='utf-8') as _f:
        NEWS_LATEST = json.load(_f)
else:
    NEWS_LATEST = {}

NEWS_CATEGORY_LABELS = {
    'team': 'チーム・試合',
    'interview': '会見・発言',
    'transfer': '移籍・契約',
    'club': 'クラブ運営',
    'lamasia': 'ラ・マシア',
    'trivia': '小ネタ・SNS',
    'video': '動画',
    # Legacy fallbacks
    'official': 'チーム・試合',
    'jp': 'チーム・試合',
    'local': 'チーム・試合',
}

NEWS_CATEGORY_ORDER = ('team', 'interview', 'transfer', 'club', 'lamasia', 'trivia', 'video')

NEWS_RELIABILITY_LABELS = {
    'confirmed': '確定',
    'reported': '報道',
    'rumor': '噂・単独報道',
    'unverified': '未検証',
}

NEWS_VERIFICATION_LABELS = {
    'verified': '確認済み',
    'unverified': '未検証',
    'excluded': '除外',
}


def _normalize_news_item_for_view(raw):
    item = dict(raw) if isinstance(raw, dict) else {}
    cat = item.get('category', 'team')
    if cat not in NEWS_CATEGORY_ORDER:
        cat = 'team'
    rel = item.get('reliability', 'unverified')
    if rel not in NEWS_RELIABILITY_LABELS:
        rel = 'unverified'
    ver = item.get('verification', 'unverified')
    if ver not in NEWS_VERIFICATION_LABELS:
        ver = 'unverified'

    usage = item.get('usage')
    if isinstance(usage, dict):
        u_status = usage.get('status', 'unused')
        if u_status not in ('unused', 'used', 'skipped'):
            u_status = 'unused'
        u_ep = usage.get('episode') if u_status == 'used' else None
    else:
        u_status, u_ep = 'unused', None

    sources = item.get('sources')
    if not isinstance(sources, list) or not sources:
        if item.get('source') or item.get('url'):
            src_obj = {'name': item.get('source', ''), 'url': item.get('url', '')}
            if item.get('lang') in ('ja', 'en', 'es'):
                src_obj['lang'] = item.get('lang')
            if item.get('translate_url'):
                src_obj['translate_url'] = item.get('translate_url')
            sources = [src_obj]
        else:
            sources = []

    item['category'] = cat
    item['reliability'] = rel
    item['verification'] = ver
    item['usage'] = {'status': u_status, 'episode': u_ep}
    item['sources'] = sources
    item['added_by'] = item.get('added_by', 'actions')
    item['cluster_id'] = item.get('cluster_id', '') or ''
    item['cluster_children'] = []
    return item


def _news_rep_key(item):
    ver = 1 if item.get('verification') == 'verified' else 0
    rel_rank = {'confirmed': 3, 'reported': 2, 'rumor': 1, 'unverified': 0}.get(
        item.get('reliability', 'unverified'), 0
    )
    has_summary = 1 if (item.get('summary') or '').strip() else 0
    muse_bonus = 1 if item.get('added_by') == 'muse' else 0
    return (ver, muse_bonus, rel_rank, has_summary, item.get('published_at', ''))


def _build_news_view(news_data):
    raw_items = news_data.get('items', []) if isinstance(news_data, dict) else []
    visible = []
    for raw in raw_items:
        norm = _normalize_news_item_for_view(raw)
        if norm.get('verification') == 'excluded':
            continue
        visible.append(norm)

    cluster_groups = {}
    for it in visible:
        cid = it.get('cluster_id', '')
        if cid:
            cluster_groups.setdefault(cid, []).append(it)

    display_items = []
    seen_clusters = set()
    for it in visible:
        cid = it.get('cluster_id', '')
        if cid and len(cluster_groups.get(cid, [])) >= 2:
            if cid in seen_clusters:
                continue
            seen_clusters.add(cid)
            members = cluster_groups[cid]
            rep = max(members, key=_news_rep_key)
            children = [m for m in members if m is not rep]
            children.sort(key=lambda x: x.get('published_at', ''), reverse=True)
            rep_copy = dict(rep)
            rep_copy['cluster_children'] = children
            rep_copy['cluster_size'] = len(members)
            display_items.append(rep_copy)
        else:
            it_copy = dict(it)
            it_copy['cluster_children'] = []
            it_copy['cluster_size'] = 1
            display_items.append(it_copy)

    display_items.sort(key=lambda x: x.get('published_at', ''), reverse=True)

    counts = {k: 0 for k in NEWS_CATEGORY_ORDER}
    counts['all'] = len(display_items)
    verified_count = 0
    unused_count = 0
    for it in display_items:
        counts[it['category']] = counts.get(it['category'], 0) + 1
        if it.get('verification') == 'verified':
            verified_count += 1
        if (it.get('usage') or {}).get('status') == 'unused':
            unused_count += 1

    days = []
    current_date = None
    for it in display_items:
        d = it.get('date', '')
        if d != current_date:
            current_date = d
            days.append({
                'date': d,
                'date_label': it.get('date_label') or d,
                'items': [],
            })
        days[-1]['items'].append(it)

    return {
        'month': news_data.get('month', '') if isinstance(news_data, dict) else '',
        'label': news_data.get('label', '') if isinstance(news_data, dict) else '',
        'items': display_items,
        'days': days,
        'counts': counts,
        'verified_count': verified_count,
        'unused_count': unused_count,
        'raw_visible_count': len(visible),
    }


NEWS_LATEST_VIEW = _build_news_view(NEWS_LATEST)


# Load centralized team statistics and squad profile data
_TEAM_STATS_PATH = os.path.join(_BASE_DIR, 'content', 'data', 'stats.json')
if os.path.exists(_TEAM_STATS_PATH):
    with open(_TEAM_STATS_PATH, encoding='utf-8') as _f:
        TEAM_STATS = json.load(_f)
else:
    TEAM_STATS = {}

_SQUAD_PROFILE_PATH = os.path.join(_BASE_DIR, 'content', 'data', 'squad_profile.json')
if os.path.exists(_SQUAD_PROFILE_PATH):
    with open(_SQUAD_PROFILE_PATH, encoding='utf-8') as _f:
        SQUAD_PROFILE = json.load(_f)
else:
    SQUAD_PROFILE = {}

_STATS_INDEX_PATH = os.path.join(_BASE_DIR, 'content', 'data', 'stats', 'index.json')
if os.path.exists(_STATS_INDEX_PATH):
    with open(_STATS_INDEX_PATH, encoding='utf-8') as _f:
        STATS_INDEX = json.load(_f)
else:
    STATS_INDEX = {}


def _asset_hash(rel_path):
    full_path = os.path.join(_BASE_DIR, 'pelican-clean-blog', 'static', rel_path)
    if not os.path.exists(full_path):
        return ''
    with open(full_path, 'rb') as _af:
        return hashlib.sha256(_af.read()).hexdigest()[:8]


ASSET_VERSIONS = {
    'css/custom.css': _asset_hash('css/custom.css'),
    'js/clean-blog.min.js': _asset_hash('js/clean-blog.min.js'),
    'js/news.js': _asset_hash('js/news.js'),
    'js/stats.js': _asset_hash('js/stats.js'),
}

_SPOTIFY_EMBED_RE = re.compile(
    r'(?:<p>\s*)?(<iframe\b[^>]*\bsrc=["\'](https://open\.spotify\.com/embed/([^"\'?#]+)[^"\']*)["\'][^>]*>.*?</iframe>)(?:\s*</p>)?',
    re.IGNORECASE | re.DOTALL,
)
_SPOTIFY_ICON_SVG = (
    '<svg viewBox="0 0 24 24" width="15" height="15" fill="currentColor" '
    'aria-hidden="true" focusable="false">'
    '<path d="M12 0C5.373 0 0 5.373 0 12s5.373 12 12 12 12-5.373 12-12'
    'S18.627 0 12 0zm5.503 17.308a.748.748 0 01-1.029.248c-2.82-1.723'
    '-6.369-2.112-10.548-1.158a.748.748 0 11-.333-1.459c4.573-1.045 '
    '8.497-.595 11.662 1.34a.75.75 0 01.248 1.029zm1.469-3.268a.936.936 '
    '0 01-1.287.308c-3.227-1.983-8.148-2.558-11.965-1.399a.937.937 0 '
    '01-.544-1.793c4.361-1.324 9.782-.682 13.488 1.596a.936.936 0 '
    '01.308 1.288zm.126-3.403c-3.87-2.299-10.255-2.51-13.95-1.389a1.123 '
    '1.123 0 11-.651-2.15c4.242-1.287 11.294-1.038 15.748 1.606a1.124 '
    '1.124 0 01-1.147 1.933z"/></svg>'
)


def _decorate_spotify_iframe(iframe_html):
    def add_class_to_tag(match):
        attrs = match.group(1)
        if re.search(r'\bclass\s*=', attrs, re.IGNORECASE):
            attrs = re.sub(
                r'\bclass\s*=\s*(["\'])(.*?)\1',
                lambda m: f'class={m.group(1)}{m.group(2)} barca-embed__iframe{m.group(1)}',
                attrs,
                count=1,
                flags=re.IGNORECASE,
            )
        else:
            attrs += ' class="barca-embed__iframe"'
        if not re.search(r'\btitle\s*=', attrs, re.IGNORECASE):
            attrs += ' title="Spotify ポッドキャストプレイヤー"'
        return f'<iframe{attrs}>'

    return re.sub(r'<iframe\b([^>]*)>', add_class_to_tag, iframe_html, count=1, flags=re.IGNORECASE)


def enhance_podcast_embeds(content):
    if not content or 'open.spotify.com/embed/' not in content:
        return content

    def _replace(match):
        iframe_html = _decorate_spotify_iframe(match.group(1))
        embed_path = match.group(3).lstrip('/')
        direct_url = html.escape(f'https://open.spotify.com/{embed_path}', quote=True)
        return (
            '<div class="barca-embed barca-embed--spotify" data-barca-embed>'
            '<div class="barca-embed__frame">'
            '<div class="barca-embed__placeholder" aria-hidden="true">'
            '<span class="barca-embed__spinner"></span>'
            '<span class="barca-embed__placeholder-text" data-embed-status>Spotifyプレイヤーを読み込み中…</span>'
            '<span class="barca-embed__placeholder-sub">表示されない場合は下のボタンから直接お聴きいただけます</span>'
            '</div>'
            f'{iframe_html}'
            '</div>'
            '<div class="barca-embed__fallback">'
            f'<a href="{direct_url}" class="barca-embed__link" target="_blank" rel="noopener noreferrer">'
            f'{_SPOTIFY_ICON_SVG}'
            '<span>Spotifyで聴く</span>'
            '</a>'
            '<span class="barca-embed__hint">埋め込みプレイヤーが表示されない場合はこちら</span>'
            '</div>'
            '</div>'
        )

    return _SPOTIFY_EMBED_RE.sub(_replace, content)


JINJA_FILTERS = {
    'enhance_podcast_embeds': enhance_podcast_embeds,
}
