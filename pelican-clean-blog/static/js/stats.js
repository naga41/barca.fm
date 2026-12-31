/*!
 * barca.fm /stats/ interactive controls (dependency-free vanilla JavaScript)
 * Handles standings tabs, UCL expand toggle, player competition/metric switching, and table sorting.
 */
(function () {
    'use strict';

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

    function initUclExpand() {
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

    function initPlayerBoard() {
        var dataEl = document.getElementById('barca-stats-data');
        var boardEl = document.getElementById('barca-player-board');
        if (!dataEl || !boardEl) {
            return;
        }

        var payload;
        try {
            payload = JSON.parse(dataEl.textContent || '{}');
        } catch (err) {
            return;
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
            boardEl.innerHTML = '';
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

            boardEl.innerHTML = '';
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
                var main = createEl('strong', 'barca-leader-main', item.s.minutes + "'");
                metrics.appendChild(main);
                metrics.appendChild(createEl('span', 'barca-leader-sub', '先発' + item.s.starts + ' / 途中' + item.s.sub_ins + (shareText ? '・' + shareText : '')));
                row.appendChild(metrics);
                list.appendChild(row);
            });

            boardEl.innerHTML = '';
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
                tdName.appendChild(createEl('span', 'barca-shirt-num', '#' + item.p.number));
                tdName.appendChild(document.createTextNode(' ' + (item.p.name_ja || item.p.name_en)));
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

            boardEl.innerHTML = '';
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
                tr.appendChild(createEl('td', 'barca-num barca-shirt-num', x.p.number));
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

            boardEl.innerHTML = '';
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

        // Initial enhance (adds legend on G+A view)
        render();
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', function () {
            initStandingsTabs();
            initUclExpand();
            initPlayerBoard();
        });
    } else {
        initStandingsTabs();
        initUclExpand();
        initPlayerBoard();
    }
})();
