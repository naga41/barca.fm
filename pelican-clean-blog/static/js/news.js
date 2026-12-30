/*!
 * barca.fm /news/ interactive controls (dependency-free vanilla JavaScript)
 * Handles category filtering and on-demand monthly JSON archive loading.
 */
(function () {
    'use strict';

    var CATEGORY_LABELS = {
        official: '公式',
        interview: '会見・発言',
        jp: '日本語',
        local: '現地報道',
        video: '動画'
    };

    var FILTER_KEYS = ['all', 'official', 'interview', 'jp', 'local', 'video'];

    function isSafeHttpUrl(url) {
        if (typeof url !== 'string') {
            return false;
        }
        return url.indexOf('https://') === 0 || url.indexOf('http://') === 0;
    }

    function createEl(tag, className, text) {
        var el = document.createElement(tag);
        if (className) {
            el.className = className;
        }
        if (typeof text === 'string') {
            el.textContent = text;
        }
        return el;
    }

    function buildTimelineFragment(items) {
        var frag = document.createDocumentFragment();
        var currentDate = '';
        var currentSection = null;
        var currentList = null;

        items.forEach(function (item) {
            var dateKey = item.date || '';
            if (dateKey !== currentDate) {
                currentDate = dateKey;
                currentSection = createEl('section', 'barca-news-day');
                currentSection.setAttribute('data-date', dateKey);

                var head = createEl('h2', 'barca-news-day__head');
                head.appendChild(createEl('span', '', item.date_label || dateKey));
                currentSection.appendChild(head);

                currentList = createEl('div', 'barca-news-day__list');
                currentSection.appendChild(currentList);
                frag.appendChild(currentSection);
            }

            var article = createEl('article', 'barca-news-item');
            var cat = item.category || 'local';
            article.setAttribute('data-category', cat);

            var aside = createEl('div', 'barca-news-item__aside');
            var timeEl = createEl('time', 'barca-news-item__time', item.time || '');
            if (item.published_at) {
                timeEl.setAttribute('datetime', item.published_at);
            }
            aside.appendChild(timeEl);
            aside.appendChild(createEl('span', 'barca-news-cat barca-news-cat--' + cat, CATEGORY_LABELS[cat] || cat));
            article.appendChild(aside);

            var body = createEl('div', 'barca-news-item__body');
            var titleEl = createEl('h3', 'barca-news-item__title');
            if (isSafeHttpUrl(item.url)) {
                var link = createEl('a', '', item.title || '');
                link.href = item.url;
                link.target = '_blank';
                link.rel = 'noopener noreferrer';
                titleEl.appendChild(link);
            } else {
                titleEl.textContent = item.title || '';
            }
            body.appendChild(titleEl);

            if (item.summary) {
                body.appendChild(createEl('p', 'barca-news-item__summary', item.summary));
            }

            var meta = createEl('div', 'barca-news-item__meta');
            meta.appendChild(createEl('span', 'barca-news-item__source', item.source || ''));
            if (item.lang === 'es' || item.lang === 'en') {
                meta.appendChild(createEl('span', 'barca-news-lang', item.lang.toUpperCase()));
            }
            if (item.ai_translated) {
                meta.appendChild(createEl('span', 'barca-news-ai-tag', 'AI日本語要約'));
            }
            if (isSafeHttpUrl(item.translate_url)) {
                var trLink = createEl('a', 'barca-news-translate', 'Google翻訳で読む');
                trLink.href = item.translate_url;
                trLink.target = '_blank';
                trLink.rel = 'noopener noreferrer';
                meta.appendChild(trLink);
            }
            body.appendChild(meta);

            article.appendChild(body);
            currentList.appendChild(article);
        });

        return frag;
    }

    function initNewsPage() {
        var timeline = document.getElementById('barca-news-timeline');
        var emptyEl = document.getElementById('barca-news-empty');
        var statusEl = document.getElementById('barca-news-status');
        var countPill = document.getElementById('barca-news-active-count');
        var monthSelect = document.getElementById('barca-news-month');
        var filterButtons = document.querySelectorAll('[data-news-filter]');

        if (!timeline) {
            return;
        }

        var initialHtml = timeline.innerHTML;
        var initialMonth = monthSelect ? (monthSelect.getAttribute('data-initial-month') || '') : '';
        var newsBase = monthSelect ? (monthSelect.getAttribute('data-news-base') || '/data/news/') : '/data/news/';
        var monthCache = {};
        var activeFilter = 'all';
        var activeMonthLabel = '';
        if (monthSelect && monthSelect.selectedOptions && monthSelect.selectedOptions.length > 0) {
            activeMonthLabel = monthSelect.selectedOptions[0].textContent.replace(/（.*）/, '').trim();
        }

        function setStatus(message, isError) {
            if (!statusEl) {
                return;
            }
            if (!message) {
                statusEl.hidden = true;
                statusEl.textContent = '';
                statusEl.classList.remove('is-error');
                return;
            }
            statusEl.hidden = false;
            statusEl.textContent = message;
            statusEl.classList.toggle('is-error', Boolean(isError));
        }

        function updateCountsFromDom() {
            var counts = { all: 0, official: 0, interview: 0, jp: 0, local: 0, video: 0 };
            var items = timeline.querySelectorAll('.barca-news-item');
            Array.prototype.forEach.call(items, function (el) {
                counts.all += 1;
                var cat = el.getAttribute('data-category');
                if (counts.hasOwnProperty(cat)) {
                    counts[cat] += 1;
                }
            });
            FILTER_KEYS.forEach(function (key) {
                var badge = document.querySelector('[data-filter-count="' + key + '"]');
                if (badge) {
                    badge.textContent = String(counts[key]);
                }
            });
        }

        function applyFilter(filterKey) {
            activeFilter = filterKey || 'all';
            Array.prototype.forEach.call(filterButtons, function (btn) {
                var isActive = btn.getAttribute('data-news-filter') === activeFilter;
                btn.classList.toggle('is-active', isActive);
                btn.setAttribute('aria-pressed', isActive ? 'true' : 'false');
            });

            var visibleCount = 0;
            var daySections = timeline.querySelectorAll('.barca-news-day');
            Array.prototype.forEach.call(daySections, function (sec) {
                var secVisible = 0;
                var items = sec.querySelectorAll('.barca-news-item');
                Array.prototype.forEach.call(items, function (item) {
                    var matches = activeFilter === 'all' || item.getAttribute('data-category') === activeFilter;
                    item.hidden = !matches;
                    if (matches) {
                        secVisible += 1;
                        visibleCount += 1;
                    }
                });
                sec.hidden = secVisible === 0;
            });

            if (emptyEl) {
                emptyEl.hidden = visibleCount > 0;
            }
            if (countPill) {
                var labelPrefix = activeMonthLabel ? activeMonthLabel + ' ' : '';
                if (activeFilter === 'all') {
                    countPill.textContent = labelPrefix + visibleCount + '件';
                } else {
                    countPill.textContent = labelPrefix + (CATEGORY_LABELS[activeFilter] || activeFilter) + ' ' + visibleCount + '件';
                }
            }
        }

        Array.prototype.forEach.call(filterButtons, function (btn) {
            btn.addEventListener('click', function () {
                applyFilter(btn.getAttribute('data-news-filter'));
            });
        });

        function renderMonthData(data) {
            timeline.textContent = '';
            var items = (data && Array.isArray(data.items)) ? data.items : [];
            activeMonthLabel = (data && data.label) ? data.label : activeMonthLabel;
            if (items.length > 0) {
                timeline.appendChild(buildTimelineFragment(items));
            }
            updateCountsFromDom();
            applyFilter(activeFilter);
            setStatus('', false);
        }

        if (monthSelect) {
            monthSelect.addEventListener('change', function () {
                var month = monthSelect.value;
                if (!/^\d{4}-\d{2}$/.test(month)) {
                    return;
                }
                if (monthSelect.selectedOptions && monthSelect.selectedOptions.length > 0) {
                    activeMonthLabel = monthSelect.selectedOptions[0].textContent.replace(/（.*）/, '').trim();
                }

                if (month === initialMonth) {
                    timeline.innerHTML = initialHtml;
                    updateCountsFromDom();
                    applyFilter(activeFilter);
                    setStatus('', false);
                    return;
                }

                if (monthCache[month]) {
                    renderMonthData(monthCache[month]);
                    return;
                }

                setStatus(activeMonthLabel + 'のアーカイブを読み込み中…', false);
                var reqUrl = newsBase + month + '.json';
                fetch(reqUrl)
                    .then(function (resp) {
                        if (!resp.ok) {
                            throw new Error('HTTP ' + resp.status);
                        }
                        return resp.json();
                    })
                    .then(function (data) {
                        monthCache[month] = data;
                        if (monthSelect.value === month) {
                            renderMonthData(data);
                        }
                    })
                    .catch(function () {
                        setStatus(activeMonthLabel + 'のアーカイブを読み込めませんでした。', true);
                    });
            });
        }
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', initNewsPage);
    } else {
        initNewsPage();
    }
})();
