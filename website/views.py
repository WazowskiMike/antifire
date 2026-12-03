from django.shortcuts import get_object_or_404, redirect, render
from .models import Blog
from .models import Gallery, Sertificate, Product
from django.http import Http404, HttpResponse, JsonResponse
from django.urls import reverse
from django.utils.html import escape, strip_tags
from django.utils.text import Truncator
from .context_processors import SITE, ld_json
import json
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

SMTP_SERVER = 'mail.nes-agency.ru'
SMTP_PORT = 465
SMTP_USER = 'antifire@nes-agency.ru'
SMTP_PASSWORD = 'AntiFire'

# Настройки письма
from_email = SMTP_USER
to_email = 'ustanovkadverei.msk@yandex.ru'


# Порядок и короткие описания категорий каталога на главной
CATALOG_CATEGORIES = [
    ('fire_doors', 'Однопольные, полуторные и двупольные, глухие и с остеклением. Пределы огнестойкости EI 30, EI 60 и EI 90.'),
    ('fire_gates', 'Распашные и секционные, с калиткой и без неё.'),
    ('fire_hatches', 'Для шахт, чердаков и технических ниш. В грунте или с порошковой окраской.'),
    ('aluminum_structures', 'Двери, окна и перегородки из алюминиевого профиля с огнестойким стеклом.'),
    ('hidden_doors', 'Со скрытыми петлями — под отделку заподлицо со стеной.'),
    ('ultra_clear_structures', 'Двери с остеклением больше 25 % площади: EIW 60 и EIWS 60.'),
    ('technical_products', 'Технические двери: с вентиляционными решётками и остеклением.'),
]


# Что добавить к вводному тексту на странице категории
CATEGORY_INTRO = {
    'fire_doors': 'Изготавливаем по вашим размерам за 24 часа на производстве в Москве.',
}

PRICE_NOTE = 'Цены указаны «от» — итог зависит от размера проёма, остекления и фурнитуры. Точную сумму назовём после бесплатного замера.'


def plural(number, one, few, many):
    """1 модель, 3 модели, 46 моделей."""
    tail = number % 100
    if 11 <= tail <= 14:
        return many
    tail = number % 10
    if tail == 1:
        return one
    if 2 <= tail <= 4:
        return few
    return many


def catalog_categories(products):
    """Категории с количеством моделей, минимальной ценой и фото для главной."""
    labels = dict(Product.CATEGORY_CHOICES)
    grouped = {}
    for product in products:
        grouped.setdefault(product.category, []).append(product)

    categories = []
    for key, note in CATALOG_CATEGORIES:
        items = grouped.get(key)
        if not items:
            continue
        cheapest = min(items, key=lambda product: product.price)
        categories.append({
            'key': key,
            'label': labels[key],
            'note': note,
            'count': len(items),
            'count_word': plural(len(items), 'модель', 'модели', 'моделей'),
            'min_price': cheapest.price_display,
            'unit': cheapest.price_unit,
            'photo': items[0].photo,
        })
    return categories


def send_lead(request):
    """Отправляет заявку с формы на почту менеджеру. True — письмо ушло."""
    name = request.POST.get('name', '').strip()
    telephone = request.POST.get('phone', '').strip()
    product = request.POST.get('product', '').strip()
    if not telephone:
        return False

    subject = "Новый клиент"
    body = f"Новый клиент!\n\nИмя: {name}\nТелефон: {telephone}"
    if product:
        body += f"\nИнтересует: {product}"
    referer = request.META.get('HTTP_REFERER')
    if referer:
        body += f"\nСтраница: {referer}"

    try:
        server = smtplib.SMTP_SSL(SMTP_SERVER, SMTP_PORT, timeout=15)
        server.login(SMTP_USER, SMTP_PASSWORD)
        message = MIMEMultipart()
        message['From'] = from_email
        message['To'] = to_email
        message['Subject'] = subject
        message.attach(MIMEText(body, 'plain'))
        server.sendmail(from_email, to_email, message.as_string())
        server.quit()
    except Exception as e:
        print(f"Ошибка отправки почты: {e}")
        return False
    return True


