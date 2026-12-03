from django.shortcuts import get_object_or_404, render
from .models import Blog
from .models import Gallery, Sertificate, Product
from django.http import JsonResponse
from django.utils.html import escape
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


def render_page(request, template, context=None):
    """Рендерит страницу и, если пришла форма, отправляет заявку."""
    context = dict(context or {})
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
    })


CATALOG_DEFAULT_CATEGORY = 'fire_doors'
CATALOG_PAGE_SIZE = 8  # столько же карточек показывает site.js за один шаг


def index(request):
    products = list(Product.objects.all())
    # Первые карточки категории по умолчанию видны сразу, остальные открывает site.js
    shown = 0
    for product in products:
        product.is_initial = product.category == CATALOG_DEFAULT_CATEGORY and shown < CATALOG_PAGE_SIZE
        shown += product.is_initial
    certificates = Sertificate.objects.all()
    gallery = Gallery.objects.first()
    context = {
        'products': products,
        'default_category': CATALOG_DEFAULT_CATEGORY,
        'categories': catalog_categories(products),
        'certificates': certificates[:6],
        'certificates_total': certificates.count(),
        'gallery_photos': gallery.photos.all() if gallery else [],
        'blogs': Blog.objects.order_by('-created_at')[:2],
    }
    return render_page(request, "index.html", context)

def galery(request):
    blogs = Blog.objects.all().order_by('-created_at')
    galery = Gallery.objects.first()
    context = {
        'blogs': blogs,
        'galery': galery,
    }
    return render_page(request, 'galery.html', context)

def delivery(request):
    return render_page(request, 'delivery.html')

def sertificates(request):
    sertificates = Sertificate.objects.all()
    context = {
        'sertificates': sertificates,
        'sertificate_categories': Sertificate.CATEGORY_CHOICES,
    }
    return render_page(request, 'sertificates.html', context)

def contacts(request):
    return render_page(request, 'contacts.html')

def privacy(request):
    return render_page(request, 'privacy.html')

def galery_detail(request, slug):
    blog = get_object_or_404(Blog, slug=slug)
    photos = blog.photos.all()
    return render_page(request, 'galery_detail.html', {'blog': blog, 'photos': photos})
