/* ============================================================
   KYOTO BAMBOO — v6
   - Reveal-on-scroll
   - Mobile dropdown nav（≤960px のハンバーガー用）
   ※ ナビのリンク遷移はブラウザ標準に任せる（preventDefault禁止）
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

    // アンカー着地補正
    // 別ページから #hash 付きで遷移した際、lazy画像の読み込みで
    // ページの高さが変わりブラウザの初期スクロールがズレるため、
    // load 後に正確な位置へ瞬時に補正する（scroll-padding-top を尊重）
    if (location.hash) {
        const target = document.getElementById(location.hash.slice(1));
        if (target) {
            let userScrolled = false;
            ['wheel', 'touchmove'].forEach(function (t) {
                window.addEventListener(t, function () { userScrolled = true; }, { passive: true, once: true });
            });
            const jump = function () { target.scrollIntoView({ behavior: 'auto', block: 'start' }); };
            window.addEventListener('load', function () {
                jump();
                setTimeout(function () { if (!userScrolled) jump(); }, 250);
            });
        }
    }

    // Mobile dropdown nav
    const toggle = document.querySelector('.menu-toggle');
    const nav = document.querySelector('.mobile-nav');
    if (toggle && nav) {
        const close = function () {
            nav.classList.remove('is-open');
            toggle.setAttribute('aria-expanded', 'false');
            toggle.setAttribute('aria-label', 'メニューを開く');
        };
        toggle.addEventListener('click', function () {
            const open = nav.classList.toggle('is-open');
            toggle.setAttribute('aria-expanded', String(open));
            toggle.setAttribute('aria-label', open ? 'メニューを閉じる' : 'メニューを開く');
        });
        // リンクは通常遷移させ、メニューを畳むだけ
        nav.querySelectorAll('a').forEach(function (a) {
            a.addEventListener('click', close);
        });
        // メニュー外クリック／Escape で閉じる
        document.addEventListener('click', function (e) {
            if (!nav.classList.contains('is-open')) return;
            if (nav.contains(e.target) || toggle.contains(e.target)) return;
            close();
        });
        document.addEventListener('keydown', function (e) {
            if (e.key === 'Escape') close();
        });
    }
})();
