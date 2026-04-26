"""
Unit tests for django_extensions.jobs.daily.cache_cleanup
"""
from unittest.mock import MagicMock, patch

import pytest

from django_extensions.jobs.daily.cache_cleanup import Job


@pytest.mark.django_db
class TestCacheCleanupJob:
    def test_execute_calls_clear_on_database_cache(self, settings):
        settings.CACHES = {
            "default": {
                "BACKEND": "django.core.cache.backends.db.DatabaseCache",
                "LOCATION": "my_cache_table",
            }
        }
        mock_cache = MagicMock()
        with patch("django_extensions.jobs.daily.cache_cleanup.caches") as mock_caches:
            mock_caches.__getitem__ = MagicMock(return_value=mock_cache)
            job = Job()
            job.execute()
        mock_caches.__getitem__.assert_called_once_with("default")
        mock_cache.clear.assert_called_once()

    def test_execute_skips_non_database_cache(self, settings):
        settings.CACHES = {
            "default": {
                "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            }
        }
        with patch("django_extensions.jobs.daily.cache_cleanup.caches") as mock_caches:
            job = Job()
            job.execute()
        mock_caches.__getitem__.assert_not_called()

    def test_execute_with_no_caches_setting(self, settings):
        if hasattr(settings, "CACHES"):
            delattr(settings, "CACHES")
        job = Job()
        job.execute()

    def test_execute_clears_multiple_database_caches(self, settings):
        settings.CACHES = {
            "cache1": {
                "BACKEND": "django.core.cache.backends.db.DatabaseCache",
                "LOCATION": "cache_table_1",
            },
            "cache2": {
                "BACKEND": "django.core.cache.backends.db.DatabaseCache",
                "LOCATION": "cache_table_2",
            },
        }
        mock_cache = MagicMock()
        with patch("django_extensions.jobs.daily.cache_cleanup.caches") as mock_caches:
            mock_caches.__getitem__ = MagicMock(return_value=mock_cache)
            job = Job()
            job.execute()
        assert mock_caches.__getitem__.call_count == 2
        assert mock_cache.clear.call_count == 2
