#!/usr/bin/env python
# -*- coding: utf-8 -*- #
from __future__ import unicode_literals
import json
import os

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
SITE_DESCRIPTION = 'バルサ好きの二人によるFCバルセロナについてのポッドキャスト「barca.fm」。最新ニュース・会見まとめ、試合日程・結果（日本時間）、負傷者・出場停止情報、移籍噂、エピソードのShow Notesを発信しています。'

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


