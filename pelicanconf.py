#!/usr/bin/env python
# -*- coding: utf-8 -*- #
from __future__ import unicode_literals
import json
import os

AUTHOR = 'barca.fm'
SITENAME = 'barca.fm'
SITEURL = ''

PATH = 'content'
STATIC_PATHS = ['images', 'extra/CNAME', '.circleci']
EXTRA_PATH_METADATA = {
    'extra/CNAME': {'path': 'CNAME'},
    '.circleci/config.yml': {'path': '.circleci/config.yml'}
    }

TIMEZONE = 'Asia/Tokyo'
DEFAULT_LANG = 'ja_JP'

# Feed generation is usually not desired when developing
FEED_ALL_ATOM = None
CATEGORY_FEED_ATOM = None
TRANSLATION_FEED_ATOM = None
AUTHOR_FEED_ATOM = None
AUTHOR_FEED_RSS = None

# Blogroll
LINKS = (
    ('Anchor', 'https://anchor.fm/barcafm'),
    ('Apple Podcasts', 'https://itunes.apple.com/us/podcast/barca-fm/id1456396781'),  # noqa: E501
    ('Google Podcasts', 'https://www.google.com/podcasts?feed=aHR0cHM6Ly9hbmNob3IuZm0vcy85YmE1ZWM0L3BvZGNhc3QvcnNz'),  # noqa: E501
    ('Spotify', 'https://open.spotify.com/show/1mQFwZhuNUK5cawwgc8opB'),
    ('Overcast', 'https://overcast.fm/itunes1456396781/barca-fm'),
    ('Pocket Casts', 'https://pca.st/mk89'),
)

# Social widget
# SOCIAL = (('You can add links in your config file', '#'),
#           ('Another social link', '#'),)
SOCIAL = (('twitter', 'http://twitter.com/barca_fm_14'),)

DEFAULT_PAGINATION = 10

# Uncomment following line if you want document-relative URLs when developing
# RELATIVE_URLS = True

THEME = './pelican-clean-blog'
CSS_OVERRIDE = 'theme/css/custom.css'
SITESUBTITLE = 'バルサ好きの二人によるFCバルセロナについてのゆるトーク'
SHOW_FULL_ARTICLE = False
HEADER_COVER = 'images/camp_nou_main.jpg'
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
    ('日程・結果', '/schedule/'),
    ('負傷者', '/injuries/'),
    ('移籍噂', '/transfers/'),
)
ARTICLE_EXCLUDES = ['data']
PAGE_EXCLUDES = ['data']

# Load centralized team status data
_TEAM_STATUS_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    'content', 'data', 'team_status.json'
)
if os.path.exists(_TEAM_STATUS_PATH):
    with open(_TEAM_STATUS_PATH, encoding='utf-8') as _f:
        TEAM_STATUS = json.load(_f)
else:
    TEAM_STATUS = {}

