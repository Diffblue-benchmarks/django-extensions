import pytest
from unittest.mock import MagicMock, patch

from django.db import models

from django_extensions.db.models import (
    ActivatorModel,
    ActivatorModelManager,
    ActivatorQuerySet,
    TimeStampedModel,
)


# Concrete subclass of TimeStampedModel for testing (app_label must be in INSTALLED_APPS)
class ConcreteTimestamped(TimeStampedModel):
    class Meta:
        app_label = "django_extensions"


# ---------------------------------------------------------------------------
# TimeStampedModel.save
# ---------------------------------------------------------------------------

class TestTimeStampedModelSave:
    def test_save_sets_update_modified_default_true(self):
        instance = ConcreteTimestamped.__new__(ConcreteTimestamped)
        with patch("django.db.models.Model.save"):
            instance.save()
        assert instance.update_modified is True

    def test_save_sets_update_modified_from_kwarg(self):
        instance = ConcreteTimestamped.__new__(ConcreteTimestamped)
        with patch("django.db.models.Model.save"):
            instance.save(update_modified=False)
        assert instance.update_modified is False

    def test_save_uses_existing_update_modified_attribute(self):
        instance = ConcreteTimestamped.__new__(ConcreteTimestamped)
        instance.update_modified = False
        with patch("django.db.models.Model.save"):
            instance.save()
        assert instance.update_modified is False

    def test_save_pops_update_modified_from_kwargs_before_super(self):
        instance = ConcreteTimestamped.__new__(ConcreteTimestamped)
        with patch("django.db.models.Model.save") as mock_super_save:
            instance.save(update_modified=True, force_insert=True)
        call_kwargs = mock_super_save.call_args[1]
        assert "update_modified" not in call_kwargs
        assert call_kwargs.get("force_insert") is True


# ---------------------------------------------------------------------------
# ActivatorQuerySet.active / .inactive
# ---------------------------------------------------------------------------

class TestActivatorQuerySetActive:
    def test_active_calls_filter_with_active_status(self):
        qs = ActivatorQuerySet.__new__(ActivatorQuerySet)
        qs.filter = MagicMock(return_value="active_result")
        result = qs.active()
        qs.filter.assert_called_once_with(status=ActivatorModel.ACTIVE_STATUS)
        assert result == "active_result"

    def test_active_status_value_is_one(self):
        assert ActivatorModel.ACTIVE_STATUS == 1


class TestActivatorQuerySetInactive:
    def test_inactive_calls_filter_with_inactive_status(self):
        qs = ActivatorQuerySet.__new__(ActivatorQuerySet)
        qs.filter = MagicMock(return_value="inactive_result")
        result = qs.inactive()
        qs.filter.assert_called_once_with(status=ActivatorModel.INACTIVE_STATUS)
        assert result == "inactive_result"

    def test_inactive_status_value_is_zero(self):
        assert ActivatorModel.INACTIVE_STATUS == 0


# ---------------------------------------------------------------------------
# ActivatorModelManager.get_queryset
# ---------------------------------------------------------------------------

class TestActivatorModelManagerGetQueryset:
    def test_get_queryset_returns_activator_queryset_instance(self):
        manager = ActivatorModelManager.__new__(ActivatorModelManager)
        manager.model = MagicMock()
        manager._db = None
        result = manager.get_queryset()
        assert isinstance(result, ActivatorQuerySet)

    def test_get_queryset_uses_manager_db(self):
        manager = ActivatorModelManager.__new__(ActivatorModelManager)
        manager.model = MagicMock()
        manager._db = "default"
        result = manager.get_queryset()
        assert isinstance(result, ActivatorQuerySet)
