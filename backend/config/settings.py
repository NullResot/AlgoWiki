import base64
import binascii
import hashlib
import os
import tempfile
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BASE_DIR.parent


def _load_env_file():
    env_file = os.getenv("ALGOWIKI_ENV_FILE", "").strip()
    env_path = Path(env_file) if env_file else BASE_DIR / ".env"
    if not env_path.exists():
        return

    for encoding in ("utf-8", "utf-8-sig", "gb18030"):
        try:
            lines = env_path.read_text(encoding=encoding).splitlines()
            break
        except UnicodeDecodeError:
            continue
    else:
        return

    for raw_line in lines:
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if not key:
            continue
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
            value = value[1:-1]
        os.environ.setdefault(key, value)


def _bool_env(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _csv_env(name: str, default: str = ""):
    return [item.strip() for item in os.getenv(name, default).split(",") if item.strip()]


_load_env_file()

SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "dev-secret-key-change-in-production")
DEBUG = os.getenv("DJANGO_DEBUG", "1") == "1"
_INSECURE_SECRET_KEYS = {
    "",
    "dev-secret-key-change-in-production",
    "replace-with-a-long-random-secret",
    "<DJANGO_SECRET_KEY>",
}
if not DEBUG and (
    SECRET_KEY in _INSECURE_SECRET_KEYS
    or len(SECRET_KEY) < 50
    or SECRET_KEY.startswith("<")
):
    raise ImproperlyConfigured(
        "DJANGO_SECRET_KEY must be a deployment-specific random value of at least 50 characters."
    )

ALLOWED_HOSTS = _csv_env("DJANGO_ALLOWED_HOSTS", "127.0.0.1,localhost")
CSRF_TRUSTED_ORIGINS = _csv_env("DJANGO_CSRF_TRUSTED_ORIGINS", "")
TRUST_X_FORWARDED_FOR = _bool_env("TRUST_X_FORWARDED_FOR", False)

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "rest_framework.authtoken",
    "wiki",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "config.middleware.HttpMethodOverrideMiddleware",
    "config.middleware.RequestContextMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

DB_ENGINE = os.getenv("DB_ENGINE", "mysql").lower()
if DB_ENGINE == "sqlite":
    default_sqlite_name = str((PROJECT_ROOT / "storage" / "db_live.sqlite3").resolve())
    legacy_temp_sqlite_name = str((Path(tempfile.gettempdir()) / "algowiki_working.sqlite3").resolve())
    configured_sqlite_name = os.getenv("SQLITE_NAME", "").strip()
    if not configured_sqlite_name:
        sqlite_name = default_sqlite_name
    else:
        try:
            configured_resolved = str(Path(configured_sqlite_name).resolve())
        except Exception:
            configured_resolved = configured_sqlite_name
        # Ignore stale legacy temp-path value from old startup scripts.
        sqlite_name = default_sqlite_name if configured_resolved == legacy_temp_sqlite_name else configured_sqlite_name
    Path(sqlite_name).parent.mkdir(parents=True, exist_ok=True)
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": sqlite_name,
        }
    }
else:
    try:
        import pymysql

        # Django 6+ validates MySQLdb client version (expects mysqlclient>=2.2.1).
        # When using PyMySQL via install_as_MySQLdb, report a compatible version.
        pymysql.version_info = (2, 2, 1, "final", 0)
        pymysql.__version__ = "2.2.1"
        pymysql.install_as_MySQLdb()
    except Exception:
        # mysqlclient can also satisfy the MySQLdb dependency.
        pass

    db_options = {"charset": os.getenv("DB_CHARSET", "utf8mb4")}
    db_init_command = os.getenv("DB_INIT_COMMAND", "").strip()
    if db_init_command:
        db_options["init_command"] = db_init_command

    db_ssl_ca = os.getenv("DB_SSL_CA", "").strip()
    if db_ssl_ca:
        ssl_config = {"ca": db_ssl_ca}
        db_ssl_cert = os.getenv("DB_SSL_CERT", "").strip()
        db_ssl_key = os.getenv("DB_SSL_KEY", "").strip()
        if db_ssl_cert:
            ssl_config["cert"] = db_ssl_cert
        if db_ssl_key:
            ssl_config["key"] = db_ssl_key
        db_options["ssl"] = ssl_config

    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.mysql",
            "NAME": os.getenv("DB_NAME", "algowiki"),
            "USER": os.getenv("DB_USER", "root"),
            "PASSWORD": os.getenv("DB_PASSWORD", ""),
            "HOST": os.getenv("DB_HOST", "127.0.0.1"),
            "PORT": os.getenv("DB_PORT", "3306"),
            "CONN_MAX_AGE": int(os.getenv("DB_CONN_MAX_AGE", "60")),
            "OPTIONS": db_options,
        }
    }

