from pathlib import Path
import os

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent


# Quick-start development settings - unsuitable for production
# See https://docs.djangoproject.com/en/5.1/howto/deployment/checklist/

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = 'django-insecure-ig7fxy_x!b^m5kf*f9yz%&7zrrcprc(%&5%r=s!5!qtl@^k=c8'

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = False

ALLOWED_HOSTS = ['*','противопожарные-двери-мск.рф']


# Application definition

INSTALLED_APPS = [
    'website',
    'tinymce',
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'antifire.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'website.context_processors.site',
            ],
        },
    },
]

WSGI_APPLICATION = 'antifire.wsgi.application'


# Database
# https://docs.djangoproject.com/en/5.1/ref/settings/#databases

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}


# Password validation
# https://docs.djangoproject.com/en/5.1/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]


# Internationalization
# https://docs.djangoproject.com/en/5.1/topics/i18n/

LANGUAGE_CODE = 'ru'

TIME_ZONE = 'Europe/Moscow'

USE_I18N = True

USE_TZ = True


STATIC_URL = 'static/'
STATIC_ROOT = 'static/'
MEDIA_URL = 'antifire/media/'
MEDIA_ROOT = os.path.join(BASE_DIR, 'media')


DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

TINYMCE_DEFAULT_CONFIG = {
    'valid_elements': '*[*]',  # Разрешить все HTML-теги и атрибуты
    'forced_root_block': 'p',  # Сохраняем текст в <p>
    'height': 420,
    'width': '100%',
    # Только то, что нужно для статьи: заголовки, выделение, списки, ссылки
    'menubar': False,
    'branding': False,
    'promotion': False,
    'license_key': 'gpl',  # редактор используется по открытой лицензии
    'plugins': 'link lists table autolink fullscreen',
    'toolbar': 'undo redo | blocks formatselect | bold italic | bullist numlist | link table | removeformat | fullscreen',
    'block_formats': 'Обычный текст=p; Заголовок=h2; Подзаголовок=h3',
    'setup': '''function(editor) {
        editor.on('NodeChange', function(e) {
            if (e && e.element.nodeName === 'IMG') {
                e.element.style.height = '100%';
                e.element.style.width = '100%';
                e.element.style.objectFit = 'cover';
                e.element.style.borderRadius = '16px';
            }
        });
    }'''
}