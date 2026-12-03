from django.templatetags.static import static
from django.urls import path, register_converter
from django.views.generic import RedirectView
from . import views
from .models import Product


class CategoryConverter:
    """Категория каталога в адресе: /catalog/fire-doors/ <-> 'fire_doors'."""
    regex = '[a-z]+(?:-[a-z]+)*'
    keys = {key for key, label in Product.CATEGORY_CHOICES}

    def to_python(self, value):
        key = value.replace('-', '_')
        if key not in self.keys:
            raise ValueError(value)
        return key

    def to_url(self, value):
        return value.replace('_', '-')


register_converter(CategoryConverter, 'category')

urlpatterns = [
    path('', views.index,name='index'),
    path('galery/', views.galery,name='galery'),
    path('delivery/', views.delivery,name='delivery'),
    path('sertificates/', views.sertificates,name='sertificates'),
    path('contacts/', views.contacts,name='contacts'),
    path('privacy/', views.privacy, name='privacy'),
    path('galery/<slug:slug>/', views.galery_detail, name='galery_detail'),
    path('catalog/', views.catalog, name='catalog'),
    path('catalog/<category:category>/', views.catalog_category, name='catalog_category'),
    path('catalog/<category:category>/<int:pk>-<slug:slug>/', views.catalog_product, name='catalog_product'),
    # Короткий адрес без названия — переадресуем на полный
    path('catalog/<category:category>/<int:pk>/', views.catalog_product),
    # Данные товара для окна «Подробнее» на главной
    path('product/<int:pk>/', views.product_detail, name='product_detail'),
    path('filter-products/', views.filter_products, name='filter_products'),
    path('filter-sertificates/', views.filter_sertificates, name='filter_sertificates'),
    path('robots.txt', views.robots_txt, name='robots_txt'),
    path('sitemap.xml', views.sitemap_xml, name='sitemap_xml'),
    path('favicon.ico', RedirectView.as_view(url=static('img/favicon.ico'), permanent=True)),
]