AUTH_USER_MODEL = "wiki.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "zh-hans"
TIME_ZONE = "Asia/Shanghai"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = os.getenv("MEDIA_URL", "/media/")
MEDIA_ROOT = Path(os.getenv("MEDIA_ROOT", str(BASE_DIR / "media")))
MEDIA_ROOT.mkdir(parents=True, exist_ok=True)
configured_frontend_dist_dir = os.getenv("FRONTEND_DIST_DIR", "").strip()
if configured_frontend_dist_dir:
    FRONTEND_DIST_DIR = Path(configured_frontend_dist_dir).resolve()
else:
    FRONTEND_DIST_DIR = (PROJECT_ROOT / "frontend" / "dist").resolve()
SERVE_FRONTEND = _bool_env(
    "DJANGO_SERVE_FRONTEND",
    default=(not DEBUG) and (FRONTEND_DIST_DIR / "index.html").exists(),
)

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
}
WHITENOISE_AUTOREFRESH = DEBUG
WHITENOISE_USE_FINDERS = DEBUG
WHITENOISE_ALLOW_ALL_ORIGINS = True

REDIS_URL = os.getenv("REDIS_URL", "").strip()
if not DEBUG and not REDIS_URL:
    raise ImproperlyConfigured(
        "REDIS_URL is required in production so throttles and replay controls are shared."
    )
if REDIS_URL:
    CACHES = {
        "default": {
            "BACKEND": "django_redis.cache.RedisCache",
            "LOCATION": REDIS_URL,
            "OPTIONS": {
                "CLIENT_CLASS": "django_redis.client.DefaultClient",
                "SERIALIZER": "django_redis.serializers.json.JSONSerializer",
            },
        }
    }
else:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "algowiki-default-cache",
        }
    }

CAPTCHA_ENABLED = _bool_env("CAPTCHA_ENABLED", default=False)
SECONDARY_CAPTCHA_ENABLED = _bool_env("SECONDARY_CAPTCHA_ENABLED", default=False)
CAPTCHA_REQUIRED_FOR_AUTHENTICATED_USERS = _bool_env(
    "CAPTCHA_REQUIRED_FOR_AUTHENTICATED_USERS",
    default=True,
)
TURNSTILE_SITE_KEY = os.getenv("TURNSTILE_SITE_KEY", "").strip()
TURNSTILE_SECRET_KEY = os.getenv("TURNSTILE_SECRET_KEY", "").strip()
TURNSTILE_VERIFY_URL = os.getenv(
    "TURNSTILE_VERIFY_URL",
    "https://challenges.cloudflare.com/turnstile/v0/siteverify",
).strip()
SECONDARY_CAPTCHA_PROVIDER = os.getenv("SECONDARY_CAPTCHA_PROVIDER", "geetest").strip().lower()
GEETEST_CAPTCHA_ID = os.getenv("GEETEST_CAPTCHA_ID", "").strip()
GEETEST_CAPTCHA_KEY = os.getenv("GEETEST_CAPTCHA_KEY", "").strip()
GEETEST_VERIFY_URL = os.getenv(
    "GEETEST_VERIFY_URL",
    "https://gcaptcha4.geetest.com/validate",
).strip()
CAPTCHA_TOKEN_TTL = int(os.getenv("CAPTCHA_TOKEN_TTL", "300"))
CAPTCHA_FAIL_LOCK_SECONDS = int(os.getenv("CAPTCHA_FAIL_LOCK_SECONDS", "600"))

