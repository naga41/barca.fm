/*!
 * Clean Blog theme scripts (dependency-free vanilla JavaScript)
 * Implements mobile navbar collapse toggle and scroll-up sticky header.
 */
(function () {
    'use strict';

    function initNavbarCollapse() {
        var toggles = document.querySelectorAll('[data-toggle="collapse"][data-target]');

        Array.prototype.forEach.call(toggles, function (toggle) {
            var selector = toggle.getAttribute('data-target');
            if (!selector) {
                return;
            }
            var target = document.querySelector(selector);
            if (!target) {
                return;
            }

            function closeMenu() {
                target.classList.remove('in');
                toggle.setAttribute('aria-expanded', 'false');
            }

            toggle.addEventListener('click', function () {
                var isOpen = target.classList.toggle('in');
                toggle.setAttribute('aria-expanded', isOpen ? 'true' : 'false');
            });

            target.addEventListener('click', function (event) {
                var el = event.target;
                if (el && el.closest && el.closest('a')) {
                    closeMenu();
                }
            });

            document.addEventListener('keydown', function (event) {
                if ((event.key === 'Escape' || event.key === 'Esc') && target.classList.contains('in')) {
                    closeMenu();
                    toggle.focus();
                }
            });
        });
    }

    function initStickyHeader() {
        var MQL = 1170;
        var navbar = document.querySelector('.navbar-custom');
        if (!navbar) {
            return;
        }

        var previousTop = 0;

        window.addEventListener('scroll', function () {
            if (window.innerWidth <= MQL) {
                return;
            }

            var currentTop = window.pageYOffset || document.documentElement.scrollTop || 0;
            var headerHeight = navbar.offsetHeight;

            if (currentTop < previousTop) {
                if (currentTop > 0 && navbar.classList.contains('is-fixed')) {
                    navbar.classList.add('is-visible');
                } else {
                    navbar.classList.remove('is-visible', 'is-fixed');
                }
            } else {
                navbar.classList.remove('is-visible');
                if (currentTop > headerHeight && !navbar.classList.contains('is-fixed')) {
                    navbar.classList.add('is-fixed');
                }
            }

            previousTop = currentTop;
        }, { passive: true });

        window.addEventListener('resize', function () {
            if (window.innerWidth <= MQL) {
                navbar.classList.remove('is-visible', 'is-fixed');
            }
        });
    }

    function copyTextFallback(text) {
        var textarea = document.createElement('textarea');
        textarea.value = text;
        textarea.setAttribute('readonly', '');
        textarea.style.position = 'fixed';
        textarea.style.left = '-9999px';
        textarea.style.top = '0';
        document.body.appendChild(textarea);
        textarea.select();
        var copied = false;
        try {
            copied = document.execCommand('copy');
        } catch (err) {
            copied = false;
        }
        document.body.removeChild(textarea);
        return copied;
    }

    function initCopyButtons() {
        var buttons = document.querySelectorAll('[data-copy-url]');
        Array.prototype.forEach.call(buttons, function (btn) {
            var resetTimer = null;
            btn.addEventListener('click', function () {
                var url = btn.getAttribute('data-copy-url');
                if (!url) {
                    return;
                }
                var label = btn.querySelector('[data-copy-label]');
                var status = btn.parentElement ? btn.parentElement.querySelector('[data-copy-status]') : null;
                var originalText = label ? label.textContent : '';

                function showFeedback(ok) {
                    var message = ok ? 'コピーしました' : 'コピーできませんでした';
                    if (label) {
                        label.textContent = message;
                    }
                    if (status) {
                        status.textContent = message;
                    }
                    btn.classList.toggle('is-copied', ok);
                    if (resetTimer) {
                        clearTimeout(resetTimer);
                    }
                    resetTimer = setTimeout(function () {
                        if (label) {
                            label.textContent = originalText || 'URLをコピー';
                        }
                        if (status) {
                            status.textContent = '';
                        }
                        btn.classList.remove('is-copied');
                    }, 2000);
                }

                if (navigator.clipboard && navigator.clipboard.writeText) {
                    navigator.clipboard.writeText(url).then(
                        function () {
                            showFeedback(true);
                        },
                        function () {
                            showFeedback(copyTextFallback(url));
                        }
                    );
                } else {
                    showFeedback(copyTextFallback(url));
                }
            });
        });
    }

    function initPullToRefresh() {
        var isStandalone = (window.navigator && window.navigator.standalone === true) ||
            (window.matchMedia && window.matchMedia('(display-mode: standalone)').matches);
        if (!isStandalone || !document.body) {
            return;
        }

        var indicator = document.createElement('div');
        indicator.className = 'barca-ptr';
        indicator.setAttribute('role', 'status');
        indicator.setAttribute('aria-live', 'polite');
        indicator.setAttribute('aria-hidden', 'true');

        var iconEl = document.createElement('span');
        iconEl.className = 'barca-ptr__icon';
        iconEl.setAttribute('aria-hidden', 'true');
        iconEl.textContent = '↓';

        var textEl = document.createElement('span');
        textEl.className = 'barca-ptr__text';
        textEl.textContent = '引っ張って更新';

        indicator.appendChild(iconEl);
        indicator.appendChild(textEl);
        document.body.insertBefore(indicator, document.body.firstChild);

        var THRESHOLD = 52;
        var MAX_PULL = 88;
        var tracking = false;
        var pulling = false;
        var refreshing = false;
        var startX = 0;
        var startY = 0;
        var pull = 0;

        function getScrollY() {
            return window.pageYOffset || document.documentElement.scrollTop || 0;
        }

        function isIgnoredTarget(target) {
            if (!target || !target.tagName) {
                return false;
            }
            var tag = target.tagName.toUpperCase();
            return tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || tag === 'OPTION';
        }

        function reset() {
            tracking = false;
            pulling = false;
            pull = 0;
            indicator.classList.remove('is-pulling', 'is-ready');
            indicator.style.transform = '';
            indicator.setAttribute('aria-hidden', 'true');
            iconEl.textContent = '↓';
            textEl.textContent = '引っ張って更新';
        }

        document.addEventListener('touchstart', function (event) {
            if (refreshing || event.touches.length !== 1) {
                return;
            }
            if (getScrollY() > 2 || isIgnoredTarget(event.target)) {
                return;
            }
            if (document.querySelector('.navbar-collapse.in')) {
                return;
            }
            startX = event.touches[0].clientX;
            startY = event.touches[0].clientY;
            tracking = true;
            pulling = false;
            pull = 0;
        }, { passive: true });

        document.addEventListener('touchmove', function (event) {
            if (!tracking || refreshing || event.touches.length !== 1) {
                return;
            }
            if (getScrollY() > 2) {
                reset();
                return;
            }
            var dx = event.touches[0].clientX - startX;
            var dy = event.touches[0].clientY - startY;

            if (dy <= 0 || Math.abs(dx) > dy) {
                if (pulling) {
                    reset();
                } else {
                    tracking = false;
                }
                return;
            }

            if (dy > 8) {
                pulling = true;
                pull = Math.min(MAX_PULL, Math.round(dy * 0.45));
                indicator.classList.add('is-pulling');
                indicator.setAttribute('aria-hidden', 'false');
                indicator.style.transform = 'translate(-50%, ' + (pull - 40) + 'px)';
                if (pull >= THRESHOLD) {
                    indicator.classList.add('is-ready');
                    iconEl.textContent = '↻';
                    textEl.textContent = '離して更新';
                } else {
                    indicator.classList.remove('is-ready');
                    iconEl.textContent = '↓';
                    textEl.textContent = '引っ張って更新';
                }
            }
        }, { passive: true });

        document.addEventListener('touchend', function () {
            if (!tracking || refreshing) {
                return;
            }
            if (pulling && pull >= THRESHOLD) {
                refreshing = true;
                tracking = false;
                pulling = false;
                indicator.classList.remove('is-ready');
                indicator.classList.add('is-pulling', 'is-refreshing');
                indicator.style.transform = 'translate(-50%, 14px)';
                indicator.setAttribute('aria-hidden', 'false');
                iconEl.textContent = '↻';
                textEl.textContent = '更新中…';
                window.setTimeout(function () {
                    window.location.reload();
                }, 120);
                return;
            }
            reset();
        }, { passive: true });

        document.addEventListener('touchcancel', function () {
            if (!refreshing) {
                reset();
            }
        }, { passive: true });
    }

    function initEmbedPlaceholders() {
        var embeds = document.querySelectorAll('[data-barca-embed]');
        Array.prototype.forEach.call(embeds, function (wrap) {
            var iframe = wrap.querySelector('iframe');
            var status = wrap.querySelector('[data-embed-status]');
            if (!iframe) {
                return;
            }
            var settled = false;
            var timer = window.setTimeout(function () {
                if (settled) {
                    return;
                }
                wrap.classList.add('is-timeout');
                if (status) {
                    status.textContent = '埋め込みプレイヤーを表示できませんでした';
                }
            }, 6000);

            iframe.addEventListener('load', function () {
                settled = true;
                window.clearTimeout(timer);
                wrap.classList.remove('is-timeout');
                wrap.classList.add('is-loaded');
            });

            iframe.addEventListener('error', function () {
                settled = true;
                window.clearTimeout(timer);
                wrap.classList.add('is-timeout');
                if (status) {
                    status.textContent = '埋め込みプレイヤーを表示できませんでした';
                }
            });
        });
    }

    function initMobileNavScrollHint() {
        var nav = document.querySelector('.barca-mobile-nav');
        var list = nav ? nav.querySelector('.barca-mobile-nav__list') : null;
        if (!nav || !list) {
            return;
        }

        function update() {
            var remaining = list.scrollWidth - list.clientWidth - list.scrollLeft;
            nav.classList.toggle('is-scrollable-right', remaining > 4);
        }

        list.addEventListener('scroll', update, { passive: true });
        window.addEventListener('resize', update);
        update();
    }

    function init() {
        initNavbarCollapse();
        initStickyHeader();
        initCopyButtons();
        initPullToRefresh();
        initEmbedPlaceholders();
        initMobileNavScrollHint();
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }
})();
