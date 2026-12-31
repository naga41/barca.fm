/*!
 * barca.fm /stats/ interactive controls (dependency-free vanilla JavaScript)
 * Handles standings tabs, UCL expand toggle, player competition/metric switching,
 * table sorting, and on-demand multi-season archive switching.
 */
(function () {
    'use strict';

    var SVG_NS = 'http://www.w3.org/2000/svg';
    var KPI_CIRC = 113.1;

    function createEl(tag, className, text) {
        var el = document.createElement(tag);
        if (className) {
            el.className = className;
        }
        if (text !== undefined && text !== null) {
            el.textContent = String(text);
        }
        return el;
    }

    function createSvgEl(tag, attrs) {
        var el = document.createElementNS(SVG_NS, tag);
        if (attrs) {
            Object.keys(attrs).forEach(function (k) {
                el.setAttribute(k, String(attrs[k]));
            });
        }
        return el;
    }

    function clearEl(el) {
        while (el && el.firstChild) {
            el.removeChild(el.firstChild);
        }
    }

    function initStandingsTabs() {
        var buttons = document.querySelectorAll('[data-standings-tab]');
        var panels = document.querySelectorAll('[data-standings-panel]');
        if (!buttons.length || !panels.length) {
            return;
        }

        function activate(target) {
            buttons.forEach(function (btn) {
                var active = btn.getAttribute('data-standings-tab') === target;
                btn.classList.toggle('is-active', active);
                btn.setAttribute('aria-selected', active ? 'true' : 'false');
            });
            panels.forEach(function (panel) {
                var active = panel.getAttribute('data-standings-panel') === target;
                if (active) {
                    panel.removeAttribute('hidden');
                } else {
                    panel.setAttribute('hidden', 'hidden');
                }
            });
        }

        buttons.forEach(function (btn) {
            btn.addEventListener('click', function () {
                activate(btn.getAttribute('data-standings-tab'));
            });
        });
    }

    function bindUclExpand() {
        var btn = document.getElementById('barca-ucl-expand');
        var extras = document.querySelectorAll('#barca-ucl-table .barca-ucl-extra');
        if (!btn || !extras.length) {
            return;
        }
        var expanded = false;
        btn.addEventListener('click', function () {
            expanded = !expanded;
            extras.forEach(function (row) {
                row.classList.toggle('is-collapsed', !expanded);
            });
            btn.setAttribute('aria-expanded', expanded ? 'true' : 'false');
            btn.textContent = expanded ? '上位12チーム＋ボーダー表示に戻す' : '全36チームを表示';
        });
    }

    function formatSigned(n) {
        var val = Number(n || 0);
        return (val > 0 ? '+' : '') + val;
    }

    function formatNum(val, digits) {
        return Number(val || 0).toFixed(digits);
    }

    function truncateJa(str, len) {
        var s = String(str || '');
        return s.length > len ? s.slice(0, len) : s;
    }

    function createRingKpi(label, mainNodes, subText, rate, tone, ariaLabel) {
        var card = createEl('div', 'barca-stats-kpi barca-stats-kpi--' + tone + ' barca-stats-kpi--ring');
        var body = createEl('div', 'barca-stats-kpi__body');
        body.appendChild(createEl('span', 'barca-stats-kpi__label', label));
        var valEl = createEl('strong', 'barca-stats-kpi__value');
        mainNodes.forEach(function (n) { valEl.appendChild(n); });
        body.appendChild(valEl);
        body.appendChild(createEl('span', 'barca-stats-kpi__sub', subText));
        card.appendChild(body);

        var ringWrap = createEl('div', 'barca-kpi-ring');
        ringWrap.setAttribute('aria-label', ariaLabel);
        var svg = createSvgEl('svg', { viewBox: '0 0 44 44', width: '54', height: '54', 'aria-hidden': 'true' });
        svg.appendChild(createSvgEl('circle', { 'class': 'barca-ring-track', cx: '22', cy: '22', r: '18', fill: 'none', 'stroke-width': '5' }));
        var offset = (KPI_CIRC * (1 - Number(rate || 0) / 100)).toFixed(2);
        svg.appendChild(createSvgEl('circle', {
            'class': 'barca-ring-fill barca-ring-fill--' + tone,
            cx: '22', cy: '22', r: '18', fill: 'none', 'stroke-width': '5',
            'stroke-dasharray': String(KPI_CIRC), 'stroke-dashoffset': offset,
            transform: 'rotate(-90 22 22)'
        }));
        ringWrap.appendChild(svg);
        var textEl = createEl('span', 'barca-kpi-ring__text', String(Math.round(Number(rate || 0))));
        textEl.appendChild(createEl('small', '', '%'));
        ringWrap.appendChild(textEl);
        card.appendChild(ringWrap);
        return card;
    }

    function renderKpiGrid(container, data) {
        if (!container) return;
        var ov = (data.overview && data.overview.all) || {};
        clearEl(container);

        container.appendChild(createRingKpi(
            '公式戦トータル戦績',
            [
                document.createTextNode(String(ov.wins || 0)),
                createEl('small', '', '勝'),
                document.createTextNode(' ' + String(ov.draws || 0)),
                createEl('small', '', '分'),
                document.createTextNode(' ' + String(ov.losses || 0)),
                createEl('small', '', '敗')
            ],
            '全' + String(ov.played || 0) + '試合',
            ov.win_rate || 0,
            'blue',
            '勝率 ' + formatNum(ov.win_rate, 1) + '%'
        ));

        var gCard = createEl('div', 'barca-stats-kpi barca-stats-kpi--garnet');
        gCard.appendChild(createEl('span', 'barca-stats-kpi__label', '総得点 / 総失点'));
        var gVal = createEl('strong', 'barca-stats-kpi__value');
        gVal.appendChild(document.createTextNode(String(ov.goals_for || 0)));
        gVal.appendChild(createEl('small', '', '得'));
        gVal.appendChild(document.createTextNode(' ' + String(ov.goals_against || 0)));
        gVal.appendChild(createEl('small', '', '失'));
        gCard.appendChild(gVal);

        var totalBoth = Number(ov.goals_for || 0) + Number(ov.goals_against || 0);
        var gfShare = totalBoth > 0 ? Number(ov.goals_for || 0) * 100 / totalBoth : 50;
        var bal = createEl('div', 'barca-goal-balance');
        bal.setAttribute('aria-label', '得点 ' + String(ov.goals_for || 0) + ' 対 失点 ' + String(ov.goals_against || 0));
        var balF = createEl('span', 'barca-goal-balance__for');
        balF.style.width = gfShare.toFixed(1) + '%';
        var balA = createEl('span', 'barca-goal-balance__against');
        balA.style.width = (100 - gfShare).toFixed(1) + '%';
        bal.appendChild(balF);
        bal.appendChild(balA);
        gCard.appendChild(bal);
        gCard.appendChild(createEl('span', 'barca-stats-kpi__sub', '得失点 ' + formatSigned(ov.goal_diff) + ' / 平均 ' + formatNum(ov.goals_per_game, 2) + '得点'));
        container.appendChild(gCard);

        container.appendChild(createRingKpi(
            'クリーンシート',
            [
                document.createTextNode(String(ov.clean_sheets || 0)),
                createEl('small', '', '試合')
            ],
            '平均 ' + formatNum(ov.conceded_per_game, 2) + '失点',
            ov.clean_sheet_rate || 0,
            'ink',
            '完封率 ' + formatNum(ov.clean_sheet_rate, 1) + '%'
        ));

        var sCard = createEl('div', 'barca-stats-kpi barca-stats-kpi--gold');
        var isDone = data.status === 'completed';
        sCard.appendChild(createEl('span', 'barca-stats-kpi__label', isDone ? '最多差勝利 / シーズン最終' : '現在の勢い'));
        if (isDone && ov.biggest_win) {
            sCard.appendChild(createEl('strong', 'barca-stats-kpi__value', ov.biggest_win.score));
            sCard.appendChild(createEl('span', 'barca-stats-kpi__sub', 'vs ' + ov.biggest_win.opponent + ' (' + ov.biggest_win.venue + ') / ' + ov.biggest_win.date));
        } else {
            sCard.appendChild(createEl('strong', 'barca-stats-kpi__value', (ov.current_streak && ov.current_streak.label) || '-'));
            if (ov.biggest_win) {
                sCard.appendChild(createEl('span', 'barca-stats-kpi__sub', '最多差勝利 ' + ov.biggest_win.score + ' vs ' + ov.biggest_win.opponent + ' (' + ov.biggest_win.venue + ')'));
            } else {
                sCard.appendChild(createEl('span', 'barca-stats-kpi__sub', '直近無敗 ' + String(ov.unbeaten_streak || 0) + '試合'));
            }
        }
        container.appendChild(sCard);
    }

    function renderFormPanel(container, data) {
        if (!container) return;
        var form = (data.overview && data.overview.recent_form) || [];
        if (!form.length) {
            container.setAttribute('hidden', 'hidden');
            return;
        }
        container.removeAttribute('hidden');
        clearEl(container);

        var head = createEl('div', 'barca-stats-panel__head');
        head.appendChild(createEl('h3', 'barca-stats-panel__title', (data.status === 'completed' ? 'シーズン終盤' : '直近') + form.length + '試合フォーム'));
        head.appendChild(createEl('span', 'barca-stats-panel__note', '左（古）→ 右（最新）'));
        container.appendChild(head);

        var strip = createEl('div', 'barca-form-strip');
        strip.setAttribute('role', 'list');
        strip.setAttribute('aria-label', '試合結果フォーム');
        form.forEach(function (m) {
            var resCls = m.result === 'W' ? 'win' : (m.result === 'D' ? 'draw' : 'loss');
            var chip = createEl('div', 'barca-form-chip barca-form-chip--' + resCls);
            chip.setAttribute('role', 'listitem');
            chip.setAttribute('title', (m.date || '') + ' ' + (m.competition_ja || '') + ' vs ' + (m.opponent || '') + ' (' + (m.venue || '') + ') ' + (m.score || ''));
            chip.appendChild(createEl('span', 'barca-form-chip__res', m.result));
            chip.appendChild(createEl('span', 'barca-form-chip__score', m.score));
            chip.appendChild(createEl('span', 'barca-form-chip__opp', truncateJa(m.opponent, 6)));
            strip.appendChild(chip);
        });
        container.appendChild(strip);
    }

    function renderCompPanel(container, data) {
        if (!container) return;
        var byComp = (data.overview && data.overview.by_competition) || {};
        var home = (data.overview && data.overview.home) || {};
        var away = (data.overview && data.overview.away) || {};
        clearEl(container);

        var head = createEl('div', 'barca-stats-panel__head');
        head.appendChild(createEl('h3', 'barca-stats-panel__title', '大会別成績・ホーム／アウェイ'));
        container.appendChild(head);

        var wrap = createEl('div', 'barca-table-wrap');
        var table = createEl('table', 'barca-table barca-table--compact');
        var thead = createEl('thead');
        var hrow = createEl('tr');
        ['大会', '試', '勝-分-敗', '得-失', '状況'].forEach(function (label, idx) {
            hrow.appendChild(createEl('th', idx > 0 ? 'barca-num' : '', label));
        });
        thead.appendChild(hrow);
        table.appendChild(thead);

        var tbody = createEl('tbody');
        ['laliga', 'ucl', 'copa', 'supercopa'].forEach(function (ck) {
            var c = byComp[ck];
            if (!c) return;
            var tr = createEl('tr');
            var tdL = createEl('td', 'barca-col-nowrap');
            tdL.appendChild(createEl('strong', '', c.label));
            tr.appendChild(tdL);
            tr.appendChild(createEl('td', 'barca-num', c.played));
            tr.appendChild(createEl('td', 'barca-num', c.wins + '-' + c.draws + '-' + c.losses));
            tr.appendChild(createEl('td', 'barca-num', c.goals_for + '-' + c.goals_against));
            var tdSt = createEl('td', 'barca-num barca-col-nowrap');
            if (c.rank) {
                tdSt.appendChild(createEl('span', 'barca-rank-mini', c.rank + '位 / ' + c.points + 'pt'));
            } else if (c.stage) {
                tdSt.appendChild(createEl('span', 'barca-sub-text', c.stage));
            } else {
                tdSt.appendChild(createEl('span', 'barca-sub-text', '—'));
            }
            tr.appendChild(tdSt);
            tbody.appendChild(tr);
        });
        table.appendChild(tbody);
        wrap.appendChild(table);
        container.appendChild(wrap);

        var split = createEl('div', 'barca-venue-split');
        [
            { label: 'HOME', st: home, tone: 'blue' },
            { label: 'AWAY', st: away, tone: 'garnet' }
        ].forEach(function (v) {
            var row = createEl('div', 'barca-venue-split__row');
            var meta = createEl('div', 'barca-venue-split__meta');
            meta.appendChild(createEl('span', 'barca-venue-split__label', v.label));
            meta.appendChild(createEl('span', 'barca-venue-split__nums', (v.st.wins || 0) + '勝' + (v.st.draws || 0) + '分' + (v.st.losses || 0) + '敗（' + (v.st.goals_for || 0) + '得 / ' + (v.st.goals_against || 0) + '失）'));
            meta.appendChild(createEl('strong', 'barca-venue-split__pct', formatNum(v.st.win_rate, 1) + '%'));
            row.appendChild(meta);
            var track = createEl('div', 'barca-bar-track');
            var fill = createEl('div', 'barca-bar-fill barca-bar-fill--' + v.tone);
            fill.style.width = Number(v.st.win_rate || 0).toFixed(1) + '%';
            track.appendChild(fill);
            row.appendChild(track);
            split.appendChild(row);
        });
        container.appendChild(split);
    }

    function renderTimingPanel(container, data) {
        if (!container) return;
        var timing = data.scoring_timing || [];
        clearEl(container);

        var head = createEl('div', 'barca-stats-panel__head');
        head.appendChild(createEl('h3', 'barca-stats-panel__title', '時間帯別 得失点（公式戦）'));
        var legend = createEl('span', 'barca-stats-legend');
        var l1 = createEl('span', 'barca-legend-item');
        l1.appendChild(createEl('i', 'barca-legend-dot barca-legend-dot--blue'));
        l1.appendChild(document.createTextNode('得点'));
        var l2 = createEl('span', 'barca-legend-item');
        l2.appendChild(createEl('i', 'barca-legend-dot barca-legend-dot--garnet'));
        l2.appendChild(document.createTextNode('失点'));
        legend.appendChild(l1);
        legend.appendChild(l2);
        head.appendChild(legend);
        container.appendChild(head);

        var maxV = 1;
        timing.forEach(function (b) {
            if ((b.goals_for || 0) > maxV) maxV = b.goals_for;
            if ((b.goals_against || 0) > maxV) maxV = b.goals_against;
        });

        var chart = createEl('div', 'barca-col-chart');
        chart.setAttribute('role', 'img');
        chart.setAttribute('aria-label', '時間帯別 得失点チャート');
        var plot = createEl('div', 'barca-col-chart__plot');

        timing.forEach(function (b, idx) {
            if (idx === 3) {
                var ht = createEl('div', 'barca-col-chart__ht');
                ht.setAttribute('aria-hidden', 'true');
                ht.appendChild(createEl('span', '', 'HT'));
                plot.appendChild(ht);
            }
            var grp = createEl('div', 'barca-col-group');
            var pair = createEl('div', 'barca-col-pair');

            var sFor = createEl('div', 'barca-col-bar-slot');
            sFor.appendChild(createEl('span', 'barca-col-val barca-col-val--for', b.goals_for || 0));
            var bFor = createEl('div', 'barca-col-bar barca-col-bar--for');
            bFor.style.height = (((b.goals_for || 0) * 100) / maxV).toFixed(1) + '%';
            sFor.appendChild(bFor);

            var sAg = createEl('div', 'barca-col-bar-slot');
            sAg.appendChild(createEl('span', 'barca-col-val barca-col-val--against', b.goals_against || 0));
            var bAg = createEl('div', 'barca-col-bar barca-col-bar--against');
            bAg.style.height = (((b.goals_against || 0) * 100) / maxV).toFixed(1) + '%';
            sAg.appendChild(bAg);

            pair.appendChild(sFor);
            pair.appendChild(sAg);
            grp.appendChild(pair);
            grp.appendChild(createEl('span', 'barca-col-label', b.bucket || ''));
            plot.appendChild(grp);
        });
        chart.appendChild(plot);
        container.appendChild(chart);
        container.appendChild(createEl('p', 'barca-stats-panel__foot', "※ 前半アディショナルタイムは 31-45+'、後半アディショナルタイムは 76-90+' に集計しています。"));
    }

    function renderStandingsPane(container, tableData, compKey) {
        if (!container) return;
        clearEl(container);
        var rows = (tableData && tableData.rows) || [];

        if (tableData && tableData.gap_label) {
            var sum = createEl('p', 'barca-standings-summary');
            sum.appendChild(createEl('strong', '', 'FCバルセロナ ' + tableData.barca_rank + '位（勝ち点 ' + tableData.barca_points + '）'));
            sum.appendChild(createEl('span', 'barca-standings-gap', tableData.gap_label));
            if (compKey === 'ucl' && tableData.top8_cutoff_points !== null && tableData.top8_cutoff_points !== undefined) {
                sum.appendChild(createEl('span', 'barca-sub-text', '（8位ライン: ' + tableData.top8_cutoff_points + 'pt / 24位ライン: ' + tableData.top24_cutoff_points + 'pt）'));
            }
            container.appendChild(sum);
        }

        var wrap = createEl('div', 'barca-table-wrap');
        var table = createEl('table', 'barca-table barca-table--standings');
        if (compKey === 'ucl') {
            table.id = 'barca-ucl-table';
        }
        var thead = createEl('thead');
        var hrow = createEl('tr');
        [
            { label: '#', cls: 'barca-col-rank' },
            { label: 'チーム', cls: '' },
            { label: '試', cls: 'barca-num' },
            { label: '勝-分-敗', cls: 'barca-num' },
            { label: '得点/失点', cls: 'barca-num barca-hide-xs' },
            { label: '得失', cls: 'barca-num' },
            { label: '勝点', cls: 'barca-num' }
        ].forEach(function (col) {
            hrow.appendChild(createEl('th', col.cls, col.label));
        });
        thead.appendChild(hrow);
        table.appendChild(thead);

        var tbody = createEl('tbody');
        rows.forEach(function (row) {
            var cls = 'barca-zone--' + (row.zone || 'none');
            if (row.is_barca) cls += ' is-barca';
            if (compKey === 'ucl' && row.rank > 12 && row.rank !== 24 && row.rank !== 25 && !row.is_barca) {
                cls += ' barca-ucl-extra is-collapsed';
            }
            var tr = createEl('tr', cls);
            tr.appendChild(createEl('td', 'barca-col-rank', row.rank));
            tr.appendChild(createEl('td', 'barca-col-team', row.team_ja || row.team_en));
            tr.appendChild(createEl('td', 'barca-num', row.played));
            tr.appendChild(createEl('td', 'barca-num barca-col-nowrap', row.wins + '-' + row.draws + '-' + row.losses));
            tr.appendChild(createEl('td', 'barca-num barca-hide-xs', row.gf + '/' + row.ga));
            tr.appendChild(createEl('td', 'barca-num', formatSigned(row.gd)));
            tr.appendChild(createEl('td', 'barca-num barca-col-pts', row.points));
            tbody.appendChild(tr);
        });
        table.appendChild(tbody);
        wrap.appendChild(table);
        container.appendChild(wrap);

        if (compKey === 'ucl' && rows.length > 14) {
            var tWrap = createEl('div', 'barca-ucl-toggle-wrap');
            var expandBtn = createEl('button', 'barca-btn-subtle', '全' + rows.length + 'チームを表示');
            expandBtn.type = 'button';
            expandBtn.id = 'barca-ucl-expand';
            expandBtn.setAttribute('aria-expanded', 'false');
            tWrap.appendChild(expandBtn);
            container.appendChild(tWrap);
            bindUclExpand();
        }

        var legend = createEl('div', 'barca-zone-legend');
        var legendItems = compKey === 'laliga'
            ? [
                ['cl', 'CL出場圏 (1〜4位)'],
                ['el', 'EL圏 (5位)'],
                ['conf', 'ECL圏 (6位)'],
                ['rel', '降格圏 (18〜20位)']
            ]
            : [
                ['r16', 'ラウンド16直行 (1〜8位)'],
                ['po_seeded', 'POシード (9〜16位)'],
                ['po_unseeded', 'PO非シード (17〜24位)'],
                ['elim', '敗退圏 (25〜36位)']
            ];
        legendItems.forEach(function (pair) {
            var item = createEl('span', 'barca-zone-legend__item');
            item.appendChild(createEl('i', 'barca-zone-swatch barca-zone-swatch--' + pair[0]));
            item.appendChild(document.createTextNode(pair[1]));
            legend.appendChild(item);
        });
        container.appendChild(legend);
    }

    function renderDiscipline(container, data) {
        if (!container) return;
        clearEl(container);
        var dw = data.discipline_watch || {};
        var ll = dw.laliga_risk || [];
        var ucl = dw.ucl_risk || [];
        if (!ll.length && !ucl.length) {
            return;
        }
        var box = createEl('div', 'barca-callout barca-discipline-box');
        box.setAttribute('aria-label', '累積警告・出場停止リーチ');
        box.appendChild(createEl('h3', 'barca-callout__title', '累積警告・出場停止リーチ注意'));
        var groups = createEl('div', 'barca-discipline-groups');

        [
            { label: 'ラ・リーガ（5枚で出場停止）', items: ll },
            { label: 'UEFA CL（3枚で出場停止）', items: ucl }
        ].forEach(function (g) {
            if (!g.items.length) return;
            var grp = createEl('div', 'barca-discipline-group');
            grp.appendChild(createEl('span', 'barca-discipline-comp', g.label));
            var chips = createEl('div', 'barca-discipline-chips');
            g.items.forEach(function (item) {
                var chip = createEl('span', 'barca-discipline-chip barca-discipline-chip--' + item.level);
                chip.appendChild(createEl('strong', '', '#' + item.number + ' ' + item.name_ja));
                chip.appendChild(createEl('span', 'barca-yc-count', '黄' + item.yellow_cards));
                chip.appendChild(createEl('span', 'barca-discipline-note', item.label));
                chips.appendChild(chip);
            });
            grp.appendChild(chips);
            groups.appendChild(grp);
        });
        box.appendChild(groups);
        container.appendChild(box);
    }

    function initPlayerBoard() {
        var dataEl = document.getElementById('barca-stats-data');
        var boardEl = document.getElementById('barca-player-board');
        if (!dataEl || !boardEl) {
            return null;
        }

        var payload;
        try {
            payload = JSON.parse(dataEl.textContent || '{}');
        } catch (err) {
            return null;
        }
        var players = Array.isArray(payload.players) ? payload.players : [];
        var maxMinutesByComp = payload.max_minutes_by_comp || {};

        var compButtons = document.querySelectorAll('[data-player-comp]');
        var metricButtons = document.querySelectorAll('[data-player-metric]');

        var state = {
            comp: 'all',
            metric: 'ga',
            sortKey: 'minutes',
            sortDir: 'desc'
        };

        function getStats(player, comp) {
            return (player.stats && player.stats[comp]) || {
                apps: 0, starts: 0, sub_ins: 0, minutes: 0,
                goals: 0, assists: 0, ga: 0, goals_per_90: 0,
                yellow_cards: 0, red_cards: 0, shots: 0, shots_on_target: 0
            };
        }

        function appendPlayerNameLine(container, p) {
            var nameLine = createEl('div', 'barca-leader-name-line');
            if (p.number !== null && p.number !== undefined) {
                nameLine.appendChild(createEl('span', 'barca-shirt-num', '#' + p.number));
            }
            nameLine.appendChild(createEl('span', 'barca-leader-name', p.name_ja || p.name_en));
            if (p.la_masia) {
                nameLine.appendChild(createEl('span', 'barca-lm-tag', 'LM'));
            }
            if (p.position_group) {
                nameLine.appendChild(createEl('span', 'barca-pos-mini', p.position_group));
            }
            container.appendChild(nameLine);
        }

        function renderEmpty(message) {
            clearEl(boardEl);
            boardEl.appendChild(createEl('p', 'barca-empty-text', message));
        }

        function renderGaBoard() {
            var items = players.map(function (p) {
                return { p: p, s: getStats(p, state.comp) };
            }).filter(function (x) {
                return x.s.ga > 0;
            }).sort(function (a, b) {
                if (b.s.ga !== a.s.ga) return b.s.ga - a.s.ga;
                if (b.s.goals !== a.s.goals) return b.s.goals - a.s.goals;
                return (a.s.minutes || 0) - (b.s.minutes || 0);
            }).slice(0, 14);

            if (!items.length) {
                renderEmpty('この大会の得点・アシスト記録はまだありません。');
                return;
            }

            var maxVal = items[0].s.ga || 1;
            var list = createEl('div', 'barca-leader-list');
            items.forEach(function (item, idx) {
                var row = createEl('div', 'barca-leader-row');
                row.appendChild(createEl('span', 'barca-leader-rank', idx + 1));

                var info = createEl('div', 'barca-leader-info');
                appendPlayerNameLine(info, item.p);
                var wrap = createEl('div', 'barca-leader-bar-wrap');
                var gBar = createEl('div', 'barca-leader-bar barca-leader-bar--goals');
                gBar.style.width = ((item.s.goals * 100) / maxVal).toFixed(1) + '%';
                var aBar = createEl('div', 'barca-leader-bar barca-leader-bar--assists');
                aBar.style.width = ((item.s.assists * 100) / maxVal).toFixed(1) + '%';
                wrap.appendChild(gBar);
                wrap.appendChild(aBar);
                info.appendChild(wrap);
                row.appendChild(info);

                var metrics = createEl('div', 'barca-leader-metrics');
                var main = createEl('strong', 'barca-leader-main', item.s.ga + ' ');
                main.appendChild(createEl('small', '', 'G+A'));
                metrics.appendChild(main);
                metrics.appendChild(createEl('span', 'barca-leader-sub', item.s.goals + 'G / ' + item.s.assists + 'A（' + item.s.apps + '試）'));
                row.appendChild(metrics);
                list.appendChild(row);
            });

            var legend = createEl('div', 'barca-leader-legend');
            var gItem = createEl('span', 'barca-legend-item');
            gItem.appendChild(createEl('i', 'barca-legend-dot barca-legend-dot--blue'));
            gItem.appendChild(document.createTextNode('ゴール'));
            var aItem = createEl('span', 'barca-legend-item');
            aItem.appendChild(createEl('i', 'barca-legend-dot barca-legend-dot--gold'));
            aItem.appendChild(document.createTextNode('アシスト'));
            legend.appendChild(gItem);
            legend.appendChild(aItem);

            clearEl(boardEl);
            boardEl.appendChild(legend);
            boardEl.appendChild(list);
        }

        function renderMinutesBoard() {
            var compMax = maxMinutesByComp[state.comp] || 0;
            var items = players.map(function (p) {
                return { p: p, s: getStats(p, state.comp) };
            }).filter(function (x) {
                return x.s.minutes > 0;
            }).sort(function (a, b) {
                if (b.s.minutes !== a.s.minutes) return b.s.minutes - a.s.minutes;
                return b.s.starts - a.s.starts;
            }).slice(0, 15);

            if (!items.length) {
                renderEmpty('この大会の出場記録はまだありません。');
                return;
            }

            var barBase = compMax > 0 ? compMax : (items[0].s.minutes || 1);
            var list = createEl('div', 'barca-leader-list');
            items.forEach(function (item, idx) {
                var row = createEl('div', 'barca-leader-row');
                row.appendChild(createEl('span', 'barca-leader-rank', idx + 1));

                var info = createEl('div', 'barca-leader-info');
                appendPlayerNameLine(info, item.p);
                var wrap = createEl('div', 'barca-leader-bar-wrap');
                var bar = createEl('div', 'barca-leader-bar barca-leader-bar--minutes');
                var pct = Math.min(100, (item.s.minutes * 100) / barBase);
                bar.style.width = pct.toFixed(1) + '%';
                wrap.appendChild(bar);
                info.appendChild(wrap);
                row.appendChild(info);

                var shareText = compMax > 0 ? Math.round((item.s.minutes * 100) / compMax) + '%稼働' : '';
                var metrics = createEl('div', 'barca-leader-metrics');
                metrics.appendChild(createEl('strong', 'barca-leader-main', item.s.minutes + "'"));
                metrics.appendChild(createEl('span', 'barca-leader-sub', '先発' + item.s.starts + ' / 途中' + item.s.sub_ins + (shareText ? '・' + shareText : '')));
                row.appendChild(metrics);
                list.appendChild(row);
            });

            clearEl(boardEl);
            boardEl.appendChild(list);
        }

        function renderCardsBoard() {
            var items = players.map(function (p) {
                return { p: p, s: getStats(p, state.comp) };
            }).filter(function (x) {
                return x.s.yellow_cards > 0 || x.s.red_cards > 0;
            }).sort(function (a, b) {
                if (b.s.red_cards !== a.s.red_cards) return b.s.red_cards - a.s.red_cards;
                if (b.s.yellow_cards !== a.s.yellow_cards) return b.s.yellow_cards - a.s.yellow_cards;
                return b.s.apps - a.s.apps;
            });

            if (!items.length) {
                renderEmpty('この大会の警告・退場記録はありません。');
                return;
            }

            var wrap = createEl('div', 'barca-table-wrap');
            var table = createEl('table', 'barca-table barca-table--compact');
            var thead = createEl('thead');
            var hrow = createEl('tr');
            ['選手', 'POS', '試合', 'イエロー', 'レッド'].forEach(function (label, idx) {
                hrow.appendChild(createEl('th', idx >= 2 ? 'barca-num' : '', label));
            });
            thead.appendChild(hrow);
            table.appendChild(thead);

            var tbody = createEl('tbody');
            items.forEach(function (item) {
                var tr = createEl('tr');
                var tdName = createEl('td', 'barca-col-nowrap');
                if (item.p.number !== null && item.p.number !== undefined) {
                    tdName.appendChild(createEl('span', 'barca-shirt-num', '#' + item.p.number));
                    tdName.appendChild(document.createTextNode(' '));
                }
                tdName.appendChild(document.createTextNode(item.p.name_ja || item.p.name_en));
                tr.appendChild(tdName);
                tr.appendChild(createEl('td', '', item.p.position_group || ''));
                tr.appendChild(createEl('td', 'barca-num', item.s.apps));
                var tdYc = createEl('td', 'barca-num');
                if (item.s.yellow_cards > 0) {
                    tdYc.appendChild(createEl('span', 'barca-card-pill barca-card-pill--yellow', item.s.yellow_cards));
                } else {
                    tdYc.textContent = '0';
                }
                tr.appendChild(tdYc);
                var tdRc = createEl('td', 'barca-num');
                if (item.s.red_cards > 0) {
                    tdRc.appendChild(createEl('span', 'barca-card-pill barca-card-pill--red', item.s.red_cards));
                } else {
                    tdRc.textContent = '0';
                }
                tr.appendChild(tdRc);
                tbody.appendChild(tr);
            });
            table.appendChild(tbody);
            wrap.appendChild(table);

            clearEl(boardEl);
            boardEl.appendChild(wrap);
        }

        function renderFullTable() {
            var cols = [
                { key: 'number', label: '#', num: true },
                { key: 'name', label: '選手', num: false },
                { key: 'apps', label: '試', num: true },
                { key: 'starts', label: '先', num: true, hideXs: true },
                { key: 'minutes', label: '分', num: true },
                { key: 'goals', label: 'G', num: true },
                { key: 'assists', label: 'A', num: true },
                { key: 'ga', label: 'G+A', num: true },
                { key: 'goals_per_90', label: 'G/90', num: true, hideXs: true },
                { key: 'yellow_cards', label: '黄', num: true, hideXs: true },
                { key: 'red_cards', label: '赤', num: true, hideXs: true }
            ];

            var rows = players.map(function (p) {
                var s = getStats(p, state.comp);
                return { p: p, s: s };
            }).filter(function (x) {
                return state.comp === 'all' ? (!x.p.is_reserve || x.s.apps > 0) : x.s.apps > 0;
            });

            if (!rows.length) {
                renderEmpty('この大会の出場選手データはまだありません。');
                return;
            }

            rows.sort(function (a, b) {
                var va, vb;
                if (state.sortKey === 'number') {
                    va = a.p.number || 99;
                    vb = b.p.number || 99;
                } else if (state.sortKey === 'name') {
                    va = a.p.name_ja || '';
                    vb = b.p.name_ja || '';
                    return state.sortDir === 'asc' ? va.localeCompare(vb, 'ja') : vb.localeCompare(va, 'ja');
                } else {
                    va = a.s[state.sortKey] || 0;
                    vb = b.s[state.sortKey] || 0;
                }
                if (va === vb) {
                    return (b.s.minutes || 0) - (a.s.minutes || 0);
                }
                return state.sortDir === 'asc' ? va - vb : vb - va;
            });

            var wrap = createEl('div', 'barca-table-wrap');
            var table = createEl('table', 'barca-table barca-table--sortable');
            var thead = createEl('thead');
            var hrow = createEl('tr');

            cols.forEach(function (col) {
                var thClasses = [];
                if (col.num) thClasses.push('barca-num');
                if (col.hideXs) thClasses.push('barca-hide-xs');
                var th = createEl('th', thClasses.join(' '));
                var btn = createEl('button', 'barca-sort-btn' + (state.sortKey === col.key ? ' is-sorted' : ''), col.label);
                btn.type = 'button';
                if (state.sortKey === col.key) {
                    btn.appendChild(createEl('span', 'barca-sort-arrow', state.sortDir === 'asc' ? ' ▲' : ' ▼'));
                }
                btn.addEventListener('click', function () {
                    if (state.sortKey === col.key) {
                        state.sortDir = state.sortDir === 'desc' ? 'asc' : 'desc';
                    } else {
                        state.sortKey = col.key;
                        state.sortDir = (col.key === 'number' || col.key === 'name') ? 'asc' : 'desc';
                    }
                    renderFullTable();
                });
                th.appendChild(btn);
                hrow.appendChild(th);
            });
            thead.appendChild(hrow);
            table.appendChild(thead);

            var tbody = createEl('tbody');
            rows.forEach(function (x) {
                var tr = createEl('tr');
                tr.appendChild(createEl('td', 'barca-num barca-shirt-num', x.p.number !== null && x.p.number !== undefined ? x.p.number : '-'));
                var tdName = createEl('td', 'barca-col-nowrap');
                tdName.appendChild(document.createTextNode(x.p.name_ja || x.p.name_en));
                if (x.p.la_masia) {
                    tdName.appendChild(document.createTextNode(' '));
                    tdName.appendChild(createEl('span', 'barca-lm-tag', 'LM'));
                }
                tr.appendChild(tdName);
                tr.appendChild(createEl('td', 'barca-num', x.s.apps));
                tr.appendChild(createEl('td', 'barca-num barca-hide-xs', x.s.starts));
                tr.appendChild(createEl('td', 'barca-num', x.s.minutes + "'"));
                tr.appendChild(createEl('td', 'barca-num', x.s.goals));
                tr.appendChild(createEl('td', 'barca-num', x.s.assists));
                tr.appendChild(createEl('td', 'barca-num barca-col-pts', x.s.ga));
                tr.appendChild(createEl('td', 'barca-num barca-hide-xs', (x.s.goals_per_90 || 0).toFixed(2)));
                tr.appendChild(createEl('td', 'barca-num barca-hide-xs', x.s.yellow_cards));
                tr.appendChild(createEl('td', 'barca-num barca-hide-xs', x.s.red_cards));
                tbody.appendChild(tr);
            });
            table.appendChild(tbody);
            wrap.appendChild(table);

            clearEl(boardEl);
            boardEl.appendChild(wrap);
        }

        function render() {
            if (state.metric === 'ga') {
                renderGaBoard();
            } else if (state.metric === 'minutes') {
                renderMinutesBoard();
            } else if (state.metric === 'cards') {
                renderCardsBoard();
            } else {
                renderFullTable();
            }
        }

        compButtons.forEach(function (btn) {
            btn.addEventListener('click', function () {
                state.comp = btn.getAttribute('data-player-comp') || 'all';
                compButtons.forEach(function (b) {
                    var active = b === btn;
                    b.classList.toggle('is-active', active);
                    b.setAttribute('aria-pressed', active ? 'true' : 'false');
                });
                render();
            });
        });

        metricButtons.forEach(function (btn) {
            btn.addEventListener('click', function () {
                state.metric = btn.getAttribute('data-player-metric') || 'ga';
                metricButtons.forEach(function (b) {
                    var active = b === btn;
                    b.classList.toggle('is-active', active);
                    b.setAttribute('aria-selected', active ? 'true' : 'false');
                });
                render();
            });
        });

        render();

        return {
            setData: function (newPlayers, newMaxMinutes) {
                players = Array.isArray(newPlayers) ? newPlayers : [];
                maxMinutesByComp = newMaxMinutes || {};
                render();
            },
            initialPlayers: players.slice(),
            initialMaxMinutes: maxMinutesByComp
        };
    }

    function initSeasonSwitcher(playerCtrl) {
        var selectEl = document.getElementById('barca-stats-season');
        if (!selectEl) {
            return;
        }
        var baseUrl = selectEl.getAttribute('data-stats-base') || '/data/stats/';
        var currentSeason = selectEl.getAttribute('data-current-season') || selectEl.value;
        var bannerEl = document.getElementById('barca-season-banner');
        var bannerTextEl = document.getElementById('barca-season-banner-text');
        var resetBtn = document.getElementById('barca-season-reset');
        var overviewPill = document.getElementById('barca-overview-season-pill');

        var kpiGrid = document.getElementById('barca-kpi-grid');
        var formPanel = document.getElementById('barca-form-panel');
        var compPanel = document.getElementById('barca-comp-panel');
        var timingPanel = document.getElementById('barca-timing-panel');
        var llPane = document.getElementById('barca-standings-laliga');
        var uclPane = document.getElementById('barca-standings-ucl');
        var discWrap = document.getElementById('barca-discipline-wrap');

        // Snapshot initial server-rendered DOM nodes safely for zero-latency return
        var cache = {};
        var initialHtml = {
            kpi: kpiGrid ? kpiGrid.innerHTML : '',
            form: formPanel ? formPanel.innerHTML : '',
            comp: compPanel ? compPanel.innerHTML : '',
            timing: timingPanel ? timingPanel.innerHTML : '',
            ll: llPane ? llPane.innerHTML : '',
            ucl: uclPane ? uclPane.innerHTML : '',
            disc: discWrap ? discWrap.innerHTML : '',
            pill: overviewPill ? overviewPill.textContent : ''
        };

        function restoreInitial() {
            if (kpiGrid) kpiGrid.innerHTML = initialHtml.kpi;
            if (formPanel) { formPanel.innerHTML = initialHtml.form; formPanel.removeAttribute('hidden'); }
            if (compPanel) compPanel.innerHTML = initialHtml.comp;
            if (timingPanel) timingPanel.innerHTML = initialHtml.timing;
            if (llPane) llPane.innerHTML = initialHtml.ll;
            if (uclPane) { uclPane.innerHTML = initialHtml.ucl; bindUclExpand(); }
            if (discWrap) discWrap.innerHTML = initialHtml.disc;
            if (overviewPill) overviewPill.textContent = initialHtml.pill;
            if (playerCtrl) {
                playerCtrl.setData(playerCtrl.initialPlayers, playerCtrl.initialMaxMinutes);
            }
            if (bannerEl) bannerEl.setAttribute('hidden', 'hidden');
        }

        function applySeasonData(data) {
            var isDone = data.status === 'completed';
            if (overviewPill) {
                overviewPill.textContent = data.season + ' シーズン' + (isDone ? '（確定）' : '（進行中）');
            }
            renderKpiGrid(kpiGrid, data);
            renderFormPanel(formPanel, data);
            renderCompPanel(compPanel, data);
            renderTimingPanel(timingPanel, data);
            renderStandingsPane(llPane, data.standings && data.standings.laliga, 'laliga');
            renderStandingsPane(uclPane, data.standings && data.standings.ucl, 'ucl');
            renderDiscipline(discWrap, data);
            if (playerCtrl) {
                playerCtrl.setData(data.players || [], data.max_minutes_by_comp || {});
            }
            if (bannerEl && bannerTextEl) {
                if (data.season !== currentSeason) {
                    bannerTextEl.textContent = data.season + ' シーズン（確定アーカイブ・' + ((data.overview && data.overview.all && data.overview.all.played) || 0) + '試合）を表示中';
                    bannerEl.removeAttribute('hidden');
                } else {
                    bannerEl.setAttribute('hidden', 'hidden');
                }
            }
        }

        function loadSeason(season, scrollToOverview) {
            if (!season) return;
            selectEl.value = season;
            if (season === currentSeason) {
                restoreInitial();
                if (scrollToOverview) {
                    var ov = document.getElementById('overview');
                    if (ov && ov.scrollIntoView) ov.scrollIntoView({ behavior: 'smooth' });
                }
                return;
            }
            if (cache[season]) {
                applySeasonData(cache[season]);
                if (scrollToOverview) {
                    var ovC = document.getElementById('overview');
                    if (ovC && ovC.scrollIntoView) ovC.scrollIntoView({ behavior: 'smooth' });
                }
                return;
            }
            if (bannerEl && bannerTextEl) {
                bannerTextEl.textContent = season + ' シーズンのアーカイブを読み込み中…';
                bannerEl.removeAttribute('hidden');
            }
            fetch(baseUrl + encodeURIComponent(season) + '.json')
                .then(function (resp) {
                    if (!resp.ok) throw new Error('HTTP ' + resp.status);
                    return resp.json();
                })
                .then(function (data) {
                    cache[season] = data;
                    applySeasonData(data);
                    if (scrollToOverview) {
                        var ovN = document.getElementById('overview');
                        if (ovN && ovN.scrollIntoView) ovN.scrollIntoView({ behavior: 'smooth' });
                    }
                })
                .catch(function () {
                    if (bannerEl && bannerTextEl) {
                        bannerTextEl.textContent = season + ' シーズンの読み込みに失敗しました。';
                        bannerEl.removeAttribute('hidden');
                    }
                });
        }

        selectEl.addEventListener('change', function () {
            loadSeason(selectEl.value, false);
        });

        if (resetBtn) {
            resetBtn.addEventListener('click', function () {
                loadSeason(currentSeason, false);
            });
        }

        document.querySelectorAll('[data-jump-season]').forEach(function (btn) {
            btn.addEventListener('click', function () {
                loadSeason(btn.getAttribute('data-jump-season'), true);
            });
        });
    }

    function boot() {
        initStandingsTabs();
        bindUclExpand();
        var playerCtrl = initPlayerBoard();
        initSeasonSwitcher(playerCtrl);
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', boot);
    } else {
        boot();
    }
})();
