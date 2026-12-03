/* Таблица характеристик в карточке товара: добавить, удалить, переставить строку,
   скопировать характеристики из другого товара. */
document.addEventListener('DOMContentLoaded', () => {
    'use strict';

    const grow = (area) => {
        area.style.height = 'auto';
        area.style.height = `${area.scrollHeight + 2}px`;
    };

    document.querySelectorAll('[data-specs]').forEach((root) => {
        const rows = root.querySelector('[data-specs-rows]');
        const template = root.querySelector('[data-specs-template]');
        const empty = root.querySelector('[data-specs-empty]');
        const head = root.querySelector('.af-specs__head');
        const source = root.querySelector('[data-specs-source]');

        const refresh = () => {
            const none = rows.children.length === 0;
            empty.hidden = !none;
            head.hidden = none;
        };

        const addRow = (name = '', value = '') => {
            const row = template.content.firstElementChild.cloneNode(true);
            const area = row.querySelector('textarea');
            row.querySelector('input').value = name;
            area.value = value;
            rows.append(row);
            grow(area);
            refresh();
            return row;
        };

        const copyFromSource = async () => {
            if (!source.value) {
                source.focus();
                return;
            }
            const filled = Array.from(rows.querySelectorAll('input, textarea')).some((field) => field.value.trim());
            if (filled && !window.confirm('Заменить текущие характеристики на скопированные?')) return;
            try {
                const response = await fetch(root.dataset.sourceUrl.replace('/0/', `/${source.value}/`));
                if (!response.ok) throw new Error(response.status);
                const data = await response.json();
                rows.replaceChildren();
                data.rows.forEach(([name, value]) => addRow(name, value));
                refresh();
            } catch (error) {
                window.alert('Не получилось загрузить характеристики. Обновите страницу и попробуйте ещё раз.');
            }
        };

        root.addEventListener('click', (event) => {
            const button = event.target.closest('button');
            if (!button) return;
            const row = button.closest('[data-specs-row]');
            if (button.matches('[data-specs-add]')) {
                addRow().querySelector('input').focus();
            } else if (button.matches('[data-specs-copy]')) {
                copyFromSource();
            } else if (button.matches('[data-specs-remove]')) {
                row.remove();
                refresh();
            } else if (button.matches('[data-specs-up]') && row.previousElementSibling) {
                rows.insertBefore(row, row.previousElementSibling);
                button.focus();
            } else if (button.matches('[data-specs-down]') && row.nextElementSibling) {
                rows.insertBefore(row.nextElementSibling, row);
                button.focus();
            }
        });

        root.addEventListener('input', (event) => {
            if (event.target.matches('textarea')) grow(event.target);
        });

        rows.querySelectorAll('textarea').forEach(grow);
        refresh();
    });
});
