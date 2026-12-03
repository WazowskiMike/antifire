"""Управление сайтом.

Админка настроена для владельца сайта, а не для программиста: всё по-русски,
в списках видны фото, цены и подписи правятся прямо в таблице, характеристики
товара — таблица «название — значение», фото можно загружать пачкой.
"""
from collections import Counter
from decimal import Decimal

from django import forms
from django.contrib import admin, messages
from django.contrib.admin import helpers
from django.contrib.auth import admin as auth_admin  # noqa: F401 — регистрирует «Пользователи» и «Группы»
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import path, reverse
from django.utils.html import format_html
from django.views.decorators.http import require_POST

from .admin_specs import SpecsWidget, parse_specs
from .models import Blog, BlogPhoto, Gallery, GalleryPhoto, Product, Sertificate
from .templatetags.thumbs import thumb

admin.site.site_header = 'Противопожарные двери'
admin.site.site_title = 'Управление сайтом'
admin.site.index_title = 'Управление сайтом'
admin.site.empty_value_display = '—'
# Боковое меню заменено ссылками в шапке: так в списках больше места для правки
admin.site.enable_nav_sidebar = False

# Группы прав одному-двум пользователям не нужны — только путают
admin.site.unregister(Group)


def plural(number, one, few, many):
    """1 товар, 2 товара, 5 товаров."""
    tail = number % 100
    if 11 <= tail <= 14:
        return many
    if number % 10 == 1:
        return one
    if 2 <= number % 10 <= 4:
        return few
    return many


def picture(image, width, css):
    if not image:
        return format_html('<span class="{} af-photo--empty">нет фото</span>', css)
    return format_html('<img class="{}" src="{}" alt="" loading="lazy">', css, thumb(image, width))


class PlainTitlesMixin:
    """Заголовок списка — просто название раздела: «Товары», а не «Выберите Товар для изменения»."""

    def changelist_view(self, request, extra_context=None):
        extra_context = {'title': self.opts.verbose_name_plural, **(extra_context or {})}
        return super().changelist_view(request, extra_context)


class PhotoColumnsMixin:
    """Миниатюра в списке и крупное фото в карточке."""

    @admin.display(description='Фото')
    def photo_small(self, obj):
        return picture(obj.photo, 160, 'af-photo af-photo--small')

    @admin.display(description='Сейчас на сайте')
    def photo_large(self, obj):
        return picture(obj.photo, 520, 'af-photo af-photo--large')

    def get_fieldsets(self, request, obj=None):
        fieldsets = super().get_fieldsets(request, obj)
        if obj is None:
            # У нового объекта фото ещё нет — строку «Сейчас на сайте» не показываем
            fieldsets = [
                (name, {**options, 'fields': [field for field in options['fields'] if field != 'photo_large']})
                for name, options in fieldsets
            ]
        return fieldsets


# --- Загрузка нескольких файлов за раз ----------------------------------------

class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleImageField(forms.ImageField):
    widget = MultipleFileInput

    def clean(self, data, initial=None):
        files = data if isinstance(data, (list, tuple)) else [data]
        if not files:
            return super().clean(None, initial)  # сообщит, что файлы не выбраны
        return [super(MultipleImageField, self).clean(item, initial) for item in files]


class BulkUploadForm(forms.Form):
    photos = MultipleImageField(
        label='Файлы',
        widget=MultipleFileInput(attrs={'accept': 'image/*'}),
        help_text='Можно выбрать сразу несколько: зажмите Ctrl (на Mac — Cmd) или выделите файлы мышкой.',
    )


class BulkUploadMixin:
    """Кнопка «Загрузить несколько» над списком."""

    change_list_template = 'admin/website/change_list_bulk.html'
    bulk_form = BulkUploadForm
    bulk_title = 'Загрузить несколько фото'
    bulk_intro = ''

    def bulk_create(self, request, photo, data):
        raise NotImplementedError

    def bulk_done_url(self, data):
        return reverse(f'admin:{self.opts.app_label}_{self.opts.model_name}_changelist')

    def bulk_done_message(self, count):
        return f'Загружено: {count}.'

    def get_urls(self):
        name = f'{self.opts.app_label}_{self.opts.model_name}_upload'
        return [path('upload/', self.admin_site.admin_view(self.bulk_upload_view), name=name)] + super().get_urls()

    def changelist_view(self, request, extra_context=None):
        extra_context = {**(extra_context or {}), 'bulk_title': self.bulk_title}
        return super().changelist_view(request, extra_context)

    def bulk_upload_view(self, request):
        if not self.has_add_permission(request):
            raise PermissionDenied
        form = self.bulk_form(request.POST or None, request.FILES or None)
        if request.method == 'POST' and form.is_valid():
            data = form.cleaned_data
            for photo in data['photos']:
                obj = self.bulk_create(request, photo, data)
                self.log_addition(request, obj, [{'added': {}}])
            self.message_user(request, self.bulk_done_message(len(data['photos'])), messages.SUCCESS)
            return redirect(self.bulk_done_url(data))
        context = {
            **self.admin_site.each_context(request),
            'opts': self.opts,
            'title': self.bulk_title,
            'intro': self.bulk_intro,
            'form': form,
        }
        return render(request, 'admin/website/bulk_upload.html', context)


