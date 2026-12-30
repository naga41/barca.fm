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

    function init() {
        initNavbarCollapse();
        initStickyHeader();
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }
})();
