/*!
 * barca.fm /news/ interactive controls (dependency-free vanilla JavaScript)
 * Handles category + verified/unused filtering, topic cluster rendering,
 * on-demand monthly JSON archive loading, and hidden ?pick=1 show-notes mode.
 */
(function () {
    'use strict';

    var CATEGORY_ORDER = ['team', 'interview', 'transfer', 'club', 'lamasia', 'trivia', 'video'];
    var CATEGORY_LABELS = {
        team: 'チーム・試合',
        interview: '会見・発言',
        transfer: '移籍・契約',
        club: 'クラブ運営',
        lamasia: 'ラ・マシア',
        trivia: '小ネタ・SNS',
        video: '動画',
        // Legacy fallbacks
        official: 'チーム・試合',
        jp: 'チーム・試合',
        local: 'チーム・試合'
    };

    var RELIABILITY_LABELS = {
        confirmed: '確定',
        reported: '報道',
        rumor: '噂・単独報道',
        unverified: '未検証'
    };

    var FILTER_KEYS = ['all'].concat(CATEGORY_ORDER);
    var PITCH_OFF_CATS = { team: true, interview: true, lamasia: true, official: true, jp: true, local: true };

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

    function normalizeItem(raw) {
        var item = {};
        var key;
        if (raw && typeof raw === 'object') {
            for (key in raw) {
                if (Object.prototype.hasOwnProperty.call(raw, key)) {
                    item[key] = raw[key];
                }
            }
        }
        var cat = item.category || 'team';
        if (CATEGORY_ORDER.indexOf(cat) === -1) {
            cat = 'team';
        }
        var rel = item.reliability || 'unverified';
        if (!Object.prototype.hasOwnProperty.call(RELIABILITY_LABELS, rel)) {
            rel = 'unverified';
        }
        var ver = item.verification || 'unverified';
        if (ver !== 'verified' && ver !== 'excluded') {
            ver = 'unverified';
        }

        var usageStatus = 'unused';
        var usageEpisode = null;
        if (item.usage && typeof item.usage === 'object') {
            if (item.usage.status === 'used' || item.usage.status === 'skipped') {
                usageStatus = item.usage.status;
            }
            if (usageStatus === 'used' && item.usage.episode) {
                var parsedEp = parseInt(item.usage.episode, 10);
                if (!isNaN(parsedEp) && parsedEp > 0) {
                    usageEpisode = parsedEp;
                }
            }
        }

        var sources = [];
        if (Array.isArray(item.sources) && item.sources.length > 0) {
            item.sources.forEach(function (s) {
                if (s && (s.name || s.url)) {
                    sources.push({
                        name: s.name || s.source || '',
                        url: s.url || '',
                        lang: s.lang || '',
                        translate_url: s.translate_url || ''
                    });
                }
            });
        } else if (item.source || item.url) {
            sources.push({
                name: item.source || '',
                url: item.url || '',
                lang: item.lang || '',
                translate_url: item.translate_url || ''
            });
        }

        item.id = item.id || '';
        item.category = cat;
        item.reliability = rel;
        item.verification = ver;
        item.usage = { status: usageStatus, episode: usageEpisode };
        item.sources = sources;
        item.source = item.source || (sources[0] ? sources[0].name : '');
        item.url = item.url || (sources[0] ? sources[0].url : '');
        item.added_by = item.added_by || 'actions';
        item.cluster_id = item.cluster_id || '';
        item.cluster_children = [];
        item.cluster_size = 1;
        return item;
    }

    function repScore(item) {
        var relRank = { confirmed: 3, reported: 2, rumor: 1, unverified: 0 };
        return (
            (item.verification === 'verified' ? 100000 : 0) +
            (item.added_by === 'muse' ? 10000 : 0) +
            (relRank[item.reliability] || 0) * 1000 +
            (item.summary ? 100 : 0)
        );
    }

    function buildDisplayItems(rawItems) {
        var visible = [];
        (rawItems || []).forEach(function (raw) {
            var norm = normalizeItem(raw);
            if (norm.verification !== 'excluded') {
                visible.push(norm);
            }
        });

        var clusterGroups = {};
        visible.forEach(function (it) {
            if (it.cluster_id) {
                if (!clusterGroups[it.cluster_id]) {
                    clusterGroups[it.cluster_id] = [];
                }
                clusterGroups[it.cluster_id].push(it);
            }
        });

        var display = [];
        var seenClusters = {};
        visible.forEach(function (it) {
            var cid = it.cluster_id;
            if (cid && clusterGroups[cid] && clusterGroups[cid].length >= 2) {
                if (seenClusters[cid]) {
                    return;
                }
                seenClusters[cid] = true;
                var members = clusterGroups[cid].slice();
                var rep = members[0];
                members.forEach(function (m) {
                    var sM = repScore(m);
                    var sR = repScore(rep);
                    if (sM > sR || (sM === sR && (m.published_at || '') > (rep.published_at || ''))) {
                        rep = m;
                    }
                });
                var children = members.filter(function (m) { return m !== rep; });
                children.sort(function (a, b) {
                    return (b.published_at || '').localeCompare(a.published_at || '');
                });
                rep.cluster_children = children;
                rep.cluster_size = members.length;
                display.push(rep);
            } else {
                display.push(it);
            }
        });

        display.sort(function (a, b) {
            return (b.published_at || '').localeCompare(a.published_at || '');
        });
        return display;
    }

    function buildTimelineFragment(displayItems) {
        var frag = document.createDocumentFragment();
        var currentDate = '';
        var currentSection = null;
        var currentList = null;

        displayItems.forEach(function (item) {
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

            var usageStatus = (item.usage && item.usage.status) || 'unused';
            var usageEp = (item.usage && item.usage.episode) || '';
            var article = createEl('article', 'barca-news-item');
            article.setAttribute('data-item-id', item.id || '');
            article.setAttribute('data-category', item.category);
            article.setAttribute('data-verification', item.verification);
            article.setAttribute('data-reliability', item.reliability);
            article.setAttribute('data-usage-status', usageStatus);
            article.setAttribute('data-usage-episode', usageEp ? String(usageEp) : '');
            article.setAttribute('data-cluster-id', item.cluster_id || '');
            article.setAttribute('data-cluster-size', String(item.cluster_size || 1));

            var aside = createEl('div', 'barca-news-item__aside');
            if (item.time) {
                var timeEl = createEl('time', 'barca-news-item__time', item.time);
                if (item.published_at) {
                    timeEl.setAttribute('datetime', item.published_at);
                }
                aside.appendChild(timeEl);
            }
            aside.appendChild(
                createEl(
                    'span',
                    'barca-news-cat barca-news-cat--' + item.category,
                    CATEGORY_LABELS[item.category] || item.category
                )
            );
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
            if (item.sources && item.sources.length > 1) {
                var srcWrap = createEl('span', 'barca-news-sources');
                item.sources.forEach(function (src, sIdx) {
                    if (isSafeHttpUrl(src.url)) {
                        var sLink = createEl('a', 'barca-news-source-link', src.name || src.url);
                        sLink.href = src.url;
                        sLink.target = '_blank';
                        sLink.rel = 'noopener noreferrer';
                        srcWrap.appendChild(sLink);
                    } else {
                        srcWrap.appendChild(createEl('span', 'barca-news-item__source', src.name || ''));
                    }
                    if (sIdx < item.sources.length - 1) {
                        var sep = createEl('span', 'barca-news-source-sep', '/');
                        sep.setAttribute('aria-hidden', 'true');
                        srcWrap.appendChild(sep);
                    }
                });
                meta.appendChild(srcWrap);
            } else {
                meta.appendChild(createEl('span', 'barca-news-item__source', item.source || ''));
            }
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

            if (item.cluster_children && item.cluster_children.length > 0) {
                var details = createEl('details', 'barca-news-cluster');
                var childNames = item.cluster_children.map(function (c) { return c.source || ''; }).filter(Boolean).join('・');
                var summaryText = '関連報道 他' + item.cluster_children.length + '件' + (childNames ? '（' + childNames + '）' : '');
                details.appendChild(createEl('summary', 'barca-news-cluster__summary', summaryText));
                var ul = createEl('ul', 'barca-news-cluster__list');
                item.cluster_children.forEach(function (ch) {
                    var li = createEl('li', 'barca-news-cluster__item');
                    li.appendChild(createEl('span', 'barca-news-cluster__source', ch.source || ''));
                    if (isSafeHttpUrl(ch.url)) {
                        var chLink = createEl('a', '', ch.title || '');
                        chLink.href = ch.url;
                        chLink.target = '_blank';
                        chLink.rel = 'noopener noreferrer';
                        li.appendChild(chLink);
                    } else {
                        li.appendChild(createEl('span', '', ch.title || ''));
                    }
                    if (ch.time) {
                        var shortDate = (ch.date || '').slice(5).replace('-', '/');
                        var chTime = createEl('time', 'barca-news-cluster__time', (shortDate ? shortDate + ' ' : '') + ch.time);
                        if (ch.published_at) {
                            chTime.setAttribute('datetime', ch.published_at);
                        }
                        li.appendChild(chTime);
                    }
                    ul.appendChild(li);
                });
                details.appendChild(ul);
                body.appendChild(details);
            }

            article.appendChild(body);
            currentList.appendChild(article);
        });

        return frag;
    }

    function formatShortDate(dateStr) {
        if (!dateStr || typeof dateStr !== 'string') {
            return '';
        }
        var parts = dateStr.split('-');
        if (parts.length !== 3) {
            return dateStr;
        }
        return parseInt(parts[1], 10) + '/' + parseInt(parts[2], 10);
    }

    function buildShowNotesDraft(selectedItems) {
        var sorted = selectedItems.slice().sort(function (a, b) {
            return (a.published_at || a.date || '').localeCompare(b.published_at || b.date || '');
        });

        var pitchOff = [];
        var other = [];
        var sources = [];
        var seenUrls = {};

        sorted.forEach(function (item) {
            var d = formatShortDate(item.date);
            var dateTag = d ? '（' + d + '）' : '';
            var line = '*   **' + (item.title || '') + '**' + dateTag;
            if (item.summary) {
                line += ': ' + item.summary;
            }
            if (PITCH_OFF_CATS[item.category]) {
                pitchOff.push(line);
            } else {
                other.push(line);
            }

            // Collect sources from the item itself and any clustered related reports
            var allEntries = [item];
            if (Array.isArray(item.cluster_children)) {
                item.cluster_children.forEach(function (ch) { allEntries.push(ch); });
            }
            allEntries.forEach(function (entry) {
                var srcList = (Array.isArray(entry.sources) && entry.sources.length > 0)
                    ? entry.sources
                    : ((entry.source || entry.url) ? [{ name: entry.source || '', url: entry.url || '' }] : []);
                srcList.forEach(function (src) {
                    var url = (src.url || '').trim();
                    if (!url || !isSafeHttpUrl(url)) {
                        return;
                    }
                    if (seenUrls[url]) {
                        return;
                    }
                    seenUrls[url] = true;
                    var sName = (src.name || '').trim();
                    var label = (entry.title || sName || url) + (sName ? '（' + sName + '）' : '');
                    sources.push('*   [' + label + '](' + url + ')');
                });
            });
        });

        var sections = [];
        if (pitchOff.length > 0) {
            sections.push('### ピッチ外の出来事\n\n' + pitchOff.join('\n'));
        }
        if (other.length > 0) {
            sections.push('### その他ニュース＆噂\n\n' + other.join('\n'));
        }
        var body = sections.join('\n\n');
        var srcBlock = sources.length > 0
            ? '---\n\n### 情報ソース\n\n' + sources.join('\n')
            : '---\n\n### 情報ソース\n\n（URLのあるソースなし）';
        return (body ? body + '\n\n' : '') + srcBlock;
    }

    function buildEditorialBadgesEl(article) {
        var verification = article.getAttribute('data-verification') || 'unverified';
        var reliability = article.getAttribute('data-reliability') || 'unverified';
        var usageStatus = article.getAttribute('data-usage-status') || 'unused';
        var usageEp = article.getAttribute('data-usage-episode') || '';
        var clusterSize = parseInt(article.getAttribute('data-cluster-size') || '1', 10) || 1;
        if (clusterSize <= 1 && article.querySelector('.barca-news-cluster')) {
            clusterSize = 1 + article.querySelectorAll('.barca-news-cluster__item').length;
        }
        var isVerified = verification === 'verified';

        var badges = createEl('div', 'barca-news-item__badges');
        if (isVerified) {
            badges.appendChild(createEl('span', 'barca-news-verify barca-news-verify--verified', '✓ 確認済み'));
        } else {
            badges.appendChild(createEl('span', 'barca-news-verify barca-news-verify--unverified', '未検証'));
        }
        if (!(reliability === 'unverified' && verification === 'unverified')) {
            badges.appendChild(
                createEl(
                    'span',
                    'barca-news-rel barca-news-rel--' + reliability,
                    RELIABILITY_LABELS[reliability] || reliability
                )
            );
        }
        if (usageStatus === 'used' && usageEp) {
            badges.appendChild(createEl('span', 'barca-news-usage barca-news-usage--used', '第' + usageEp + '回で使用'));
        } else if (usageStatus === 'used') {
            badges.appendChild(createEl('span', 'barca-news-usage barca-news-usage--used', '使用済み'));
        } else if (usageStatus === 'skipped') {
            badges.appendChild(createEl('span', 'barca-news-usage barca-news-usage--skipped', '見送り'));
        }
        if (clusterSize > 1) {
            badges.appendChild(createEl('span', 'barca-news-cluster-badge', '関連 ' + clusterSize + '件'));
        }
        return badges;
    }

    function createPickToggleBar() {
        var controls = document.querySelector('.barca-news-controls');
        if (!controls) {
            return [];
        }
        var existing = controls.querySelector('.barca-news-toggles');
        if (existing) {
            return existing.querySelectorAll('[data-news-toggle]');
        }

        var wrap = createEl('div', 'barca-news-toggles');
        wrap.setAttribute('role', 'group');
        wrap.setAttribute('aria-label', '状態・使用状況で絞り込む');

        function makeToggle(key, labelText, dotClass) {
            var btn = createEl('button', 'barca-news-toggle');
            btn.type = 'button';
            btn.setAttribute('data-news-toggle', key);
            btn.setAttribute('aria-pressed', 'false');
            var dot = createEl('span', 'barca-news-toggle__dot ' + dotClass);
            dot.setAttribute('aria-hidden', 'true');
            btn.appendChild(dot);
            btn.appendChild(createEl('span', '', labelText));
            var count = createEl('span', 'barca-news-filter__count', '0');
            count.setAttribute('data-toggle-count', key);
            btn.appendChild(count);
            return btn;
        }

        wrap.appendChild(makeToggle('verified', '確認済みのみ', 'barca-news-toggle__dot--verified'));
        wrap.appendChild(makeToggle('unused', '未使用のみ', 'barca-news-toggle__dot--unused'));
        controls.appendChild(wrap);
        return wrap.querySelectorAll('[data-news-toggle]');
    }

    function createPickController(options) {
        var timeline = options.timeline;
        var itemsById = {};
        var pickedOrder = [];
        var pickedSet = {};

        document.body.classList.add('is-news-pick-mode');

        var toggleButtons = createPickToggleBar();

        // Floating bottom bar
        var bar = createEl('div', 'barca-pick-bar');
        bar.setAttribute('role', 'region');
        bar.setAttribute('aria-label', 'Show Notes ピック操作バー');

        var info = createEl('div', 'barca-pick-bar__info');
        info.appendChild(createEl('span', 'barca-pick-bar__mode', 'PICK MODE'));
        var countLabel = createEl('span', 'barca-pick-bar__count', '0件選択中');
        info.appendChild(countLabel);
        bar.appendChild(info);

        var actions = createEl('div', 'barca-pick-bar__actions');
        var genBtn = createEl('button', 'barca-pick-btn barca-pick-btn--primary', 'Show Notes 下書きを生成');
        genBtn.type = 'button';
        genBtn.disabled = true;

        var clearBtn = createEl('button', 'barca-pick-btn', 'クリア');
        clearBtn.type = 'button';
        clearBtn.disabled = true;

        var exitLink = createEl('a', 'barca-pick-btn barca-pick-btn--ghost', '終了');
        exitLink.href = window.location.pathname;

        actions.appendChild(genBtn);
        actions.appendChild(clearBtn);
        actions.appendChild(exitLink);
        bar.appendChild(actions);
        document.body.appendChild(bar);

        // Modal (created once, hidden until generated)
        var modal = createEl('div', 'barca-pick-modal');
        modal.hidden = true;
        modal.setAttribute('role', 'dialog');
        modal.setAttribute('aria-modal', 'true');
        modal.setAttribute('aria-labelledby', 'barca-pick-modal-title');

        var backdrop = createEl('div', 'barca-pick-modal__backdrop');
        var dialog = createEl('div', 'barca-pick-modal__dialog');

        var header = createEl('div', 'barca-pick-modal__head');
        var modalTitle = createEl('h2', 'barca-pick-modal__title', 'Show Notes 下書き');
        modalTitle.id = 'barca-pick-modal-title';
        var closeBtn = createEl('button', 'barca-pick-modal__close', '×');
        closeBtn.type = 'button';
        closeBtn.setAttribute('aria-label', '閉じる');
        header.appendChild(modalTitle);
        header.appendChild(closeBtn);
        dialog.appendChild(header);

        var textarea = createEl('textarea', 'barca-pick-modal__textarea');
        textarea.rows = 16;
        textarea.readOnly = true;
        textarea.setAttribute('aria-label', '生成されたShow Notes下書き');
        dialog.appendChild(textarea);

        var idNote = createEl('p', 'barca-pick-modal__ids');
        dialog.appendChild(idNote);

        var footer = createEl('div', 'barca-pick-modal__foot');
        var copyBtn = createEl('button', 'barca-pick-btn barca-pick-btn--primary', 'クリップボードにコピー');
        copyBtn.type = 'button';
        var copyStatus = createEl('span', 'barca-pick-modal__status', '');
        copyStatus.setAttribute('role', 'status');
        var doneBtn = createEl('button', 'barca-pick-btn', '閉じる');
        doneBtn.type = 'button';

        footer.appendChild(copyBtn);
        footer.appendChild(copyStatus);
        footer.appendChild(doneBtn);
        dialog.appendChild(footer);

        modal.appendChild(backdrop);
        modal.appendChild(dialog);
        document.body.appendChild(modal);

        function updateBar() {
            var n = pickedOrder.length;
            countLabel.textContent = n + '件選択中';
            genBtn.disabled = n === 0;
            clearBtn.disabled = n === 0;
        }

        function readFallbackItemFromArticle(article) {
            var id = article.getAttribute('data-item-id') || '';
            var titleLink = article.querySelector('.barca-news-item__title a');
            var titleEl = article.querySelector('.barca-news-item__title');
            var summaryEl = article.querySelector('.barca-news-item__summary');
            var sourceEl = article.querySelector('.barca-news-item__source');
            var dayEl = article.closest('.barca-news-day');
            var dateStr = dayEl ? (dayEl.getAttribute('data-date') || '') : '';
            var timeEl = article.querySelector('.barca-news-item__time');
            var url = titleLink ? (titleLink.getAttribute('href') || '') : '';
            var srcName = sourceEl ? sourceEl.textContent.trim() : '';
            return {
                id: id,
                date: dateStr,
                published_at: timeEl ? (timeEl.getAttribute('datetime') || dateStr) : dateStr,
                category: article.getAttribute('data-category') || 'team',
                title: titleEl ? titleEl.textContent.trim() : '',
                summary: summaryEl ? summaryEl.textContent.trim() : '',
                source: srcName,
                url: url,
                sources: (url || srcName) ? [{ name: srcName, url: url }] : [],
                cluster_children: []
            };
        }

        function registerDisplayItems(displayItems) {
            (displayItems || []).forEach(function (it) {
                if (it && it.id) {
                    itemsById[it.id] = it;
                }
            });
        }

        function decorateTimeline() {
            var articles = timeline.querySelectorAll('.barca-news-item');
            Array.prototype.forEach.call(articles, function (article) {
                var id = article.getAttribute('data-item-id') || '';
                if (!id) {
                    return;
                }
                if (!itemsById[id]) {
                    itemsById[id] = readFallbackItemFromArticle(article);
                }

                // Inject editorial badges & verified accent only in pick mode
                article.classList.toggle('is-verified', article.getAttribute('data-verification') === 'verified');
                var body = article.querySelector('.barca-news-item__body');
                if (body && !body.querySelector('.barca-news-item__badges')) {
                    body.insertBefore(buildEditorialBadgesEl(article), body.firstChild);
                }

                if (article.querySelector('.barca-pick-check')) {
                    var existingCb = article.querySelector('.barca-pick-check__input');
                    var isChecked = Boolean(pickedSet[id]);
                    if (existingCb) {
                        existingCb.checked = isChecked;
                    }
                    article.classList.toggle('is-picked', isChecked);
                    return;
                }

                var label = createEl('label', 'barca-pick-check');
                var cb = document.createElement('input');
                cb.type = 'checkbox';
                cb.className = 'barca-pick-check__input';
                cb.value = id;
                cb.checked = Boolean(pickedSet[id]);
                cb.setAttribute('aria-label', 'Show Notesに追加');

                var mark = createEl('span', 'barca-pick-check__box');
                mark.setAttribute('aria-hidden', 'true');

                label.appendChild(cb);
                label.appendChild(mark);
                article.insertBefore(label, article.firstChild);
                article.classList.toggle('is-picked', cb.checked);

                cb.addEventListener('change', function () {
                    if (cb.checked) {
                        if (!pickedSet[id]) {
                            pickedSet[id] = true;
                            pickedOrder.push(id);
                        }
                    } else {
                        delete pickedSet[id];
                        pickedOrder = pickedOrder.filter(function (x) { return x !== id; });
                    }
                    article.classList.toggle('is-picked', cb.checked);
                    updateBar();
                });
            });
            updateBar();
        }

        function closeModal() {
            modal.hidden = true;
            copyStatus.textContent = '';
        }

        genBtn.addEventListener('click', function () {
            var selected = pickedOrder.map(function (id) { return itemsById[id]; }).filter(Boolean);
            textarea.value = buildShowNotesDraft(selected);
            idNote.textContent = '選択ID（使用状況更新用）: ' + pickedOrder.join(', ');
            copyStatus.textContent = '';
            modal.hidden = false;
            textarea.focus({ preventScroll: true });
            textarea.setSelectionRange(0, 0);
            textarea.scrollTop = 0;
        });

        clearBtn.addEventListener('click', function () {
            pickedOrder = [];
            pickedSet = {};
            var cbs = timeline.querySelectorAll('.barca-pick-check__input');
            Array.prototype.forEach.call(cbs, function (cb) { cb.checked = false; });
            var arts = timeline.querySelectorAll('.barca-news-item.is-picked');
            Array.prototype.forEach.call(arts, function (a) { a.classList.remove('is-picked'); });
            updateBar();
        });

        copyBtn.addEventListener('click', function () {
            var text = textarea.value;
            if (navigator.clipboard && navigator.clipboard.writeText) {
                navigator.clipboard.writeText(text).then(function () {
                    copyStatus.textContent = 'コピーしました';
                }, function () {
                    textarea.select();
                    document.execCommand('copy');
                    copyStatus.textContent = 'コピーしました';
                });
            } else {
                textarea.select();
                document.execCommand('copy');
                copyStatus.textContent = 'コピーしました';
            }
        });

        closeBtn.addEventListener('click', closeModal);
        doneBtn.addEventListener('click', closeModal);
        backdrop.addEventListener('click', closeModal);
        document.addEventListener('keydown', function (ev) {
            if (ev.key === 'Escape' && !modal.hidden) {
                closeModal();
            }
        });

        decorateTimeline();

        return {
            registerDisplayItems: registerDisplayItems,
            decorateTimeline: decorateTimeline,
            toggleButtons: toggleButtons
        };
    }

    function initNewsPage() {
        var timeline = document.getElementById('barca-news-timeline');
        var emptyEl = document.getElementById('barca-news-empty');
        var statusEl = document.getElementById('barca-news-status');
        var countPill = document.getElementById('barca-news-active-count');
        var monthSelect = document.getElementById('barca-news-month');
        var filterButtons = document.querySelectorAll('[data-news-filter]');
        var toggleButtons = [];

        if (!timeline) {
            return;
        }

        var initialHtml = timeline.innerHTML;
        var initialMonth = monthSelect ? (monthSelect.getAttribute('data-initial-month') || '') : '';
        var newsBase = monthSelect ? (monthSelect.getAttribute('data-news-base') || '/data/news/') : '/data/news/';
        var monthCache = {};
        var activeFilter = 'all';
        var onlyVerified = false;
        var onlyUnused = false;
        var activeMonthLabel = '';
        if (monthSelect && monthSelect.selectedOptions && monthSelect.selectedOptions.length > 0) {
            activeMonthLabel = monthSelect.selectedOptions[0].textContent.replace(/（.*）/, '').trim();
        }

        var params = null;
        try {
            params = new URLSearchParams(window.location.search);
        } catch (e) {
            params = null;
        }
        var isPickMode = Boolean(params && params.get('pick') === '1');
        var pickCtrl = null;
        if (isPickMode) {
            pickCtrl = createPickController({ timeline: timeline });
            toggleButtons = pickCtrl.toggleButtons || [];
            if (initialMonth && /^\d{4}-\d{2}$/.test(initialMonth)) {
                fetch(newsBase + initialMonth + '.json')
                    .then(function (resp) { return resp.ok ? resp.json() : null; })
                    .then(function (data) {
                        if (data && Array.isArray(data.items)) {
                            monthCache[initialMonth] = data;
                            pickCtrl.registerDisplayItems(buildDisplayItems(data.items));
                        }
                    })
                    .catch(function () {
                        // DOM fallback data is already registered
                    });
            }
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

        function matchesToggles(el) {
            if (onlyVerified && el.getAttribute('data-verification') !== 'verified') {
                return false;
            }
            if (onlyUnused && el.getAttribute('data-usage-status') !== 'unused') {
                return false;
            }
            return true;
        }

        function updateCountsFromDom() {
            var catCounts = { all: 0 };
            CATEGORY_ORDER.forEach(function (k) { catCounts[k] = 0; });
            var verifiedCount = 0;
            var unusedCount = 0;

            var items = timeline.querySelectorAll('.barca-news-item');
            Array.prototype.forEach.call(items, function (el) {
                var cat = el.getAttribute('data-category');
                var ver = el.getAttribute('data-verification');
                var usageStatus = el.getAttribute('data-usage-status') || 'unused';
                var matchesCat = activeFilter === 'all' || cat === activeFilter;

                if (matchesToggles(el)) {
                    catCounts.all += 1;
                    if (Object.prototype.hasOwnProperty.call(catCounts, cat)) {
                        catCounts[cat] += 1;
                    }
                }
                if (matchesCat && (!onlyUnused || usageStatus === 'unused') && ver === 'verified') {
                    verifiedCount += 1;
                }
                if (matchesCat && (!onlyVerified || ver === 'verified') && usageStatus === 'unused') {
                    unusedCount += 1;
                }
            });

            FILTER_KEYS.forEach(function (key) {
                var badge = document.querySelector('[data-filter-count="' + key + '"]');
                if (badge) {
                    badge.textContent = String(catCounts[key] || 0);
                }
            });
            var vBadge = document.querySelector('[data-toggle-count="verified"]');
            if (vBadge) {
                vBadge.textContent = String(verifiedCount);
            }
            var uBadge = document.querySelector('[data-toggle-count="unused"]');
            if (uBadge) {
                uBadge.textContent = String(unusedCount);
            }
        }

        function applyFilters() {
            Array.prototype.forEach.call(filterButtons, function (btn) {
                var isActive = btn.getAttribute('data-news-filter') === activeFilter;
                btn.classList.toggle('is-active', isActive);
                btn.setAttribute('aria-pressed', isActive ? 'true' : 'false');
            });
            Array.prototype.forEach.call(toggleButtons, function (btn) {
                var key = btn.getAttribute('data-news-toggle');
                var isActive = (key === 'verified' && onlyVerified) || (key === 'unused' && onlyUnused);
                btn.classList.toggle('is-active', isActive);
                btn.setAttribute('aria-pressed', isActive ? 'true' : 'false');
            });

            var visibleCount = 0;
            var daySections = timeline.querySelectorAll('.barca-news-day');
            Array.prototype.forEach.call(daySections, function (sec) {
                var secVisible = 0;
                var items = sec.querySelectorAll('.barca-news-item');
                Array.prototype.forEach.call(items, function (item) {
                    var matchesCat = activeFilter === 'all' || item.getAttribute('data-category') === activeFilter;
                    var matches = matchesCat && matchesToggles(item);
                    item.hidden = !matches;
                    if (matches) {
                        secVisible += 1;
                        visibleCount += 1;
                    }
                });
                sec.hidden = secVisible === 0;
            });

            updateCountsFromDom();

            if (emptyEl) {
                emptyEl.hidden = visibleCount > 0;
            }
            if (countPill) {
                var parts = [];
                if (activeMonthLabel) {
                    parts.push(activeMonthLabel);
                }
                if (activeFilter !== 'all') {
                    parts.push(CATEGORY_LABELS[activeFilter] || activeFilter);
                }
                if (onlyVerified) {
                    parts.push('確認済み');
                }
                if (onlyUnused) {
                    parts.push('未使用');
                }
                parts.push(visibleCount + '件');
                countPill.textContent = parts.join(' ');
            }
        }

        Array.prototype.forEach.call(filterButtons, function (btn) {
            btn.addEventListener('click', function () {
                activeFilter = btn.getAttribute('data-news-filter') || 'all';
                applyFilters();
            });
        });

        Array.prototype.forEach.call(toggleButtons, function (btn) {
            btn.addEventListener('click', function () {
                var key = btn.getAttribute('data-news-toggle');
                if (key === 'verified') {
                    onlyVerified = !onlyVerified;
                } else if (key === 'unused') {
                    onlyUnused = !onlyUnused;
                }
                applyFilters();
            });
        });

        function renderMonthData(data) {
            timeline.textContent = '';
            var rawItems = (data && Array.isArray(data.items)) ? data.items : [];
            var displayItems = buildDisplayItems(rawItems);
            activeMonthLabel = (data && data.label) ? data.label : activeMonthLabel;
            if (displayItems.length > 0) {
                timeline.appendChild(buildTimelineFragment(displayItems));
            }
            if (pickCtrl) {
                pickCtrl.registerDisplayItems(displayItems);
                pickCtrl.decorateTimeline();
            }
            applyFilters();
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

                if (month === initialMonth && !monthCache[month]) {
                    timeline.innerHTML = initialHtml;
                    if (pickCtrl) {
                        pickCtrl.decorateTimeline();
                    }
                    applyFilters();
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