# Security baseline
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
SECURE_REFERRER_POLICY = "same-origin"
SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin"
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = (not DEBUG) and os.getenv("SESSION_COOKIE_SECURE", "1") == "1"
CSRF_COOKIE_SECURE = (not DEBUG) and os.getenv("CSRF_COOKIE_SECURE", "1") == "1"
SECURE_SSL_REDIRECT = (not DEBUG) and os.getenv("SECURE_SSL_REDIRECT", "1") == "1"
SECURE_HSTS_SECONDS = int(os.getenv("SECURE_HSTS_SECONDS", "0" if DEBUG else "31536000"))
SECURE_HSTS_INCLUDE_SUBDOMAINS = os.getenv("SECURE_HSTS_INCLUDE_SUBDOMAINS", "1") == "1"
SECURE_HSTS_PRELOAD = os.getenv("SECURE_HSTS_PRELOAD", "1") == "1"
USE_X_FORWARDED_HOST = _bool_env("DJANGO_USE_X_FORWARDED_HOST", default=False)
USE_X_FORWARDED_PORT = _bool_env("DJANGO_USE_X_FORWARDED_PORT", default=False)

secure_proxy_ssl_header = os.getenv("DJANGO_SECURE_PROXY_SSL_HEADER", "").strip()
if secure_proxy_ssl_header:
    header_name, _, header_value = secure_proxy_ssl_header.partition(",")
    header_name = header_name.strip()
    header_value = header_value.strip()
    if header_name and header_value:
        SECURE_PROXY_SSL_HEADER = (header_name, header_value)

AUTH_SECURITY = {
    "TOKEN_TTL_HOURS": int(os.getenv("AUTH_TOKEN_TTL_HOURS", "168")),
    "LOGIN_MAX_FAILURES": int(os.getenv("LOGIN_MAX_FAILURES", "5")),
    "LOGIN_FAILURE_WINDOW_MINUTES": int(os.getenv("LOGIN_FAILURE_WINDOW_MINUTES", "15")),
    "LOGIN_LOCK_MINUTES": int(os.getenv("LOGIN_LOCK_MINUTES", "15")),
    "PASSWORD_HISTORY_COUNT": int(os.getenv("PASSWORD_HISTORY_COUNT", "5")),
}
EMAIL_CODE_TTL_SECONDS = int(os.getenv("EMAIL_CODE_TTL_SECONDS", "600"))
EMAIL_CODE_LENGTH = int(os.getenv("EMAIL_CODE_LENGTH", "6"))
EMAIL_CODE_RESEND_SECONDS = int(os.getenv("EMAIL_CODE_RESEND_SECONDS", "60"))
EMAIL_CODE_WINDOW_MINUTES = int(os.getenv("EMAIL_CODE_WINDOW_MINUTES", "60"))
EMAIL_CODE_MAX_SENDS_PER_WINDOW = int(os.getenv("EMAIL_CODE_MAX_SENDS_PER_WINDOW", "5"))
EMAIL_CODE_MAX_VERIFY_ATTEMPTS = int(os.getenv("EMAIL_CODE_MAX_VERIFY_ATTEMPTS", "5"))
PHONE_VERIFICATION_RESEND_SECONDS = int(os.getenv("PHONE_VERIFICATION_RESEND_SECONDS", "60"))
PHONE_VERIFICATION_WINDOW_MINUTES = int(os.getenv("PHONE_VERIFICATION_WINDOW_MINUTES", "60"))
PHONE_VERIFICATION_MAX_SENDS_PER_WINDOW = int(
    os.getenv("PHONE_VERIFICATION_MAX_SENDS_PER_WINDOW", "5")
)
PHONE_VERIFICATION_MAX_VERIFY_ATTEMPTS = int(
    os.getenv("PHONE_VERIFICATION_MAX_VERIFY_ATTEMPTS", "5")
)
SITE_NAME = os.getenv("SITE_NAME", "AlgoWiki").strip() or "AlgoWiki"
PUBLIC_SITE_URL = os.getenv("PUBLIC_SITE_URL", "").strip().rstrip("/")
QA_MODULE_ENABLED = _bool_env("QA_MODULE_ENABLED", default=False)

EMAIL_BACKEND = os.getenv(
    "EMAIL_BACKEND",
    "django.core.mail.backends.console.EmailBackend"
    if DEBUG
    else "django.core.mail.backends.smtp.EmailBackend",
)
EMAIL_HOST = os.getenv("EMAIL_HOST", "").strip()
EMAIL_PORT = int(os.getenv("EMAIL_PORT", "465"))
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "").strip()
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = _bool_env("EMAIL_USE_TLS", default=False)
EMAIL_USE_SSL = _bool_env("EMAIL_USE_SSL", default=EMAIL_PORT == 465)
EMAIL_TIMEOUT = int(os.getenv("EMAIL_TIMEOUT", "10"))
DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL", EMAIL_HOST_USER or "no-reply@localhost").strip()
SERVER_EMAIL = os.getenv("SERVER_EMAIL", DEFAULT_FROM_EMAIL).strip()
EMAIL_SUBJECT_PREFIX = os.getenv("EMAIL_SUBJECT_PREFIX", f"[{SITE_NAME}] ").strip()

