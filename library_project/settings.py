"""
إعدادات مشروع «الرّكن الثّقافي» (مكتبة جامع المنيرة).

القيم الحساسة تُقرأ من متغيرات البيئة عند النشر على الإنترنت:
  DJANGO_SECRET_KEY        مفتاح سري طويل وعشوائي (إلزامي عند DEBUG=0)
  DJANGO_DEBUG             1 للتطوير على جهازك، 0 على الإنترنت (الافتراضي 1)
  DJANGO_ALLOWED_HOSTS     النطاقات مفصولة بفاصلة، مثل: yourname.pythonanywhere.com
  DJANGO_CSRF_ORIGINS      (اختياري) مثل: https://yourname.pythonanywhere.com
"""
import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent


def env_list(name, default=''):
    return [x.strip() for x in os.environ.get(name, default).split(',') if x.strip()]


DEBUG = os.environ.get('DJANGO_DEBUG', '1') == '1'

if DEBUG:
    SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY', 'dev-only-insecure-key-change-me')
    ALLOWED_HOSTS = env_list('DJANGO_ALLOWED_HOSTS', '*')
else:
    SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY', '')
    if len(SECRET_KEY) < 32:
        raise ImproperlyConfigured('اضبط DJANGO_SECRET_KEY (32 حرفاً على الأقل) عند DJANGO_DEBUG=0.')
    ALLOWED_HOSTS = env_list('DJANGO_ALLOWED_HOSTS')
    if not ALLOWED_HOSTS:
        raise ImproperlyConfigured('اضبط DJANGO_ALLOWED_HOSTS باسم نطاق موقعك.')

CSRF_TRUSTED_ORIGINS = env_list('DJANGO_CSRF_ORIGINS')

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'library',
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

# whitenoise (اختياري): يخدم الملفات الثابتة على منصات مثل Render
try:
    import whitenoise  # noqa: F401
    MIDDLEWARE.insert(1, 'whitenoise.middleware.WhiteNoiseMiddleware')
except ImportError:
    pass

ROOT_URLCONF = 'library_project.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'library_project.wsgi.application'

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': Path(os.environ.get('DJANGO_DB_PATH', BASE_DIR / 'db.sqlite3')),
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'ar'
TIME_ZONE = 'Asia/Damascus'
USE_I18N = True
USE_TZ = True

STATIC_URL = 'static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

LOGIN_URL = '/login/'
LOGIN_REDIRECT_URL = '/'
LOGOUT_REDIRECT_URL = '/'

# ليتوافق نوع رسالة Django مع أصناف Bootstrap
from django.contrib.messages import constants as message_constants  # noqa: E402
MESSAGE_TAGS = {message_constants.ERROR: 'danger'}

# أمان عند النشر على الإنترنت (HTTPS)
if not DEBUG:
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    SECURE_CONTENT_TYPE_NOSNIFF = True
    X_FRAME_OPTIONS = 'DENY'
