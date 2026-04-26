import sys
import pytest
from unittest.mock import MagicMock

from django.core.handlers.wsgi import WSGIHandler
from django_extensions.management import technical_response
from django_extensions.management.technical_response import null_technical_500_response


@pytest.fixture(autouse=True)
def reset_tld():
    technical_response.tld.wsgi_tb = None
    yield
    technical_response.tld.wsgi_tb = None


def _make_real_tb():
    """Return a real single-frame traceback."""
    try:
        raise ValueError("dummy")
    except ValueError:
        return sys.exc_info()[2]


def _make_tb_with_wsgi_in_second_frame():
    """Return a real traceback where the second frame has self=WSGIHandler."""
    wsgi = WSGIHandler()

    def _second(self):
        _third()

    def _third():
        raise ValueError("wsgi tb trigger")

    try:
        _second(wsgi)
    except ValueError:
        return sys.exc_info()[2], wsgi


def test_raises_exc_value_when_traceback_matches():
    try:
        raise ValueError("same tb")
    except ValueError as exc:
        exc_value = exc
        tb = exc.__traceback__

    request = MagicMock()
    with pytest.raises(ValueError, match="same tb"):
        null_technical_500_response(request, ValueError, exc_value, tb)


def test_raises_exc_value_with_different_traceback():
    tb = _make_real_tb()
    exc_value = ValueError("different tb")
    # exc_value.__traceback__ is None, tb is a real traceback → with_traceback path
    request = MagicMock()
    with pytest.raises(ValueError, match="different tb"):
        null_technical_500_response(request, ValueError, exc_value, tb)


def test_creates_exc_from_type_when_exc_value_is_none():
    tb = _make_real_tb()
    request = MagicMock()
    with pytest.raises(TypeError):
        null_technical_500_response(request, TypeError, None, tb)


def test_stores_wsgi_tb_when_wsgi_handler_in_second_frame():
    tb, wsgi = _make_tb_with_wsgi_in_second_frame()
    exc_value = ValueError("wsgi store")
    request = MagicMock()

    with pytest.raises(ValueError):
        null_technical_500_response(request, ValueError, exc_value, tb)

    assert technical_response.tld.wsgi_tb is tb


def test_uses_stored_wsgi_tb_when_not_wsgi_handler():
    stored_tb = _make_real_tb()
    technical_response.tld.wsgi_tb = stored_tb

    mock_tb = MagicMock()
    # Make tb_next.tb_frame.f_locals.get("self") return a non-WSGIHandler
    mock_tb.tb_next.tb_frame.f_locals.get.return_value = object()

    exc_value = ValueError("use stored tb")
    request = MagicMock()

    # The function will re-assign tb = tld.wsgi_tb (stored_tb), then raise exc_value
    # exc_value.__traceback__ is None, stored_tb is real → with_traceback path
    with pytest.raises(ValueError, match="use stored tb"):
        null_technical_500_response(request, ValueError, exc_value, mock_tb)


def test_attribute_error_suppressed_when_tb_next_is_none():
    tb = _make_real_tb()
    # Override tb_next to None so accessing tb_next.tb_frame raises AttributeError
    tb_mock = MagicMock()
    tb_mock.tb_next = None

    exc_value = ValueError("attr suppressed")
    request = MagicMock()

    # AttributeError is caught; then raises exc_value.with_traceback(tb_mock)
    # tb_mock is a MagicMock (not real traceback), but exc_value.__traceback__ is also None
    # None is not tb_mock → True → with_traceback(tb_mock) → TypeError for invalid tb
    # Use a real traceback instead to avoid that
    tb_real = _make_real_tb()

    class _FakeTb:
        """Minimal fake traceback that causes AttributeError on tb_next.tb_frame."""
        @property
        def tb_next(self):
            return None

    with pytest.raises(ValueError, match="attr suppressed"):
        null_technical_500_response(request, ValueError, exc_value, tb_real)
