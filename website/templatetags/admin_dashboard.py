"""Карточки разделов на главной странице админки."""
from django import template
from django.urls import reverse

from website.models import Blog, GalleryPhoto, Product, Sertificate

register = template.Library()


def _count(number, one, few, many):
    tail = number % 100
    if 11 <= tail <= 14:
        word = many
    elif number % 10 == 1:
        word = one
    elif 2 <= number % 10 <= 4:
        word = few
    else:
        word = many
    return f'{number} {word}'


@register.simple_tag(takes_context=True)
def admin_dashboard(context):
    user = context['request'].user
    cards = []

    if user.has_perm('website.change_product'):
        products = reverse('admin:website_product_changelist')
        without_specs = Product.objects.filter(description='').count()
        cards.append({
            'title': 'Товары',
            'count': _count(Product.objects.count(), 'товар', 'товара', 'товаров'),
            'text': 'Каталог на сайте: названия, цены, фото и характеристики дверей, ворот и люков.',
            'note': {
                'label': f'Без характеристик: {without_specs}',
                'url': f'{products}?specs=no',
            } if without_specs else None,
            'url': products,
            'all': 'Все товары',
            'add': {'label': 'Добавить товар', 'url': reverse('admin:website_product_add')},
        })

    if user.has_perm('website.change_sertificate'):
        cards.append({
            'title': 'Сертификаты',
            'count': _count(Sertificate.objects.count(), 'документ', 'документа', 'документов'),
            'text': 'Сертификаты, лицензии и протоколы испытаний на странице «Сертификаты».',
            'url': reverse('admin:website_sertificate_changelist'),
            'all': 'Все документы',
            'add': {'label': 'Загрузить сканы', 'url': reverse('admin:website_sertificate_upload')},
        })

    if user.has_perm('website.change_galleryphoto'):
        cards.append({
            'title': 'Фото с объектов',
            'count': f'{GalleryPhoto.objects.count()} фото',
            'text': 'Лента фотографий установленных дверей на главной и в галерее.',
            'url': reverse('admin:website_galleryphoto_changelist'),
            'all': 'Все фото',
            'add': {'label': 'Загрузить фото', 'url': reverse('admin:website_galleryphoto_upload')},
        })

    if user.has_perm('website.change_blog'):
        cards.append({
            'title': 'Кейсы и статьи',
            'count': _count(Blog.objects.count(), 'статья', 'статьи', 'статей'),
            'text': 'Рассказы о выполненных объектах и полезные статьи в разделе «Галерея».',
            'url': reverse('admin:website_blog_changelist'),
            'all': 'Все статьи',
            'add': {'label': 'Написать статью', 'url': reverse('admin:website_blog_add')},
        })

    return cards