def breadcrumbs_ld(crumbs):
    """Микроразметка «хлебных крошек»: [(название, адрес), ...] без главной."""
    items = [('Главная', '/')] + list(crumbs)
    return ld_json({
        '@context': 'https://schema.org',
        '@type': 'BreadcrumbList',
        'itemListElement': [
            {'@type': 'ListItem', 'position': position, 'name': name, 'item': SITE['url'] + path}
            for position, (name, path) in enumerate(items, start=1)
        ],
    })


def render_page(request, template, context=None, crumbs=None):
    """Рендерит страницу и, если пришла форма, отправляет заявку."""
    context = dict(context or {})
    if crumbs:
        context['breadcrumbs_ld'] = breadcrumbs_ld(crumbs)
    if request.method == "POST":
        sent = send_lead(request)
        if request.headers.get('X-Requested-With') == 'fetch':
            return JsonResponse({'ok': sent}, status=200 if sent else 502)
        context['lead_status'] = 'sent' if sent else 'error'
    return render(request, template, context)


def filter_sertificates(request):
    category = request.GET.get('category', None)
    if category:
        sertificates = Sertificate.objects.filter(category=category)
    else:
        sertificates = Sertificate.objects.all()

    sertificates_data = [
        {
            'photo': sert.photo.url,
            'title': sert.title,
        }
        for sert in sertificates
    ]
    return JsonResponse({'sertificates': sertificates_data})

def filter_products(request):
    category = request.GET.get('category', None)
    if category:
        products = Product.objects.filter(category=category)
    else:
        products = Product.objects.all()

    products_data = [
        {
            'id': product.id,
            'title': product.title,
            'price': product.price,
            'price_unit': product.price_unit,
            'description': escape(product.description),  # Экранирование HTML
            'photo': product.photo.url
        }
        for product in products
    ]

    return JsonResponse({'products': products_data}, safe=False)


def product_detail(request, pk):
    """Данные одного товара для окна «Подробнее»."""
    product = get_object_or_404(Product, pk=pk)
    return JsonResponse({
        'id': product.id,
        'title': product.title,
        'price': product.price_display,
        'price_unit': product.price_unit,
        'rating': product.rating,
        'category': product.get_category_display(),
        'photo': product.photo.url,
        'description': product.description,
        'url': product.get_absolute_url(),
    })


def robots_txt(request):
    lines = [
        'User-agent: *',
        'Disallow: /admin/',
        'Disallow: /product/',
        'Disallow: /filter-products/',
        'Disallow: /filter-sertificates/',
        # Яндекс: ссылки вида /?category=fire_gates — та же главная страница
        'Clean-param: category /',
        '',
        f"Sitemap: {SITE['url']}/sitemap.xml",
        '',
    ]
    return HttpResponse('\n'.join(lines), content_type='text/plain; charset=utf-8')


def sitemap_xml(request):
    pages = [(reverse(name), None) for name in ('index', 'catalog', 'delivery', 'galery', 'sertificates', 'contacts')]
    products = list(Product.objects.defer('description'))
    pages += [
        (reverse('catalog_category', args=[category['key']]), None)
        for category in catalog_categories(products)
    ]
    pages += [(product.get_absolute_url(), None) for product in products]
    pages += [
        (reverse('galery_detail', args=[blog.slug]), blog.updated_at.date().isoformat())
        for blog in Blog.objects.order_by('-created_at')
    ]
    rows = []
    for path, lastmod in pages:
        row = f"  <url><loc>{escape(SITE['url'] + path)}</loc>"
        if lastmod:
            row += f"<lastmod>{lastmod}</lastmod>"
        rows.append(row + "</url>")
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + '\n'.join(rows)
        + '\n</urlset>\n'
    )
    return HttpResponse(xml, content_type='application/xml; charset=utf-8')