# --- Товары -------------------------------------------------------------------

class SpecsFilter(admin.SimpleListFilter):
    title = 'Характеристики'
    parameter_name = 'specs'

    def lookups(self, request, model_admin):
        return [('yes', 'Заполнены'), ('no', 'Не заполнены')]

    def queryset(self, request, queryset):
        if self.value() == 'yes':
            return queryset.exclude(description='')
        if self.value() == 'no':
            return queryset.filter(description='')
        return queryset


class PriceChangeForm(forms.Form):
    percent = forms.DecimalField(
        label='На сколько процентов',
        min_value=Decimal('-90'), max_value=Decimal('500'), decimal_places=1,
        help_text='Поднять на 5% — введите 5. Снизить на 10% — введите −10.',
    )
    step = forms.TypedChoiceField(
        label='Округлить',
        coerce=int, initial=100,
        choices=[(100, 'до 100 ₽'), (10, 'до 10 ₽'), (1, 'до рубля')],
    )


@admin.register(Product)
class ProductAdmin(PlainTitlesMixin, PhotoColumnsMixin, admin.ModelAdmin):
    list_display = ('photo_small', 'title', 'category', 'price', 'unit', 'fire_rating', 'has_specs')
    list_display_links = ('photo_small', 'title')
    list_editable = ('price',)
    list_filter = ('category', SpecsFilter)
    search_fields = ('title',)
    search_help_text = 'Поиск по названию — например, «EI60» или «ворота».'
    list_per_page = 50
    ordering = ('-id',)
    actions = ('make_copies', 'change_prices')
    save_on_top = True
    readonly_fields = ('photo_large',)
    fieldsets = (
        (None, {'fields': ('title', 'category', 'price')}),
        ('Фото', {'fields': ('photo_large', 'photo')}),
        ('Характеристики', {
            'fields': ('description',),
            'description': 'Этот список покупатель видит, когда открывает товар на сайте.',
        }),
    )
    help_texts = {
        'title': 'Предел огнестойкости сайт берёт из названия: напишите в нём EI 30, EI 60, EIW 60 и т. п.',
        'price': 'Только число. Для люков, скрытых дверей и сверхпрозрачных конструкций — цена за изделие, '
                 'для остальных категорий — за м². На сайте показывается как «от 10 300 ₽/м²».',
        'photo': 'Лучше всего — фото изделия целиком на белом фоне.',
    }

    # Колонки списка

    @admin.display(description='Цена за')
    def unit(self, obj):
        return 'изделие' if obj.category in Product.PRICE_PER_ITEM_CATEGORIES else 'м²'

    @admin.display(description='Огнестойкость')
    def fire_rating(self, obj):
        return obj.rating or '—'

    @admin.display(description='Характеристики', boolean=True)
    def has_specs(self, obj):
        return bool((obj.description or '').strip())

    # Карточка товара

    def get_form(self, request, obj=None, **kwargs):
        request._af_product = obj  # нужен в formfield_for_dbfield, чтобы выбрать редактор характеристик
        kwargs.setdefault('help_texts', self.help_texts)
        return super().get_form(request, obj, **kwargs)

    def formfield_for_dbfield(self, db_field, request, **kwargs):
        if db_field.name == 'description':
            product = getattr(request, '_af_product', None)
            # Простой список правим таблицей; сложную вёрстку оставляем обычному редактору
            if parse_specs(product.description if product else '') is not None:
                kwargs['widget'] = self.specs_widget(product)
                return db_field.formfield(**kwargs)
        return super().formfield_for_dbfield(db_field, request, **kwargs)

    def specs_widget(self, product):
        filled = Product.objects.exclude(description='').order_by('title')
        if product:
            filled = filled.exclude(pk=product.pk)
        names = Counter()
        sources = []
        for other in filled:
            rows = parse_specs(other.description)
            if rows:
                sources.append((other.pk, other.title))
                names.update(name for name, _ in rows if name)
        return SpecsWidget(
            sources=sources,
            suggestions=[name for name, _ in names.most_common()],
            source_url=reverse('admin:website_product_specs', args=[0]),
        )

    def get_urls(self):
        view = self.admin_site.admin_view
        return [
            path('specs/<int:pk>/', view(self.specs_view), name='website_product_specs'),
            path('<int:pk>/copy/', view(require_POST(self.copy_view)), name='website_product_copy'),
        ] + super().get_urls()

    def specs_view(self, request, pk):
        """Характеристики товара строками — для кнопки «Скопировать из другого товара»."""
        if not self.has_view_or_change_permission(request):
            raise PermissionDenied
        product = get_object_or_404(Product, pk=pk)
        return JsonResponse({'rows': parse_specs(product.description) or []})

    # Копия товара

    def copy(self, request, product):
        clone = Product.objects.create(
            title=f'{product.title} (копия)'[:200],
            price=product.price,
            photo=product.photo.name,
            category=product.category,
            description=product.description,
        )
        self.log_addition(request, clone, [{'added': {}}])
        return clone

    def copy_view(self, request, pk):
        if not self.has_add_permission(request):
            raise PermissionDenied
        clone = self.copy(request, get_object_or_404(Product, pk=pk))
        self.message_user(request, 'Это копия. Поменяйте название, фото и цену и сохраните.', messages.SUCCESS)
        return redirect('admin:website_product_change', clone.pk)

    @admin.action(description='Создать копии выбранных товаров', permissions=['add'])
    def make_copies(self, request, queryset):
        clones = [self.copy(request, product) for product in queryset]
        if len(clones) == 1:
            self.message_user(request, 'Это копия. Поменяйте название, фото и цену и сохраните.', messages.SUCCESS)
            return redirect('admin:website_product_change', clones[0].pk)
        count = len(clones)
        self.message_user(
            request,
            f'Создано {count} {plural(count, "копия", "копии", "копий")} — они в начале списка, с пометкой «(копия)».',
            messages.SUCCESS,
        )

    # Цены сразу у нескольких товаров

    @admin.action(description='Изменить цены на процент…', permissions=['change'])
    def change_prices(self, request, queryset):
        form = PriceChangeForm(request.POST if 'apply' in request.POST else None)
        if form.is_valid():
            factor = (Decimal(100) + form.cleaned_data['percent']) / Decimal(100)
            step = form.cleaned_data['step']
            count = 0
            for product in queryset:
                price = int((product.price * factor / step).quantize(Decimal(1))) * step
                product.price = max(price, step)
                product.save(update_fields=['price'])
                count += 1
            self.message_user(
                request,
                f'Цены изменены у {count} {plural(count, "товара", "товаров", "товаров")}.',
                messages.SUCCESS,
            )
            return None
        context = {
            **self.admin_site.each_context(request),
            'opts': self.opts,
            'title': 'Изменить цены',
            'form': form,
            'products': queryset,
            'count': queryset.count(),
            'selected': request.POST.getlist(helpers.ACTION_CHECKBOX_NAME),
            'select_across': request.POST.get('select_across', '0'),
            'action_checkbox_name': helpers.ACTION_CHECKBOX_NAME,
        }
        return render(request, 'admin/website/product/change_prices.html', context)


