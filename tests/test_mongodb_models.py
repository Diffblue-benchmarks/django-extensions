import sys
import datetime
import pytest
from unittest.mock import MagicMock, patch


# ---------------------------------------------------------------------------
# Stub mongoengine before anything imports it
# ---------------------------------------------------------------------------

class _FakeDocument:
    def save(self, *args, **kwargs):
        pass


class _FakeQuerySetManager:
    def get_queryset(self):
        return MagicMock()


_mock_me = MagicMock()
_mock_me_document = MagicMock()
_mock_me_document.Document = _FakeDocument
_mock_me_fields = MagicMock()
_mock_me_queryset = MagicMock()
_mock_me_queryset.QuerySetManager = _FakeQuerySetManager

for _mod, _obj in [
    ("mongoengine", _mock_me),
    ("mongoengine.document", _mock_me_document),
    ("mongoengine.fields", _mock_me_fields),
    ("mongoengine.queryset", _mock_me_queryset),
]:
    sys.modules.setdefault(_mod, _obj)

from django_extensions.mongodb.models import ActivatorModelManager, ActivatorModel  # noqa: E402


# ---------------------------------------------------------------------------
# ActivatorModelManager.active
# ---------------------------------------------------------------------------

def test_active_filters_by_status_1():
    manager = ActivatorModelManager()
    mock_qs = MagicMock()
    with patch.object(_FakeQuerySetManager, "get_queryset", return_value=mock_qs):
        result = manager.active()
    mock_qs.filter.assert_called_once_with(status=1)
    assert result is mock_qs.filter.return_value


def test_active_returns_queryset_result():
    manager = ActivatorModelManager()
    mock_qs = MagicMock()
    mock_filtered = MagicMock()
    mock_qs.filter.return_value = mock_filtered
    with patch.object(_FakeQuerySetManager, "get_queryset", return_value=mock_qs):
        result = manager.active()
    assert result is mock_filtered


# ---------------------------------------------------------------------------
# ActivatorModelManager.inactive
# ---------------------------------------------------------------------------

def test_inactive_filters_by_status_0():
    manager = ActivatorModelManager()
    mock_qs = MagicMock()
    with patch.object(_FakeQuerySetManager, "get_queryset", return_value=mock_qs):
        result = manager.inactive()
    mock_qs.filter.assert_called_once_with(status=0)
    assert result is mock_qs.filter.return_value


def test_inactive_returns_queryset_result():
    manager = ActivatorModelManager()
    mock_qs = MagicMock()
    mock_filtered = MagicMock()
    mock_qs.filter.return_value = mock_filtered
    with patch.object(_FakeQuerySetManager, "get_queryset", return_value=mock_qs):
        result = manager.inactive()
    assert result is mock_filtered


# ---------------------------------------------------------------------------
# ActivatorModel.save
# ---------------------------------------------------------------------------

def test_save_sets_activate_date_when_none():
    model = ActivatorModel()
    model.activate_date = None
    fixed_now = datetime.datetime(2024, 1, 15, 12, 0, 0)
    with patch("django_extensions.mongodb.models.datetime") as mock_dt:
        mock_dt.datetime.now.return_value = fixed_now
        with patch.object(_FakeDocument, "save"):
            model.save()
    assert model.activate_date == fixed_now


def test_save_does_not_overwrite_existing_activate_date():
    model = ActivatorModel()
    existing = datetime.datetime(2023, 6, 1, 10, 0, 0)
    model.activate_date = existing
    with patch("django_extensions.mongodb.models.datetime") as mock_dt:
        with patch.object(_FakeDocument, "save"):
            model.save()
    mock_dt.datetime.now.assert_not_called()
    assert model.activate_date == existing


def test_save_calls_super_save():
    model = ActivatorModel()
    model.activate_date = datetime.datetime(2024, 1, 1)
    with patch.object(_FakeDocument, "save") as mock_super_save:
        model.save("arg", key="val")
    mock_super_save.assert_called_once_with("arg", key="val")


def test_save_calls_super_save_when_activate_date_was_none():
    model = ActivatorModel()
    model.activate_date = None
    with patch("django_extensions.mongodb.models.datetime") as mock_dt:
        mock_dt.datetime.now.return_value = datetime.datetime(2024, 1, 1)
        with patch.object(_FakeDocument, "save") as mock_super_save:
            model.save()
    mock_super_save.assert_called_once()
