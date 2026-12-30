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

    function init() {
        initNavbarCollapse();
        initStickyHeader();
        initCopyButtons();
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }
})();