AI_ASSISTANT_ENCRYPTION_KEY = os.getenv("AI_ASSISTANT_ENCRYPTION_KEY", "").strip()
if not DEBUG and not AI_ASSISTANT_ENCRYPTION_KEY:
    raise ImproperlyConfigured(
        "AI_ASSISTANT_ENCRYPTION_KEY must be configured separately in production."
    )
if not AI_ASSISTANT_ENCRYPTION_KEY:
    derived_key = hashlib.sha256(SECRET_KEY.encode("utf-8")).digest()
    AI_ASSISTANT_ENCRYPTION_KEY = base64.urlsafe_b64encode(derived_key).decode("ascii")
try:
    if len(base64.urlsafe_b64decode(AI_ASSISTANT_ENCRYPTION_KEY.encode("ascii"))) != 32:
        raise ValueError
except (ValueError, TypeError, UnicodeError, binascii.Error):
    raise ImproperlyConfigured(
        "AI_ASSISTANT_ENCRYPTION_KEY must be a valid URL-safe base64 Fernet key."
    )

SCHOOL_SURVEY_FORM_DATA_MAX_BYTES = int(
    os.getenv("SCHOOL_SURVEY_FORM_DATA_MAX_BYTES", str(64 * 1024))
)

DATA_UPLOAD_MAX_MEMORY_SIZE = int(os.getenv("DATA_UPLOAD_MAX_MEMORY_SIZE", str(10 * 1024 * 1024)))
FILE_UPLOAD_MAX_MEMORY_SIZE = int(os.getenv("FILE_UPLOAD_MAX_MEMORY_SIZE", str(4 * 1024 * 1024)))
DATA_UPLOAD_MAX_NUMBER_FIELDS = int(os.getenv("DATA_UPLOAD_MAX_NUMBER_FIELDS", "2000"))
FILE_UPLOAD_PERMISSIONS = 0o640
FILE_UPLOAD_DIRECTORY_PERMISSIONS = 0o750
IMAGE_UPLOAD_MAX_BYTES = int(os.getenv("IMAGE_UPLOAD_MAX_BYTES", str(8 * 1024 * 1024)))
IMAGE_UPLOAD_MAX_REQUEST_BYTES = int(os.getenv("IMAGE_UPLOAD_MAX_REQUEST_BYTES", str(20 * 1024 * 1024)))
IMAGE_UPLOAD_MAX_PIXELS = int(os.getenv("IMAGE_UPLOAD_MAX_PIXELS", str(12 * 1024 * 1024)))
IMAGE_UPLOAD_MAX_WIDTH = int(os.getenv("IMAGE_UPLOAD_MAX_WIDTH", "4096"))
IMAGE_UPLOAD_MAX_HEIGHT = int(os.getenv("IMAGE_UPLOAD_MAX_HEIGHT", "4096"))
IMAGE_UPLOAD_BURST_LIMIT = int(os.getenv("IMAGE_UPLOAD_BURST_LIMIT", "3"))
IMAGE_UPLOAD_BURST_WINDOW_SECONDS = int(os.getenv("IMAGE_UPLOAD_BURST_WINDOW_SECONDS", "60"))
IMAGE_UPLOAD_MIN_INTERVAL_SECONDS = int(os.getenv("IMAGE_UPLOAD_MIN_INTERVAL_SECONDS", "10"))
IMAGE_UPLOAD_HOURLY_LIMIT = int(os.getenv("IMAGE_UPLOAD_HOURLY_LIMIT", "30"))
IMAGE_UPLOAD_DAILY_LIMIT = int(os.getenv("IMAGE_UPLOAD_DAILY_LIMIT", "100"))
IMAGE_UPLOAD_IP_HOURLY_LIMIT = int(os.getenv("IMAGE_UPLOAD_IP_HOURLY_LIMIT", "120"))
IMAGE_UPLOAD_IP_DAILY_LIMIT = int(os.getenv("IMAGE_UPLOAD_IP_DAILY_LIMIT", "400"))
IMAGE_UPLOAD_IP_HOURLY_BYTES = int(os.getenv("IMAGE_UPLOAD_IP_HOURLY_BYTES", str(128 * 1024 * 1024)))
IMAGE_UPLOAD_IP_DAILY_BYTES = int(os.getenv("IMAGE_UPLOAD_IP_DAILY_BYTES", str(512 * 1024 * 1024)))
MOMENT_IMAGE_THUMBNAIL_MAX_SIDE = int(os.getenv("MOMENT_IMAGE_THUMBNAIL_MAX_SIDE", "480"))
MOMENT_IMAGE_THUMBNAIL_MAX_BYTES = int(os.getenv("MOMENT_IMAGE_THUMBNAIL_MAX_BYTES", str(180 * 1024)))
MOMENT_IMAGE_REJECTED_RETENTION_DAYS = int(os.getenv("MOMENT_IMAGE_REJECTED_RETENTION_DAYS", "30"))
IMAGE_MODERATION_PROVIDER = os.getenv("IMAGE_MODERATION_PROVIDER", "disabled").strip().lower() or "disabled"
ALIYUN_IMAGE_MODERATION = {
    "ENABLED": _bool_env("ALIYUN_IMAGE_MODERATION_ENABLED", default=False),
    "ACCESS_KEY_ID": os.getenv("ALIYUN_IMAGE_MODERATION_ACCESS_KEY_ID", "").strip(),
    "ACCESS_KEY_SECRET": os.getenv("ALIYUN_IMAGE_MODERATION_ACCESS_KEY_SECRET", "").strip(),
    "ENDPOINTS": _csv_env(
        "ALIYUN_IMAGE_MODERATION_ENDPOINTS",
        "green.cn-shanghai.aliyuncs.com,green.cn-beijing.aliyuncs.com",
    ),
    "TIMEOUT_SECONDS": int(os.getenv("ALIYUN_IMAGE_MODERATION_TIMEOUT_SECONDS", "15")),
}
MEDIA_HOTLINK_PROTECTION = _bool_env("MEDIA_HOTLINK_PROTECTION", default=True)
MEDIA_HOTLINK_PROTECTED_PREFIXES = _csv_env("MEDIA_HOTLINK_PROTECTED_PREFIXES", "moments,moments-thumbs,avatars")
MEDIA_HOTLINK_ALLOWED_HOSTS = _csv_env("MEDIA_HOTLINK_ALLOWED_HOSTS", "")

