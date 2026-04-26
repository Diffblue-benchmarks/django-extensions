import logging
import time
import pytest
from hashlib import md5 as _md5
from unittest.mock import MagicMock, patch
from django.test import override_settings

from django_extensions.logging.filters import RateLimiterFilter


def _md5_compat(data):
    """Wraps md5 to accept both str and bytes (Python 3 compatibility shim)."""
    if isinstance(data, str):
        data = data.encode("utf-8")
    return _md5(data)


def _make_cache_key(prefix, subject):
    subject_bytes = subject.encode("utf-8") if isinstance(subject, str) else subject
    return "%s:%s" % (prefix, _md5(subject_bytes).hexdigest())


def _make_record(msg="Test log message"):
    return logging.LogRecord(
        name="test",
        level=logging.WARNING,
        pathname="",
        lineno=0,
        msg=msg,
        args=(),
        exc_info=None,
    )


@pytest.fixture
def rate_filter():
    return RateLimiterFilter()


@pytest.mark.django_db
class TestRateLimiterFilterFirstCall:
    def test_filter_returns_true_on_first_call(self, rate_filter):
        record = _make_record("First message")
        mock_cache = MagicMock()
        mock_cache.get_many.return_value = {}

        with patch("django_extensions.logging.filters.md5", _md5_compat), \
             patch("django.core.cache.cache", mock_cache):
            result = rate_filter.filter(record)

        assert result is True

    def test_filter_prepends_counter_to_msg_on_first_call(self, rate_filter):
        record = _make_record("My message")
        mock_cache = MagicMock()
        mock_cache.get_many.return_value = {}

        with patch("django_extensions.logging.filters.md5", _md5_compat), \
             patch("django.core.cache.cache", mock_cache):
            rate_filter.filter(record)

        assert record.msg == "[1x] My message"

    def test_filter_sets_cache_key_with_default_rate(self, rate_filter):
        record = _make_record("Cache set message")
        prefix = "ratelimiterfilter"
        key = _make_cache_key(prefix, "Cache set message")
        mock_cache = MagicMock()
        mock_cache.get_many.return_value = {}

        with patch("django_extensions.logging.filters.md5", _md5_compat), \
             patch("django.core.cache.cache", mock_cache):
            rate_filter.filter(record)

        calls_args = [c[0] for c in mock_cache.set.call_args_list]
        assert any(args[0] == key and args[2] == 10 for args in calls_args)

    def test_filter_initializes_counter_with_rate_plus_60(self, rate_filter):
        record = _make_record("Counter init message")
        prefix = "ratelimiterfilter"
        key = _make_cache_key(prefix, "Counter init message")
        count_key = "%s:count" % key
        mock_cache = MagicMock()
        mock_cache.get_many.return_value = {}

        with patch("django_extensions.logging.filters.md5", _md5_compat), \
             patch("django.core.cache.cache", mock_cache):
            rate_filter.filter(record)

        mock_cache.set.assert_any_call(count_key, 1, 70)

    def test_filter_uses_existing_counter_in_msg(self, rate_filter):
        record = _make_record("Existing counter")
        prefix = "ratelimiterfilter"
        key = _make_cache_key(prefix, "Existing counter")
        count_key = "%s:count" % key
        mock_cache = MagicMock()
        mock_cache.get_many.return_value = {count_key: 5}

        with patch("django_extensions.logging.filters.md5", _md5_compat), \
             patch("django.core.cache.cache", mock_cache):
            rate_filter.filter(record)

        assert record.msg == "[5x] Existing counter"


@pytest.mark.django_db
class TestRateLimiterFilterRateLimited:
    def test_filter_returns_false_when_key_in_cache(self, rate_filter):
        record = _make_record("Rate limited message")
        prefix = "ratelimiterfilter"
        key = _make_cache_key(prefix, "Rate limited message")
        count_key = "%s:count" % key
        mock_cache = MagicMock()
        mock_cache.get_many.return_value = {key: time.time(), count_key: 2}

        with patch("django_extensions.logging.filters.md5", _md5_compat), \
             patch("django.core.cache.cache", mock_cache):
            result = rate_filter.filter(record)

        assert result is False

    def test_filter_increments_counter_when_rate_limited(self, rate_filter):
        record = _make_record("Increment on limit")
        prefix = "ratelimiterfilter"
        key = _make_cache_key(prefix, "Increment on limit")
        count_key = "%s:count" % key
        mock_cache = MagicMock()
        mock_cache.get_many.return_value = {key: time.time(), count_key: 3}

        with patch("django_extensions.logging.filters.md5", _md5_compat), \
             patch("django.core.cache.cache", mock_cache):
            rate_filter.filter(record)

        mock_cache.incr.assert_called_once_with(count_key)


@pytest.mark.django_db
class TestRateLimiterFilterSettings:
    @override_settings(RATE_LIMITER_FILTER_RATE=30)
    def test_filter_uses_custom_rate(self, rate_filter):
        record = _make_record("Custom rate message")
        prefix = "ratelimiterfilter"
        key = _make_cache_key(prefix, "Custom rate message")
        count_key = "%s:count" % key
        mock_cache = MagicMock()
        mock_cache.get_many.return_value = {}

        with patch("django_extensions.logging.filters.md5", _md5_compat), \
             patch("django.core.cache.cache", mock_cache):
            rate_filter.filter(record)

        mock_cache.set.assert_any_call(count_key, 1, 90)  # 30 + 60
        calls_args = [c[0] for c in mock_cache.set.call_args_list]
        assert any(args[0] == key and args[2] == 30 for args in calls_args)

    @override_settings(RATE_LIMITER_FILTER_PREFIX="myprefix")
    def test_filter_uses_custom_prefix(self, rate_filter):
        record = _make_record("Custom prefix message")
        prefix = "myprefix"
        key = _make_cache_key(prefix, "Custom prefix message")
        mock_cache = MagicMock()
        mock_cache.get_many.return_value = {}

        with patch("django_extensions.logging.filters.md5", _md5_compat), \
             patch("django.core.cache.cache", mock_cache):
            rate_filter.filter(record)

        mock_cache.get_many.assert_called_once_with([key, "%s:count" % key])
