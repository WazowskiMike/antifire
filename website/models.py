import html
import re

from django.db import models
from django.urls import reverse
from django.utils.html import strip_tags
from django.utils.text import slugify
from tinymce.models import HTMLField

# Кириллица -> латиница для адресов страниц: «Глухая дверь EI60» -> «gluhaya-dver-ei60»
_TRANSLIT = str.maketrans({
    'а': 'a', 'б': 'b', 'в': 'v', 'г': 'g', 'д': 'd', 'е': 'e', 'ё': 'e', 'ж': 'zh', 'з': 'z',
    'и': 'i', 'й': 'y', 'к': 'k', 'л': 'l', 'м': 'm', 'н': 'n', 'о': 'o', 'п': 'p', 'р': 'r',
    'с': 's', 'т': 't', 'у': 'u', 'ф': 'f', 'х': 'h', 'ц': 'ts', 'ч': 'ch', 'ш': 'sh', 'щ': 'sch',
    'ъ': '', 'ы': 'y', 'ь': '', 'э': 'e', 'ю': 'yu', 'я': 'ya',
})


def translit_slug(text):
    return slugify(text.lower().translate(_TRANSLIT))


class Blog(models.Model):
    title = models.CharField(max_length=200, verbose_name="Заголовок")
    content = HTMLField(verbose_name="Текст")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Дата обновления")
    slug = models.SlugField(
        max_length=200, unique=True, blank=True, verbose_name="Адрес страницы",
        help_text="Латиницей, без пробелов. Заполняется сам по заголовку. "
                  "У опубликованной статьи лучше не менять — старые ссылки перестанут открываться.",
    )

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = translit_slug(self.title)[:200]
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse('galery_detail', args=[self.slug])

    class Meta:
        verbose_name = "Статья"
        verbose_name_plural = "Кейсы и статьи"

    def __str__(self):
        return self.title

    @property
    def excerpt(self):
        """Текст статьи без разметки — для анонсов в списках."""
        return html.unescape(strip_tags(self.content)).replace('\xa0', ' ').strip()


class BlogPhoto(models.Model):
    blog = models.ForeignKey(Blog, on_delete=models.CASCADE, related_name="photos", verbose_name="Статья")
    photo = models.ImageField(upload_to="blog_photos/", verbose_name="Фото")  # файлы лежат в media/blog_photos/
    caption = models.CharField(max_length=255, blank=True, null=True, verbose_name="Подпись")

    class Meta:
        verbose_name = "Фото"
        verbose_name_plural = "Фото к статье"

    def __str__(self):
        return self.caption or "Фото"

class Gallery(models.Model):
    title = models.CharField(max_length=200, verbose_name="Название галереи")

    class Meta:
        verbose_name = "Галерея"
        verbose_name_plural = "Галереи"

    def __str__(self):
        return self.title

class GalleryPhoto(models.Model):
    gallery = models.ForeignKey(
        Gallery,
        on_delete=models.CASCADE,
        related_name="photos",
        verbose_name="Галерея"
    )
    photo = models.ImageField(upload_to="gallery_photos/", verbose_name="Фотография")
    caption = models.CharField(max_length=255, blank=True, verbose_name="Подпись")
    uploaded_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата загрузки")

    class Meta:
        verbose_name = "Фото с объекта"
        verbose_name_plural = "Фото с объектов"

    def __str__(self):
        return self.caption or "Фото без подписи"
    
class Sertificate(models.Model):
    CATEGORY_CHOICES = [
        ('fire_doors_cert', 'Сертификаты на противопожарные двери'),
        ('aluminum_structures_cert', 'Сертификаты на алюминиевые конструкции'),
        ('smoke_proof_doors_cert', 'Сертификаты на дымогазонепроницаемые двери'),
        ('product_cert', 'Сертификаты на изделия'),
        ('installation_license', 'Лицензия на осуществление монтажных работ'),
        ('certification_tests', 'Протоколы сертификационных испытаний'),
        ('gost_iso_cert', 'Сертификат соответствия требованиям ГОСТ Р ИСО'),
    ]
    photo = models.ImageField(upload_to="sertificates/", verbose_name="Скан документа")
    title = models.CharField(max_length=255, blank=True, null=True, verbose_name="Название")
    category = models.CharField(
        max_length=100,
        choices=CATEGORY_CHOICES,
        verbose_name="Тип документа"
    )

    class Meta:
        verbose_name = "Сертификат"
        verbose_name_plural = "Сертификаты"

    def __str__(self):
        return self.title or self.get_category_display()
        
class Product(models.Model):
    CATEGORY_CHOICES = [
        ('fire_doors', 'Противопожарные двери'),
        ('fire_hatches', 'Противопожарные люки'),
        ('fire_gates', 'Противопожарные ворота'),
        ('aluminum_structures', 'Алюминиевые конструкции'),
        ('hidden_doors', 'Скрытые двери'),
        ('ultra_clear_structures', 'Сверхпрозрачные конструкции'),
        ('technical_products', 'Технические изделия'),
    ]
    title = models.CharField(max_length=200, verbose_name="Название")
    price = models.IntegerField(verbose_name="Цена, ₽")
    photo = models.ImageField(upload_to="products/", verbose_name="Фото")
    category = models.CharField(
        max_length=50, 
        choices=CATEGORY_CHOICES, 
        verbose_name="Категория"
    )
    description = HTMLField(verbose_name="Характеристики", blank=True)
    
    # Категории, где цена указана за изделие, а не за квадратный метр
    PRICE_PER_ITEM_CATEGORIES = ('fire_hatches', 'hidden_doors', 'ultra_clear_structures')

    class Meta:
        verbose_name = "Товар"
        verbose_name_plural = "Товары"

    def __str__(self):
        return self.title

    @property
    def slug(self):
        """Название латиницей — для адреса страницы товара."""
        return translit_slug(self.title) or 'model'

    def get_absolute_url(self):
        # Товар ищем по номеру, поэтому адрес не ломается, если поменять название
        return reverse('catalog_product', args=[self.category, self.pk, self.slug])

    @property
    def description_text(self):
        """Описание без разметки — для поисковиков."""
        text = html.unescape(strip_tags(self.description)).replace('\xa0', ' ')
        return re.sub(r'\s+', ' ', text).strip()

    @property
    def price_unit(self):
        return '₽' if self.category in self.PRICE_PER_ITEM_CATEGORIES else '₽/м²'

    @property
    def price_display(self):
        # 10300 -> «10 300» с неразрывным пробелом
        return f"{self.price:,}".replace(',', '\u00a0')

    @property
    def rating(self):
        """Предел огнестойкости из названия: «... дверь ei60 ...» -> «EI 60»."""
        match = re.search(r'(EI[WS]{0,2})\s*-?\s*(\d{2,3})', self.title, re.IGNORECASE)
        if not match:
            return ''
        return f"{match.group(1).upper()} {match.group(2)}"
