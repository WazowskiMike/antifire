/* Противопожарные двери — поведение страниц. Без зависимостей. */
(function () {
    'use strict';

    const $ = (selector, root = document) => root.querySelector(selector);
    const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));

    // Клик с Ctrl, Cmd или Shift — человек открывает ссылку в новой вкладке, не мешаем
    const plainClick = (event) => event.button === 0 && !event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey;

    /* --- Диалоги: закрытие по кнопке и по клику на фон -------------------- */

    $$('dialog').forEach((dialog) => {
        dialog.addEventListener('click', (event) => {
            if (event.target === dialog || event.target.closest('[data-dialog-close]')) {
                dialog.close();
            }
        });
    });

    /* --- Мобильное меню ---------------------------------------------------- */

    const menu = $('#menu');
    const menuOpen = $('[data-menu-open]');
    if (menu && menuOpen) {
        menuOpen.addEventListener('click', () => menu.showModal());
        $$('a', menu).forEach((link) => link.addEventListener('click', () => menu.close()));
    }

    /* --- Конструктор двери на первом экране ------------------------------- */

    const stage = $('[data-door]');
    if (stage) {
        const plate = $('[data-door-plate]', stage);
        const note = $('[data-ei-note]', stage);
        const ralName = $('[data-ral-name]', stage);

        const press = (buttons, active) => {
            buttons.forEach((button) => button.setAttribute('aria-pressed', String(button === active)));
        };

        const eiButtons = $$('[data-ei]', stage);
        eiButtons.forEach((button) => {
            button.addEventListener('click', () => {
                press(eiButtons, button);
                plate.textContent = `EI ${button.dataset.ei}`;
                note.textContent = `EI ${button.dataset.ei}: дверь сдерживает огонь и жар ${button.dataset.ei} минут.`;
            });
        });

        const swatches = $$('[data-ral]', stage);
        swatches.forEach((button) => {
            button.addEventListener('click', () => {
                press(swatches, button);
                stage.style.setProperty('--door', button.dataset.color);
                stage.style.setProperty('--door-hw', button.dataset.hw);
                ralName.textContent = `RAL ${button.dataset.ral}, ${button.dataset.name}`;
            });
        });
    }

    /* --- Каталог: фильтр по категории и «Показать ещё» -------------------- */

    const catalog = $('[data-catalog]');
    if (catalog) {
        const STEP = 8;
        const cards = $$('.product', catalog);
        const chips = $$('[data-filter]', catalog);
        const more = $('[data-catalog-more]', catalog);
        const count = $('[data-catalog-count]', catalog);
        const sectionLink = $('[data-catalog-link]', catalog);
        let category = catalog.dataset.default || '';
        let limit = STEP;

        const models = (n) => {
            const tail = n % 100;
            if (tail >= 11 && tail <= 14) return `${n} моделей`;
            if (n % 10 === 1) return `${n} модель`;
            if (n % 10 >= 2 && n % 10 <= 4) return `${n} модели`;
            return `${n} моделей`;
        };

        const render = () => {
            const matching = cards.filter((card) => !category || card.dataset.category === category);
            cards.forEach((card) => { card.hidden = true; });
            matching.slice(0, limit).forEach((card) => { card.hidden = false; });
            chips.forEach((chip) => chip.setAttribute('aria-pressed', String(chip.dataset.filter === category)));
            count.textContent = models(matching.length);
            const active = chips.find((chip) => chip.dataset.filter === category);
            if (sectionLink && active) {
                // У каждой категории есть своя страница со всеми моделями
                sectionLink.href = active.href;
                sectionLink.textContent = category ? `Раздел «${active.textContent.trim()}» целиком` : 'Все разделы каталога';
            }
            const left = matching.length - limit;
            more.hidden = left <= 0;
            if (left > 0) more.textContent = `Показать ещё ${Math.min(STEP, left)}`;
        };

        const select = (next) => {
            category = next;
            limit = STEP;
            render();
        };

        // Чипы — ссылки на страницы категорий; здесь они фильтруют каталог без перехода
        chips.forEach((chip) => {
            chip.addEventListener('click', (event) => {
                if (!plainClick(event)) return;
                event.preventDefault();
                select(chip.dataset.filter);
            });
            chip.addEventListener('keydown', (event) => {
                if (event.key !== ' ') return;
                event.preventDefault();
                select(chip.dataset.filter);
            });
        });

        more.addEventListener('click', () => {
            limit += STEP;
            render();
        });

        // Старые ссылки вида /?category=fire_gates#catalog
        const fromUrl = new URLSearchParams(location.search).get('category');
        if (fromUrl && chips.some((chip) => chip.dataset.filter === fromUrl)) {
            category = fromUrl;
        }
        render();
    }

    /* --- Страница категории: выбранный раздел виден в ряду чипов ---------- */

    const currentChip = $('.chips [aria-current="page"]');
    if (currentChip) {
        const row = currentChip.parentElement;
        row.scrollLeft = currentChip.offsetLeft - row.offsetLeft - 16;
    }

    /* --- Окно товара ------------------------------------------------------- */

    const productDialog = $('#product-dialog');
    if (productDialog) {
        const parts = {
            photo: $('[data-pd-photo]', productDialog),
            category: $('[data-pd-category]', productDialog),
            title: $('[data-pd-title]', productDialog),
            rating: $('[data-pd-rating]', productDialog),
            price: $('[data-pd-price]', productDialog),
            specs: $('[data-pd-specs]', productDialog),
            order: $('[data-pd-order]', productDialog),
            link: $('[data-pd-link]', productDialog),
        };
        const cache = new Map();

        const fill = (product) => {
            parts.photo.src = product.photo;
            parts.photo.alt = product.title;
            parts.category.textContent = product.category;
            parts.title.textContent = product.title;
            parts.rating.textContent = product.rating;
            parts.rating.hidden = !product.rating;
            parts.price.textContent = `от ${product.price} ${product.price_unit}`;
            // Описание — HTML из админки (TinyMCE), его пишет только владелец сайта
            parts.specs.innerHTML = product.description;
            parts.specs.parentElement.hidden = !parts.specs.textContent.trim();
            parts.order.dataset.order = product.title;
            parts.link.href = product.url;
        };

        document.addEventListener('click', async (event) => {
            const trigger = event.target.closest('[data-product]');
            if (!trigger || !plainClick(event)) return;
            // Карточка — ссылка на страницу товара; окно открываем поверх, без перехода
            event.preventDefault();
            const id = trigger.dataset.product;
            try {
                if (!cache.has(id)) {
                    const response = await fetch(`/product/${id}/`);
                    if (!response.ok) throw new Error(response.status);
                    cache.set(id, await response.json());
                }
                fill(cache.get(id));
                productDialog.showModal();
                productDialog.scrollTop = 0;
            } catch (error) {
                // Окно не удалось загрузить — открываем страницу товара
                if (trigger.href) location.href = trigger.href;
                else orderProduct(trigger.dataset.title || '');
            }
        });
    }

    /* --- «Заказать»: переносим название товара в форму заявки ------------- */

    function orderProduct(title) {
        const form = $('[data-lead-form]');
        const lead = $('#lead');
        if (form) {
            $('[data-lead-product]', form).value = title;
            const productNote = $('[data-lead-product-note]', form);
            productNote.textContent = title ? `Вы выбрали: ${title}` : '';
            productNote.hidden = !title;
        }
        if (productDialog && productDialog.open) productDialog.close();
        if (lead) {
            lead.scrollIntoView();
            const first = $('input[name="name"]', lead);
            if (first) first.focus({ preventScroll: true });
        }
    }

    document.addEventListener('click', (event) => {
        const trigger = event.target.closest('[data-order]');
        if (!trigger) return;
        event.preventDefault();
        orderProduct(trigger.dataset.order);
    });

    /* --- Форма заявки: отправка без перезагрузки -------------------------- */

    $$('[data-lead-form]').forEach((form) => {
        const error = $('[data-lead-error]', form);
        const done = $('[data-lead-done]', form.parentElement);
        const submit = $('button[type="submit"]', form);

        form.addEventListener('submit', async (event) => {
            event.preventDefault();
            error.hidden = true;
            submit.disabled = true;
            submit.textContent = 'Отправляем…';
            try {
                const response = await fetch(location.pathname, {
                    method: 'POST',
                    body: new FormData(form),
                    headers: { 'X-Requested-With': 'fetch' },
                });
                if (!response.ok) throw new Error(response.status);
                form.hidden = true;
                done.hidden = false;
                if (typeof window.ym === 'function') window.ym(99642567, 'reachGoal', 'lead');
            } catch (failure) {
                error.hidden = false;
                submit.disabled = false;
                submit.textContent = 'Отправить заявку';
            }
        });
    });

    /* --- Сертификаты: фильтр по типу документа ---------------------------- */

    const docs = $('[data-docs]');
    if (docs) {
        const items = $$('.doc', docs);
        const chips = $$('[data-doc-filter]');
        chips.forEach((chip) => {
            chip.addEventListener('click', () => {
                const category = chip.dataset.docFilter;
                chips.forEach((other) => other.setAttribute('aria-pressed', String(other === chip)));
                items.forEach((item) => {
                    item.hidden = Boolean(category) && item.dataset.category !== category;
                });
            });
        });
    }

    /* --- Просмотр фото ----------------------------------------------------- */

    const lightbox = $('#lightbox');
    if (lightbox) {
        const image = $('[data-lightbox-img]', lightbox);
        const caption = $('[data-lightbox-caption]', lightbox);
        const prev = $('[data-lightbox-prev]', lightbox);
        const next = $('[data-lightbox-next]', lightbox);
        let group = [];
        let index = 0;

        const show = (position) => {
            index = (position + group.length) % group.length;
            const link = group[index];
            image.src = link.href;
            image.alt = link.dataset.caption || '';
            caption.textContent = link.dataset.caption || '';
            prev.hidden = next.hidden = group.length < 2;
        };

        document.addEventListener('click', (event) => {
            const link = event.target.closest('a[data-lightbox]');
            if (!link) return;
            event.preventDefault();
            // Листаем только видимые фото той же группы (с учётом фильтра)
            group = $$(`a[data-lightbox="${link.dataset.lightbox}"]`).filter((item) => !item.hidden);
            show(group.indexOf(link));
            lightbox.showModal();
        });

        prev.addEventListener('click', () => show(index - 1));
        next.addEventListener('click', () => show(index + 1));
        lightbox.addEventListener('keydown', (event) => {
            if (event.key === 'ArrowLeft') show(index - 1);
            if (event.key === 'ArrowRight') show(index + 1);
        });
    }
})();