# --- Сертификаты --------------------------------------------------------------

class SertificateUploadForm(BulkUploadForm):
    category = forms.ChoiceField(label='Тип документа', choices=Sertificate.CATEGORY_CHOICES)

    field_order = ('category', 'photos')


@admin.register(Sertificate)
class SertificateAdmin(BulkUploadMixin, PlainTitlesMixin, PhotoColumnsMixin, admin.ModelAdmin):
    list_display = ('photo_small', 'title', 'category')
    list_display_links = ('photo_small',)
    list_editable = ('title', 'category')
    list_filter = ('category',)
    search_fields = ('title',)
    list_per_page = 40
    ordering = ('-id',)
    readonly_fields = ('photo_large',)
    fields = ('photo_large', 'photo', 'title', 'category')

    bulk_form = SertificateUploadForm
    bulk_title = 'Загрузить несколько сертификатов'
    bulk_intro = 'Выберите тип документа и все сканы этого типа. Названия допишете в списке после загрузки.'

    def get_form(self, request, obj=None, **kwargs):
        kwargs.setdefault('help_texts', {
            'photo': 'Скан или фото документа: JPG или PNG.',
            'title': 'Подпись под документом на сайте. Можно оставить пустой.',
            'category': 'По этому типу документы фильтруются на странице «Сертификаты».',
        })
        return super().get_form(request, obj, **kwargs)

    def bulk_create(self, request, photo, data):
        return Sertificate.objects.create(photo=photo, category=data['category'])

    def bulk_done_url(self, data):
        return f"{super().bulk_done_url(data)}?category__exact={data['category']}"

    def bulk_done_message(self, count):
        documents = plural(count, 'документ', 'документа', 'документов')
        return f'Загружено {count} {documents}. Допишите названия прямо в списке и нажмите «Сохранить» внизу.'


