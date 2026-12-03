"""Характеристики товара: таблица «название — значение» вместо HTML-редактора.

В базе характеристики лежат HTML-списком, его же показывает сайт:

    <ul>
    <li><strong>Замок:</strong> противопожарный «Nemef», Нидерланды</li>
    </ul>

Здесь — разбор такого списка в строки таблицы и сборка обратно.
"""
import re
from html import escape
from html.parser import HTMLParser

from django import forms

_WRAPPERS = {'div', 'ul', 'ol'}
_INLINE = {'strong', 'b', 'span', 'em', 'i', 'sup', 'br'}
_SUPERSCRIPT = str.maketrans('0123456789', '⁰¹²³⁴⁵⁶⁷⁸⁹')
# Точку в конце последней строки убираем, но не у сокращений
_ABBREVIATIONS = ('шт.', 'т.д.', 'т.п.', 'др.', 'мм.', 'см.')


def _clean(text):
    return re.sub(r'\s+', ' ', text.replace('\xa0', ' ')).strip()


class _SpecsParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows = []
        self.ok = True
        self._row = None
        self._in_name = False
        self._in_sup = False

    def _close_row(self):
        if self._row is None:
            return
        name = _clean(''.join(self._row['name'])).rstrip(':').strip()
        value = _clean(''.join(self._row['value'])).lstrip(':').strip().rstrip(';').strip()
        if name or value:
            self.rows.append((name, value))
        self._row = None
        self._in_name = False

    def handle_starttag(self, tag, attrs):
        if tag == 'li':
            self._close_row()
            self._row = {'name': [], 'value': []}
        elif self._row is None:
            # Вне пунктов списка допускаем только обёртки
            if tag not in _WRAPPERS:
                self.ok = False
        elif tag in ('strong', 'b'):
            # Название — жирный текст в самом начале пункта
            if not self._row['name'] and not ''.join(self._row['value']).strip():
                self._in_name = True
        elif tag == 'sup':
            self._in_sup = True
        elif tag == 'br':
            self._row['value'].append(' ')
        elif tag not in _INLINE:
            self.ok = False

    def handle_endtag(self, tag):
        if tag == 'li':
            self._close_row()
        elif tag in ('strong', 'b'):
            self._in_name = False
        elif tag == 'sup':
            self._in_sup = False

    def handle_data(self, data):
        if self._row is None:
            if data.strip():
                self.ok = False
            return
        if self._in_sup:
            data = data.translate(_SUPERSCRIPT)  # м<sup>2</sup> -> м²
        self._row['name' if self._in_name else 'value'].append(data)


def parse_specs(html):
    """HTML характеристик -> [(название, значение), ...].

    Возвращает None, если это не простой список (таблица, абзацы, картинки) —
    тогда такой текст безопаснее править в обычном редакторе.
    """
    if not (html or '').strip():
        return []
    parser = _SpecsParser()
    parser.feed(html)
    parser.close()
    parser._close_row()
    if not parser.ok:
        return None
    rows = parser.rows
    if rows:
        name, value = rows[-1]
        if value.endswith('.') and not value.endswith(_ABBREVIATIONS):
            rows[-1] = (name, value[:-1].rstrip())
    return rows


def build_specs(rows):
    """[(название, значение), ...] -> HTML-список для сайта."""
    items = []
    for name, value in rows:
        name = _clean(name).rstrip(':').strip()
        value = _clean(value)
        if name and value:
            items.append(f'<li><strong>{escape(name)}:</strong> {escape(value)}</li>')
        elif name or value:
            items.append(f'<li>{escape(name or value)}</li>')
    return '<ul>\n' + '\n'.join(items) + '\n</ul>' if items else ''


class SpecsWidget(forms.Widget):
    """Поле «Характеристики» в виде таблицы со строками «название — значение»."""

    template_name = 'admin/website/specs_widget.html'

    class Media:
        js = ('js/admin-specs.js',)

    def __init__(self, sources=(), suggestions=(), source_url='', attrs=None):
        super().__init__(attrs)
        self.sources = sources          # [(id, название товара)] — откуда можно скопировать
        self.suggestions = suggestions  # названия характеристик для подсказок
        self.source_url = source_url

    def get_context(self, name, value, attrs):
        context = super().get_context(name, value, attrs)
        context.update({
            'rows': parse_specs(value) or [],
            'sources': self.sources,
            'suggestions': self.suggestions,
            'source_url': self.source_url,
        })
        return context

    def value_from_datadict(self, data, files, name):
        return build_specs(zip(data.getlist(f'{name}_name'), data.getlist(f'{name}_value')))

    def value_omitted_from_data(self, data, files, name):
        # Удалили все строки — значит, характеристики очищены, а не «поле не пришло»
        return False