ALIYUN_IDVERIFY = {
    "ENABLED": _bool_env("ALIYUN_IDVERIFY_ENABLED", default=False),
    "ACCESS_KEY_ID": os.getenv("ALIYUN_IDVERIFY_ACCESS_KEY_ID", "").strip(),
    "ACCESS_KEY_SECRET": os.getenv("ALIYUN_IDVERIFY_ACCESS_KEY_SECRET", "").strip(),
    "SCENE_ID": os.getenv("ALIYUN_IDVERIFY_SCENE_ID", "").strip(),
    "PRODUCT_CODE": os.getenv("ALIYUN_IDVERIFY_PRODUCT_CODE", "ID_PRO").strip() or "ID_PRO",
    "MODEL": os.getenv("ALIYUN_IDVERIFY_MODEL", "MOVE_ACTION").strip() or "MOVE_ACTION",
    "CERT_TYPE": os.getenv("ALIYUN_IDVERIFY_CERT_TYPE", "IDENTITY_CARD").strip() or "IDENTITY_CARD",
    "CERTIFY_URL_TYPE": os.getenv("ALIYUN_IDVERIFY_CERTIFY_URL_TYPE", "H5").strip().upper() or "H5",
    "CERTIFY_URL_STYLE": os.getenv("ALIYUN_IDVERIFY_CERTIFY_URL_STYLE", "").strip(),
    "PROCEDURE_PRIORITY": os.getenv("ALIYUN_IDVERIFY_PROCEDURE_PRIORITY", "url").strip() or "url",
    "ENDPOINTS": _csv_env(
        "ALIYUN_IDVERIFY_ENDPOINTS",
        "cloudauth.cn-shanghai.aliyuncs.com,cloudauth.cn-beijing.aliyuncs.com",
    ),
    "RETURN_URL": os.getenv("ALIYUN_IDVERIFY_RETURN_URL", "").strip(),
    "CALLBACK_URL": os.getenv("ALIYUN_IDVERIFY_CALLBACK_URL", "").strip(),
    "TIMEOUT_SECONDS": int(os.getenv("ALIYUN_IDVERIFY_TIMEOUT_SECONDS", "15")),
}

