SECRET_KEY = "test-secret-key-for-tests-only"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "django_extensions",
]

USE_TZ = True

ROOT_URLCONF = "tests.testapp.urls"
