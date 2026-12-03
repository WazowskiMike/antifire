"""Контакты и общие факты о компании — одно место для всех шаблонов.

Поменяли телефон, почту или срок гарантии — правим только здесь.
"""

import json

SITE = {
    'name': 'Противопожарные двери',
    'domain': 'противопожарные-двери-мск.рф',
    # Основной адрес сайта — для canonical, sitemap.xml и превью в мессенджерах
    'url': 'https://xn-----6kchclfddsizzgkcanepig0af8u.xn--p1ai',
    # Меняем при каждой правке site.css / site.js, чтобы браузеры не держали старую копию
    'static_version': '4',
    'phones': [
        {'display': '+7 (968) 792-22-61', 'tel': '+79687922261'},
        {'display': '+7 (495) 226-28-02', 'tel': '+74952262802'},
    ],
    'email': 'ustanovkadverei.msk@yandex.ru',
    'whatsapp': 'https://wa.me/79687922261',
    'telegram': 'https://t.me/+79687922261',
    'hours': 'Без выходных, 9:00–21:00',
    'hours_short': '9:00–21:00',
    'warranty': '2 года',
    'warranty_install': '1 год',
}


def ld_json(data):
    """Словарь -> строка для <script type="application/ld+json">."""
    return json.dumps(data, ensure_ascii=False).replace('</', '<\\/')


ORGANIZATION_LD = ld_json({
    '@context': 'https://schema.org',
    '@type': 'Organization',
    'name': SITE['name'],
    'url': SITE['url'] + '/',
    'logo': SITE['url'] + '/static/img/logo-square.png',
    'email': SITE['email'],
    'telephone': [phone['tel'] for phone in SITE['phones']],
    'areaServed': 'RU',
    'contactPoint': [
        {
            '@type': 'ContactPoint',
            'telephone': phone['tel'],
            'contactType': 'sales',
            'areaServed': 'RU',
            'availableLanguage': 'Russian',
            'hoursAvailable': {
                '@type': 'OpeningHoursSpecification',
                'dayOfWeek': ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'],
                'opens': '09:00',
                'closes': '21:00',
            },
        }
        for phone in SITE['phones']
    ],
})


def site(request):
    return {
        'site': SITE,
        'organization_ld': ORGANIZATION_LD,
        'canonical_url': SITE['url'] + request.path,
    }