# Вопросы и ответы на главной: из одного списка строятся и блок на странице,
# и микроразметка FAQPage для поисковиков.
def faq_items():
    certificates_url = reverse('sertificates')
    return [
        ('За сколько вы изготовите дверь?',
         'Дверь по вашим размерам — за 24 часа. Часть моделей есть в наличии. Срок по воротам, '
         'алюминиевым и остеклённым конструкциям назовём после замера.'),
        ('Можно заказать нестандартный размер?',
         'Да. Делаем двери под ваш проём: узкие, широкие, полуторные и двупольные. Замерщик приезжает '
         'бесплатно и снимает точные размеры.'),
        ('Чем EI 30 отличается от EI 60?',
         'Числом минут, которые дверь сдерживает огонь и жар: 30 или 60. Требуемый предел зависит от '
         'назначения помещения — он указан в проекте здания или в предписании пожарного надзора. '
         'Если документов под рукой нет, подскажем по телефону.'),
        ('Какие документы я получу?',
         'Сертификат соответствия требованиям пожарной безопасности на изделие. Монтаж выполняем по '
         'лицензии. Все сертификаты, протоколы испытаний и лицензию можно посмотреть на странице '
         f'<a class="text-link" href="{certificates_url}">«Сертификаты»</a>.'),
        ('В какой цвет можно покрасить дверь?',
         'Дверь можно взять в грунте под окраску или с порошковой окраской по каталогу RAL. В каталоге '
         'есть модели в RAL 7035, 7040, 9016, 8017, 5005, 3000 и других цветах — нужный оттенок '
         'уточните у менеджера.'),
        ('Вы доставляете в другие регионы?',
         'Да, по всей России, включая удалённые районы. Срок — от 2 до 7 рабочих дней в зависимости '
         'от региона. По Московской области доставка бесплатная.'),
        ('Как узнать точную цену?',
         'В каталоге цены указаны «от». Итог зависит от размера проёма, предела огнестойкости, '
         'остекления и фурнитуры. Точную сумму называем после бесплатного замера.'),
    ]


def faq_ld(items):
    return ld_json({
        '@context': 'https://schema.org',
        '@type': 'FAQPage',
        'mainEntity': [
            {
                '@type': 'Question',
                'name': question,
                'acceptedAnswer': {'@type': 'Answer', 'text': strip_tags(answer)},
            }
            for question, answer in items
        ],
    })


CATALOG_DEFAULT_CATEGORY = 'fire_doors'
CATALOG_PAGE_SIZE = 8  # столько же карточек показывает site.js за один шаг


def index(request):
    products = list(Product.objects.defer('description'))
    # Первые карточки категории по умолчанию видны сразу, остальные открывает site.js
    shown = 0
    for product in products:
        is_initial = product.category == CATALOG_DEFAULT_CATEGORY and shown < CATALOG_PAGE_SIZE
        product.is_hidden = not is_initial
        shown += is_initial
    certificates = Sertificate.objects.all()
    gallery = Gallery.objects.first()
    faq = faq_items()
    context = {
        'products': products,
        'default_category': CATALOG_DEFAULT_CATEGORY,
        'categories': catalog_categories(products),
        'certificates': certificates[:6],
        'certificates_total': certificates.count(),
        'gallery_photos': gallery.photos.all() if gallery else [],
        'blogs': Blog.objects.order_by('-created_at')[:2],
        'faq': faq,
        'faq_ld': faq_ld(faq),
    }
    return render_page(request, "index.html", context)

def catalog(request):
    """Все разделы каталога."""
    categories = catalog_categories(Product.objects.defer('description'))
    total = sum(category['count'] for category in categories)
    context = {
        'categories': categories,
        'total': total,
        'total_word': plural(total, 'модель', 'модели', 'моделей'),
        'price_note': PRICE_NOTE,
    }
    return render_page(request, 'catalog.html', context, crumbs=[('Каталог', reverse('catalog'))])


def catalog_category(request, category):
    """Страница одной категории: все её товары."""
    products = list(Product.objects.defer('description'))
    categories = catalog_categories(products)
    current = next((item for item in categories if item['key'] == category), None)
    if current is None:
        # В категории пока нет ни одного товара
        raise Http404
    price = f"от {current['min_price']} {current['unit']}"
    intro = ' '.join(filter(None, [current['note'], CATEGORY_INTRO.get(category), PRICE_NOTE]))
    context = {
        'category': current,
        'categories': categories,
        'products': [product for product in products if product.category == category],
        'price': price,
        'intro': intro,
        'page_title': f"{current['label']} в Москве — цены {price}",
        'page_description': (
            f"{current['label']} от производителя в Москве: {current['count']} {current['count_word']} в каталоге, "
            f"цены {price}. {current['note']} Бесплатный замер, доставка и монтаж."
        ),
    }
    crumbs = [('Каталог', reverse('catalog')), (current['label'], request.path)]
    return render_page(request, 'catalog_category.html', context, crumbs=crumbs)