# --- Фото с объектов ----------------------------------------------------------

@admin.register(GalleryPhoto)
class GalleryPhotoAdmin(BulkUploadMixin, PlainTitlesMixin, PhotoColumnsMixin, admin.ModelAdmin):
    list_display = ('photo_small', 'caption', 'uploaded_at')
    list_display_links = ('photo_small',)
    list_editable = ('caption',)
    list_per_page = 40
    ordering = ('-id',)
    readonly_fields = ('photo_large',)
    fields = ('photo_large', 'photo', 'caption')

    bulk_intro = 'Фото появятся в ленте на главной и на странице «Галерея». Подписи можно дописать в списке.'

    def get_form(self, request, obj=None, **kwargs):
        kwargs.setdefault('help_texts', {
            'caption': 'Что на фото: объект, тип двери. Можно оставить пустой.',
        })
        return super().get_form(request, obj, **kwargs)

    @staticmethod
    def site_gallery():
        # На сайте показывается одна общая галерея — все фото кладём в неё
        return Gallery.objects.first() or Gallery.objects.create(title='Галерея')

    def save_model(self, request, obj, form, change):
        if not obj.gallery_id:
            obj.gallery = self.site_gallery()
        super().save_model(request, obj, form, change)

    def bulk_create(self, request, photo, data):
        return GalleryPhoto.objects.create(gallery=self.site_gallery(), photo=photo)

    def bulk_done_message(self, count):
        return f'Загружено {count} фото. Подписи можно дописать прямо в списке.'


# --- Кейсы и статьи -----------------------------------------------------------

class BlogPhotoInline(admin.TabularInline):
    model = BlogPhoto
    fields = ('preview', 'photo', 'caption')
    readonly_fields = ('preview',)
    verbose_name = 'Фото'
    verbose_name_plural = 'Фото к статье (первое — на обложке)'

    def get_extra(self, request, obj=None, **kwargs):
        return 0 if obj else 3

    @admin.display(description='Сейчас')
    def preview(self, obj):
        return picture(obj.photo, 160, 'af-photo af-photo--small') if obj.pk else ''


@admin.register(Blog)
class BlogAdmin(PlainTitlesMixin, admin.ModelAdmin):
    list_display = ('cover', 'title', 'created_at', 'on_site')
    list_display_links = ('cover', 'title')
    search_fields = ('title',)
    ordering = ('-created_at',)
    save_on_top = True
    prepopulated_fields = {'slug': ('title',)}
    inlines = [BlogPhotoInline]
    fieldsets = (
        (None, {'fields': ('title', 'content')}),
        ('Адрес страницы', {'classes': ('collapse',), 'fields': ('slug',)}),
    )

    def get_form(self, request, obj=None, **kwargs):
        kwargs.setdefault('help_texts', {
            'title': 'Это заголовок страницы и строка в поиске Яндекса — лучше до 70 знаков.',
            'content': 'Первые два-три предложения попадают в анонс на главной и в описание для поисковиков.',
        })
        return super().get_form(request, obj, **kwargs)

    @admin.display(description='Обложка')
    def cover(self, obj):
        first = obj.photos.first()
        return picture(first.photo if first else None, 160, 'af-photo af-photo--small')

    @admin.display(description='На сайте')
    def on_site(self, obj):
        return format_html('<a href="{}" target="_blank" rel="noopener">Открыть</a>', obj.get_absolute_url())