ALIYUN_PNVS = {
    "ENABLED": _bool_env("ALIYUN_PNVS_ENABLED", default=False),
    "ACCESS_KEY_ID": os.getenv("ALIYUN_PNVS_ACCESS_KEY_ID", "").strip(),
    "ACCESS_KEY_SECRET": os.getenv("ALIYUN_PNVS_ACCESS_KEY_SECRET", "").strip(),
    "SIGN_NAME": os.getenv("ALIYUN_PNVS_SIGN_NAME", "").strip(),
    "TEMPLATE_CODE": os.getenv("ALIYUN_PNVS_TEMPLATE_CODE", "").strip(),
    "TEMPLATE_PARAM": os.getenv(
        "ALIYUN_PNVS_TEMPLATE_PARAM",
        '{"code":"##code##","min":"5"}',
    ).strip(),
    "SCHEME_NAME": os.getenv("ALIYUN_PNVS_SCHEME_NAME", "AlgoWiki").strip() or "AlgoWiki",
    "COUNTRY_CODE": os.getenv("ALIYUN_PNVS_COUNTRY_CODE", "86").strip() or "86",
    "CODE_LENGTH": int(os.getenv("ALIYUN_PNVS_CODE_LENGTH", "6")),
    "VALID_TIME_SECONDS": int(os.getenv("ALIYUN_PNVS_VALID_TIME_SECONDS", "300")),
    "INTERVAL_SECONDS": int(os.getenv("ALIYUN_PNVS_INTERVAL_SECONDS", "60")),
    "CODE_TYPE": int(os.getenv("ALIYUN_PNVS_CODE_TYPE", "1")),
    "DUPLICATE_POLICY": int(os.getenv("ALIYUN_PNVS_DUPLICATE_POLICY", "1")),
    "AUTO_RETRY": int(os.getenv("ALIYUN_PNVS_AUTO_RETRY", "0")),
    "RETURN_VERIFY_CODE": _bool_env("ALIYUN_PNVS_RETURN_VERIFY_CODE", default=False),
    "SMS_UP_EXTEND_CODE": os.getenv("ALIYUN_PNVS_SMS_UP_EXTEND_CODE", "").strip(),
    "OUT_ID_PREFIX": os.getenv("ALIYUN_PNVS_OUT_ID_PREFIX", "algowiki").strip() or "algowiki",
    "ENDPOINTS": _csv_env(
        "ALIYUN_PNVS_ENDPOINTS",
        "dypnsapi.aliyuncs.com",
    ),
    "TIMEOUT_SECONDS": int(os.getenv("ALIYUN_PNVS_TIMEOUT_SECONDS", "15")),
}

REQUEST_LOG_ENABLED = _bool_env("DJANGO_REQUEST_LOG_ENABLED", default=True)
SLOW_REQUEST_MS = float(os.getenv("DJANGO_SLOW_REQUEST_MS", "1500"))
REQUEST_LOG_EXCLUDE_PREFIXES = tuple(
    prefix
    for prefix in {
        STATIC_URL,
        MEDIA_URL,
    }
    if prefix
)
HEALTH_MIN_DISK_FREE_MB = int(os.getenv("HEALTH_MIN_DISK_FREE_MB", "512"))
APP_RELEASE = os.getenv("ALGOWIKI_RELEASE", "").strip()