def product_ld(product, description):
    """Микроразметка товара с ценой — для сниппетов в поиске."""
    url = SITE['url'] + product.get_absolute_url()
    offer = {
        '@type': 'Offer',
        'url': url,
        'price': product.price,
        'priceCurrency': 'RUB',
        'itemCondition': 'https://schema.org/NewCondition',
        'seller': {'@type': 'Organization', 'name': SITE['name'], 'url': SITE['url'] + '/'},
    }
    if product.price_unit != '₽':
        # Цена за квадратный метр, а не за изделие
        offer['priceSpecification'] = {
            '@type': 'UnitPriceSpecification',
            'price': product.price,
            'priceCurrency': 'RUB',
            'unitCode': 'MTK',
            'unitText': 'м²',
        }
    data = {
        '@context': 'https://schema.org',
        '@type': 'Product',
        'name': product.title,
        'description': description,
        'image': SITE['url'] + product.photo.url,
        'category': product.get_category_display(),
        'url': url,
        'offers': offer,
    }
    if product.rating:
        data['additionalProperty'] = {
            '@type': 'PropertyValue',
            'name': 'Предел огнестойкости',
            'value': product.rating,
        }
    return ld_json(data)


RELATED_PRODUCTS = 4


def catalog_product(request, category, pk, slug=None):
    """Страница товара. Ищем по номеру: категория и название в адресе — для людей и поисковиков."""
    product = get_object_or_404(Product, pk=pk)
    url = product.get_absolute_url()
    if request.path != url:
        # Поменяли название или категорию — ведём на актуальный адрес
        return redirect(url, permanent=True)

    label = product.get_category_display()
    category_url = reverse('catalog_category', args=[product.category])
    price = f"от {product.price_display} {product.price_unit}"
    description = f"{product.title} — цена {price}."
    if product.rating:
        description += f" Предел огнестойкости {product.rating}."
    description += f" {label}: производство в Москве, бесплатный замер, доставка и монтаж."

    # Соседние модели той же категории — следующие по порядку, по кругу
    siblings = list(Product.objects.filter(category=product.category).defer('description'))
    position = next(index for index, item in enumerate(siblings) if item.pk == product.pk)
    related = (siblings[position + 1:] + siblings[:position])[:RELATED_PRODUCTS]

    context = {
        'product': product,
        'category_label': label,
        'category_url': category_url,
        'category_count': len(siblings),
        'category_count_word': plural(len(siblings), 'модель', 'модели', 'моделей'),
        'price': price,
        'page_title': f"{product.title} — цена {price}",
        'page_description': description,
        'has_description': bool(product.description_text),
        'made_in_24h': product.category == 'fire_doors',
        'related': related,
        'product_ld': product_ld(product, Truncator(product.description_text).chars(500) or description),
    }
    crumbs = [('Каталог', reverse('catalog')), (label, category_url), (product.title, url)]
    return render_page(request, 'catalog_product.html', context, crumbs=crumbs)


def galery(request):
    blogs = Blog.objects.all().order_by('-created_at')
    galery = Gallery.objects.first()
    context = {
        'blogs': blogs,
        'galery': galery,
    }
    return render_page(request, 'galery.html', context, crumbs=[('Галерея', reverse('galery'))])

def delivery(request):
    return render_page(request, 'delivery.html', crumbs=[('Доставка и монтаж', reverse('delivery'))])

def sertificates(request):
    sertificates = Sertificate.objects.all()
    context = {
        'sertificates': sertificates,
        'sertificate_categories': Sertificate.CATEGORY_CHOICES,
    }
    return render_page(request, 'sertificates.html', context, crumbs=[('Сертификаты', reverse('sertificates'))])

def contacts(request):
    return render_page(request, 'contacts.html', crumbs=[('Контакты', reverse('contacts'))])

def privacy(request):
    return render_page(request, 'privacy.html')

def galery_detail(request, slug):
    blog = get_object_or_404(Blog, slug=slug)
    photos = blog.photos.all()
    crumbs = [('Галерея', reverse('galery')), (blog.title, reverse('galery_detail', args=[blog.slug]))]
    return render_page(request, 'galery_detail.html', {'blog': blog, 'photos': photos}, crumbs=crumbs)
