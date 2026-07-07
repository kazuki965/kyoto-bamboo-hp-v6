/* ============================================================
   KYOTO BAMBOO — v2
   - Reveal-on-scroll
   - Overlay menu toggle
   ============================================================ */
(function () {
    'use strict';

    // Reveal on scroll
    const targets = document.querySelectorAll('.reveal');
    if ('IntersectionObserver' in window && targets.length) {
        const io = new IntersectionObserver(function (entries) {
            entries.forEach(function (e) {
                if (e.isIntersecting) {
                    e.target.classList.add('is-visible');
                    io.unobserve(e.target);
                }
            });
        }, { threshold: 0.12, rootMargin: '0px 0px -80px 0px' });
        targets.forEach(function (el) { io.observe(el); });
    } else {
        targets.forEach(function (el) { el.classList.add('is-visible'); });
    }

    // Overlay menu
    const toggle = document.querySelector('.menu-toggle');
    const overlay = document.querySelector('.overlay-nav');
    if (toggle && overlay) {
        toggle.addEventListener('click', function () {
            const open = overlay.classList.toggle('is-open');
            toggle.setAttribute('aria-expanded', String(open));
            document.body.style.overflow = open ? 'hidden' : '';
        });
        overlay.querySelectorAll('a').forEach(function (a) {
            a.addEventListener('click', function () {
                overlay.classList.remove('is-open');
                toggle.setAttribute('aria-expanded', 'false');
                document.body.style.overflow = '';
            });
        });
    }
})();
