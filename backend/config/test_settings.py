"""Test-only Django settings.

Keeps production security settings in ``config.settings`` intact while using a
fast password hasher during automated test runs.
"""

from .settings import *  # noqa: F401, F403

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.MD5PasswordHasher",
]