LOG_DIR = Path(os.getenv("DJANGO_LOG_DIR", str((PROJECT_ROOT / "storage" / "logs").resolve())))
LOG_DIR.mkdir(parents=True, exist_ok=True)
LOG_LEVEL = os.getenv("DJANGO_LOG_LEVEL", "INFO").strip().upper() or "INFO"
DJANGO_LOG_SQL_QUERIES = _bool_env("DJANGO_LOG_SQL_QUERIES", default=False)

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "filters": {
        "request_id": {
            "()": "config.request_context.RequestIdFilter",
        }
    },
    "formatters": {
        "verbose": {
            "format": "%(asctime)s %(levelname)s [%(name)s] [request_id=%(request_id)s] %(message)s",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "filters": ["request_id"],
            "formatter": "verbose",
        },
        "app_file": {
            "class": "logging.handlers.RotatingFileHandler",
            "filename": str(LOG_DIR / "algowiki.log"),
            "maxBytes": 10 * 1024 * 1024,
            "backupCount": 5,
            "encoding": "utf-8",
            "filters": ["request_id"],
            "formatter": "verbose",
        },
        "security_file": {
            "class": "logging.handlers.RotatingFileHandler",
            "filename": str(LOG_DIR / "security.log"),
            "maxBytes": 10 * 1024 * 1024,
            "backupCount": 10,
            "encoding": "utf-8",
            "filters": ["request_id"],
            "formatter": "verbose",
        },
    },
    "loggers": {
        "django": {
            "handlers": ["console", "app_file"],
            "level": LOG_LEVEL,
            "propagate": False,
        },
        "django.request": {
            "handlers": ["console", "app_file"],
            "level": "WARNING",
            "propagate": False,
        },
        "django.db.backends": {
            "handlers": ["console", "app_file"],
            "level": "DEBUG" if DJANGO_LOG_SQL_QUERIES else "INFO",
            "propagate": False,
        },
        "algowiki.request": {
            "handlers": ["console", "app_file"],
            "level": LOG_LEVEL,
            "propagate": False,
        },
        "algowiki.api": {
            "handlers": ["console", "app_file"],
            "level": LOG_LEVEL,
            "propagate": False,
        },
        "algowiki.security": {
            "handlers": ["console", "security_file"],
            "level": "INFO",
            "propagate": False,
        },
    },
}

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "wiki.authentication.ExpiringTokenAuthentication",
        "rest_framework.authentication.SessionAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": (
        "rest_framework.permissions.AllowAny",
    ),
    "DEFAULT_THROTTLE_RATES": {
        "login": os.getenv("THROTTLE_LOGIN", "3/min"),
        "register": os.getenv("THROTTLE_REGISTER", "3/hour"),
        "register_verify": os.getenv("THROTTLE_REGISTER_VERIFY", "12/hour"),
        "password_reset_request": os.getenv("THROTTLE_PASSWORD_RESET_REQUEST", "6/hour"),
        "password_reset_confirm": os.getenv("THROTTLE_PASSWORD_RESET_CONFIRM", "12/hour"),
        "password_change": os.getenv("THROTTLE_PASSWORD_CHANGE", "3/hour"),
        "password_change_request": os.getenv("THROTTLE_PASSWORD_CHANGE_REQUEST", "6/hour"),
        "password_change_confirm": os.getenv("THROTTLE_PASSWORD_CHANGE_CONFIRM", "12/hour"),
        "profile_update": os.getenv("THROTTLE_PROFILE_UPDATE", "3/min"),
        "email_change_request": os.getenv("THROTTLE_EMAIL_CHANGE_REQUEST", "6/hour"),
        "email_change_confirm": os.getenv("THROTTLE_EMAIL_CHANGE_CONFIRM", "12/hour"),
        "assistant_anon": os.getenv("THROTTLE_ASSISTANT_ANON", "15/hour"),
        "assistant_user": os.getenv("THROTTLE_ASSISTANT_USER", "60/hour"),
        "global_search_anon": os.getenv("THROTTLE_GLOBAL_SEARCH_ANON", "10/min"),
        "global_search_user": os.getenv("THROTTLE_GLOBAL_SEARCH_USER", "30/min"),
        "pulse_codeforces": os.getenv("THROTTLE_PULSE_CODEFORCES", "12/min"),
        "content_create": os.getenv("THROTTLE_CONTENT_CREATE", "3/min"),
        "community_reaction": os.getenv("THROTTLE_COMMUNITY_REACTION", "20/min"),
        "practice_progress": os.getenv("THROTTLE_PRACTICE_PROGRESS", "30/min"),
        "survey_open": os.getenv("THROTTLE_SURVEY_OPEN", "3/min"),
        "survey_autosave": os.getenv("THROTTLE_SURVEY_AUTOSAVE", "30/min"),
        "content_update": os.getenv("THROTTLE_CONTENT_UPDATE", "3/min"),
        "content_delete": os.getenv("THROTTLE_CONTENT_DELETE", "3/min"),
        "real_name_callback": os.getenv("THROTTLE_REAL_NAME_CALLBACK", "30/min"),
        "mcp": os.getenv("THROTTLE_MCP", "60/min"),
    },
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,
    "EXCEPTION_HANDLER": "wiki.api.custom_exception_handler",
}

if os.getenv("MIGRATION_MODULES_WIKI"):
    MIGRATION_MODULES = {"wiki": os.getenv("MIGRATION_MODULES_WIKI")}
