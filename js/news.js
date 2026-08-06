(function () {
    'use strict';

    const DATA_URL = 'data/news.json';
    const SAMPLE_LABEL = 'サンプル記事';
    const mounts = {
        carousel: document.querySelector('[data-news-carousel]'),
        featured: document.querySelector('[data-news-featured]'),
        list: document.querySelector('[data-news-list]'),
        detail: document.querySelector('[data-news-detail]')
    };

    if (!Object.values(mounts).some(Boolean)) return;

    function element(tag, className, text) {
        const node = document.createElement(tag);
        if (className) node.className = className;
        if (text !== undefined) node.textContent = text;
        return node;
    }

    function articleUrl(article) {
        return 'activity-detail.html?id=' + encodeURIComponent(article.id);
    }

    function displayDate(value) {
        return String(value).replace(/-/g, '.');
    }

    function sampleBadge() {
        return element('span', 'news-sample-badge', SAMPLE_LABEL);
    }

    function credit(image) {
        const caption = element('figcaption', 'news-photo-credit');
        caption.append('Photo by ');
        const photographer = element('a', '', image.photographer);
        photographer.href = image.profileUrl;
        photographer.target = '_blank';
        photographer.rel = 'noopener noreferrer';
        caption.append(photographer, ' on ');
        const source = element('a', '', 'Unsplash');
        source.href = image.photoUrl;
        source.target = '_blank';
        source.rel = 'noopener noreferrer';
        caption.append(source);
        return caption;
    }

    function articleImage(article) {
        const image = element('img');
        image.src = article.image.src;
        image.alt = article.image.alt;
        image.width = article.image.width;
        image.height = article.image.height;
        image.loading = 'lazy';
        image.decoding = 'async';
        return image;
    }

    function newsCard(article, index, total, isSlide) {
        const card = element('article', 'card-news news-card');
        if (isSlide) {
            card.setAttribute('role', 'group');
            card.setAttribute('aria-roledescription', 'slide');
            card.setAttribute('aria-label', (index + 1) + ' / ' + total);
        }

        const figure = element('figure', 'news-card__figure');
        const imageLink = element('a', 'card-news__figure news-card__image-link');
        imageLink.href = articleUrl(article);
        imageLink.setAttribute('aria-label', SAMPLE_LABEL + '：' + article.title + 'の詳細を読む');
        imageLink.append(articleImage(article));
        figure.append(imageLink, credit(article.image));

        const contentLink = element('a', 'news-card__content-link');
        contentLink.href = articleUrl(article);
        const meta = element('div', 'news-card__meta');
        meta.append(sampleBadge(), element('span', 'news-card__date', displayDate(article.date)));
        contentLink.append(
            meta,
            element('p', 'card-news__cat', article.category),
            element('h3', 'card-news__title', article.title),
            element('p', 'card-news__body', article.summary)
        );
        card.append(figure, contentLink);
        return card;
    }

    function renderCarousel(articles) {
        const root = mounts.carousel;
        root.replaceChildren();
        root.classList.add('news-carousel');
        root.setAttribute('role', 'region');
        root.setAttribute('aria-roledescription', 'carousel');
        root.setAttribute('aria-label', '最新のお知らせ（全件サンプル記事）');

        const viewport = element('div', 'scroll-rail news-carousel__viewport');
        viewport.id = 'news-carousel-track';
        viewport.tabIndex = 0;
        viewport.setAttribute('aria-label', 'サンプル記事カルーセル。左右矢印キーでも移動できます');
        const track = element('div', 'scroll-rail__inner news-carousel__track');
        articles.forEach(function (article, index) {
            track.append(newsCard(article, index, articles.length, true));
        });
        viewport.append(track);

        const status = element('p', 'news-sr-only');
        status.setAttribute('aria-live', 'polite');
        root.append(viewport, status);

        const cards = Array.from(track.children);
        const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
        let current = 0;

        function goTo(index, announce) {
            current = (index + cards.length) % cards.length;
            const left = cards[current].offsetLeft - track.offsetLeft;
            viewport.scrollTo({ left: left, behavior: reduceMotion ? 'auto' : 'smooth' });
            if (announce) status.textContent = (current + 1) + '件目、' + articles[current].title;
        }

        viewport.addEventListener('keydown', function (event) {
            if (event.key === 'ArrowLeft') {
                event.preventDefault();
                goTo(current - 1, true);
            } else if (event.key === 'ArrowRight') {
                event.preventDefault();
                goTo(current + 1, true);
            }
        });
    }

    function renderFeatured(articles) {
        const featured = articles.filter(function (article) { return article.featured; }).slice(0, 3);
        const grid = element('div', 'news-feature-grid');
        featured.forEach(function (article, index) {
            grid.append(newsCard(article, index, featured.length, false));
        });
        mounts.featured.replaceChildren(grid);
    }

    function renderList(articles) {
        const list = element('div', 'news-preview news-list');
        articles.forEach(function (article) {
            const link = element('a', 'news-preview__item news-list__item');
            link.href = articleUrl(article);
            link.setAttribute('aria-label', SAMPLE_LABEL + '：' + article.title + 'の詳細を読む');
            const content = element('span', 'news-list__content');
            content.append(sampleBadge(), element('span', 'news-preview__title news-list__title', article.title));
            link.append(
                element('span', 'news-preview__date', displayDate(article.date) + ' ／ ' + article.category),
                content,
                element('span', 'news-preview__arrow', '→')
            );
            link.lastElementChild.setAttribute('aria-hidden', 'true');
            list.append(link);
        });
        mounts.list.replaceChildren(list);
    }

    function renderDetail(articles) {
        const id = new URLSearchParams(window.location.search).get('id');
        const article = articles.find(function (item) { return item.id === id; });
        if (!article) {
            const message = element('div', 'news-error');
            message.append(element('p', '', '指定されたサンプル記事が見つかりません。'));
            const back = element('a', 'more-link', '活動・お知らせへ戻る');
            back.href = 'activity.html';
            message.append(back);
            mounts.detail.replaceChildren(message);
            return;
        }

        document.title = article.title + '（サンプル記事） ／ KYOTO BAMBOO';
        const detail = element('article', 'news-detail');
        const meta = element('div', 'news-detail__meta');
        meta.append(
            sampleBadge(),
            element('time', 'news-detail__date', displayDate(article.date)),
            element('span', 'news-detail__category', article.category)
        );
        meta.children[1].dateTime = article.date;
        const figure = element('figure', 'news-detail__figure');
        figure.append(articleImage(article), credit(article.image));
        const body = element('div', 'news-detail__body');
        article.body.forEach(function (paragraph) { body.append(element('p', '', paragraph)); });
        const backWrap = element('p', 'news-detail__back');
        const back = element('a', 'more-link', '← 活動・お知らせへ戻る');
        back.href = 'activity.html';
        backWrap.append(back);
        detail.append(
            meta,
            element('h1', 'news-detail__title', article.title),
            figure,
            element('p', 'news-detail__summary', article.summary),
            body,
            backWrap
        );
        mounts.detail.replaceChildren(detail);
    }

    function renderError() {
        Object.values(mounts).filter(Boolean).forEach(function (mount) {
            mount.replaceChildren(element('p', 'news-error', 'サンプル記事を読み込めませんでした。時間をおいて再度お試しください。'));
        });
    }

    fetch(DATA_URL, { credentials: 'same-origin' })
        .then(function (response) {
            if (!response.ok) throw new Error('News data request failed: ' + response.status);
            return response.json();
        })
        .then(function (data) {
            const articles = Array.isArray(data.articles) ? data.articles.slice() : [];
            if (articles.length !== 5 || articles.some(function (item) { return item.isSample !== true; })) {
                throw new Error('News data must contain five sample articles');
            }
            articles.sort(function (a, b) { return b.date.localeCompare(a.date); });
            if (mounts.carousel) renderCarousel(articles);
            if (mounts.featured) renderFeatured(articles);
            if (mounts.list) renderList(articles);
            if (mounts.detail) renderDetail(articles);
        })
        .catch(function (error) {
            console.error(error);
            renderError();
        });
})();
