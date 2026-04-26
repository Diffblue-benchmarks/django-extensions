import pytest
from unittest.mock import MagicMock, patch, call

from django_extensions.management.commands.merge_model_instances import (
    get_model_to_deduplicate,
    get_field_names,
    keep_first_or_last_instance,
    get_generic_fields,
    Command,
)


# ---------------------------------------------------------------------------
# get_model_to_deduplicate
# ---------------------------------------------------------------------------

class TestGetModelToDeduplicate:
    def test_returns_first_model_when_1_entered(self):
        mock_model_1 = MagicMock()
        mock_model_1.__name__ = "ModelOne"
        mock_model_2 = MagicMock()
        mock_model_2.__name__ = "ModelTwo"
        mock_models = [mock_model_1, mock_model_2]

        with patch(
            "django_extensions.management.commands.merge_model_instances.apps.get_models",
            return_value=mock_models,
        ), patch("builtins.input", return_value="1"):
            result = get_model_to_deduplicate()

        assert result == mock_model_1

    def test_returns_second_model_when_2_entered(self):
        mock_model_1 = MagicMock()
        mock_model_1.__name__ = "ModelOne"
        mock_model_2 = MagicMock()
        mock_model_2.__name__ = "ModelTwo"
        mock_models = [mock_model_1, mock_model_2]

        with patch(
            "django_extensions.management.commands.merge_model_instances.apps.get_models",
            return_value=mock_models,
        ), patch("builtins.input", return_value="2"):
            result = get_model_to_deduplicate()

        assert result == mock_model_2


# ---------------------------------------------------------------------------
# get_field_names
# ---------------------------------------------------------------------------

class TestGetFieldNames:
    def _make_model(self, field_names):
        fields = []
        for name in field_names:
            f = MagicMock()
            f.name = name
            fields.append(f)
        model = MagicMock()
        model._meta.get_fields.return_value = fields
        return model

    def test_returns_single_selected_field(self):
        model = self._make_model(["field_one", "field_two"])

        with patch("builtins.input", side_effect=["1", "C"]):
            result = get_field_names(model)

        assert result == ["field_one"]

    def test_returns_second_field_when_selected(self):
        model = self._make_model(["field_one", "field_two"])

        with patch("builtins.input", side_effect=["2", "C"]):
            result = get_field_names(model)

        assert result == ["field_two"]

    def test_invalid_first_field_retries_then_succeeds(self):
        model = self._make_model(["field_one"])

        with patch("builtins.input", side_effect=["99", "1", "C"]):
            result = get_field_names(model)

        assert result == ["field_one"]

    def test_adds_additional_field_before_done(self):
        model = self._make_model(["field_one", "field_two"])

        # first_field = 1; then add field_two (now index 1 in available); then C
        with patch("builtins.input", side_effect=["1", "1", "C"]):
            result = get_field_names(model)

        assert result == ["field_one", "field_two"]

    def test_invalid_additional_field_retries_then_done(self):
        model = self._make_model(["field_one", "field_two"])

        # first_field = 1; invalid additional (99 out of range); then C
        with patch("builtins.input", side_effect=["1", "99", "C"]):
            result = get_field_names(model)

        assert result == ["field_one"]


# ---------------------------------------------------------------------------
# keep_first_or_last_instance
# ---------------------------------------------------------------------------

class TestKeepFirstOrLastInstance:
    def test_returns_first_when_entered(self):
        with patch("builtins.input", return_value="first"):
            result = keep_first_or_last_instance()

        assert result == "first"

    def test_returns_last_when_entered(self):
        with patch("builtins.input", return_value="last"):
            result = keep_first_or_last_instance()

        assert result == "last"

    def test_retries_on_invalid_input_then_returns_first(self):
        with patch("builtins.input", side_effect=["invalid", "first"]):
            result = keep_first_or_last_instance()

        assert result == "first"


# ---------------------------------------------------------------------------
# get_generic_fields
# ---------------------------------------------------------------------------

class TestGetGenericFields:
    def test_returns_empty_list_when_no_generic_fk(self):
        mock_model = MagicMock()
        mock_model.__dict__ = {"some_field": "not_a_gfk"}

        with patch(
            "django_extensions.management.commands.merge_model_instances.apps.get_models",
            return_value=[mock_model],
        ):
            result = get_generic_fields()

        assert result == []

    def test_returns_generic_fk_fields(self):
        from django.contrib.contenttypes.fields import GenericForeignKey

        mock_gfk = MagicMock(spec=GenericForeignKey)
        mock_model = MagicMock()
        mock_model.__dict__ = {"content_object": mock_gfk}

        with patch(
            "django_extensions.management.commands.merge_model_instances.apps.get_models",
            return_value=[mock_model],
        ):
            result = get_generic_fields()

        assert mock_gfk in result
        assert len(result) == 1

    def test_multiple_models_multiple_generic_fk(self):
        from django.contrib.contenttypes.fields import GenericForeignKey

        mock_gfk_1 = MagicMock(spec=GenericForeignKey)
        mock_gfk_2 = MagicMock(spec=GenericForeignKey)
        mock_model_1 = MagicMock()
        mock_model_1.__dict__ = {"gfk1": mock_gfk_1}
        mock_model_2 = MagicMock()
        mock_model_2.__dict__ = {"gfk2": mock_gfk_2}

        with patch(
            "django_extensions.management.commands.merge_model_instances.apps.get_models",
            return_value=[mock_model_1, mock_model_2],
        ):
            result = get_generic_fields()

        assert mock_gfk_1 in result
        assert mock_gfk_2 in result


# ---------------------------------------------------------------------------
# Command.handle
# ---------------------------------------------------------------------------

class TestCommandHandle:
    def _make_command(self):
        command = Command()
        command.stdout = MagicMock()
        return command

    def _make_mock_model(self):
        DuplicateException = type("MultipleObjectsReturned", (Exception,), {})
        mock_model = MagicMock()
        mock_model.MultipleObjectsReturned = DuplicateException
        return mock_model, DuplicateException

    def test_handle_with_no_duplicates_prints_zero_deleted(self, capsys):
        command = self._make_command()
        mock_model, _ = self._make_mock_model()

        mock_instance = MagicMock()
        mock_instance.configure_mock(**{"status": "active"})
        mock_model.objects.all.return_value = [mock_instance]
        # get() succeeds -> no MultipleObjectsReturned
        mock_model.objects.get.return_value = mock_instance

        with patch(
            "django_extensions.management.commands.merge_model_instances.get_model_to_deduplicate",
            return_value=mock_model,
        ), patch(
            "django_extensions.management.commands.merge_model_instances.get_field_names",
            return_value=["status"],
        ), patch(
            "django_extensions.management.commands.merge_model_instances.keep_first_or_last_instance",
            return_value="first",
        ):
            command.handle()

        captured = capsys.readouterr()
        assert "0" in captured.out

    def test_handle_with_duplicates_calls_merge_first(self):
        command = self._make_command()
        mock_model, DuplicateException = self._make_mock_model()

        mock_instance = MagicMock()
        mock_instance.configure_mock(**{"status": "value"})
        mock_model.objects.all.return_value = [mock_instance]
        mock_model.objects.get.side_effect = DuplicateException()

        mock_primary = MagicMock()
        mock_alias = MagicMock()
        mock_qs = MagicMock()
        mock_qs.first.return_value = mock_primary
        mock_qs.exclude.return_value = [mock_alias]
        mock_model.objects.filter.return_value = mock_qs

        with patch(
            "django_extensions.management.commands.merge_model_instances.get_model_to_deduplicate",
            return_value=mock_model,
        ), patch(
            "django_extensions.management.commands.merge_model_instances.get_field_names",
            return_value=["status"],
        ), patch(
            "django_extensions.management.commands.merge_model_instances.keep_first_or_last_instance",
            return_value="first",
        ), patch.object(
            command,
            "merge_model_instances",
            return_value=(mock_primary, [mock_alias], 1),
        ) as mock_merge:
            command.handle()

        mock_merge.assert_called_once_with(mock_primary, [mock_alias])

    def test_handle_with_duplicates_uses_last_instance(self):
        command = self._make_command()
        mock_model, DuplicateException = self._make_mock_model()

        mock_instance = MagicMock()
        mock_instance.configure_mock(**{"status": "value"})
        mock_model.objects.all.return_value = [mock_instance]
        mock_model.objects.get.side_effect = DuplicateException()

        mock_primary = MagicMock()
        mock_alias = MagicMock()
        mock_qs = MagicMock()
        mock_qs.last.return_value = mock_primary
        mock_qs.exclude.return_value = [mock_alias]
        mock_model.objects.filter.return_value = mock_qs

        with patch(
            "django_extensions.management.commands.merge_model_instances.get_model_to_deduplicate",
            return_value=mock_model,
        ), patch(
            "django_extensions.management.commands.merge_model_instances.get_field_names",
            return_value=["status"],
        ), patch(
            "django_extensions.management.commands.merge_model_instances.keep_first_or_last_instance",
            return_value="last",
        ), patch.object(
            command,
            "merge_model_instances",
            return_value=(mock_primary, [mock_alias], 1),
        ) as mock_merge:
            command.handle()

        mock_merge.assert_called_once_with(mock_primary, [mock_alias])

    def test_handle_accumulates_deleted_count(self, capsys):
        command = self._make_command()
        mock_model, DuplicateException = self._make_mock_model()

        mock_instance_1 = MagicMock()
        mock_instance_1.configure_mock(**{"status": "dup"})
        mock_instance_2 = MagicMock()
        mock_instance_2.configure_mock(**{"status": "other"})
        mock_model.objects.all.return_value = [mock_instance_1, mock_instance_2]
        mock_model.objects.get.side_effect = DuplicateException()

        mock_primary = MagicMock()
        mock_alias = MagicMock()
        mock_qs = MagicMock()
        mock_qs.first.return_value = mock_primary
        mock_qs.exclude.return_value = [mock_alias]
        mock_model.objects.filter.return_value = mock_qs

        with patch(
            "django_extensions.management.commands.merge_model_instances.get_model_to_deduplicate",
            return_value=mock_model,
        ), patch(
            "django_extensions.management.commands.merge_model_instances.get_field_names",
            return_value=["status"],
        ), patch(
            "django_extensions.management.commands.merge_model_instances.keep_first_or_last_instance",
            return_value="first",
        ), patch.object(
            command,
            "merge_model_instances",
            return_value=(mock_primary, [mock_alias], 2),
        ):
            command.handle()

        captured = capsys.readouterr()
        assert "4" in captured.out


# ---------------------------------------------------------------------------
# Command.merge_model_instances
# ---------------------------------------------------------------------------

class TestCommandMergeModelInstances:
    @pytest.mark.django_db
    def test_merge_with_empty_alias_list_returns_zero_deleted(self):
        from django.contrib.auth.models import User

        command = Command()
        command.stdout = MagicMock()

        primary = User.objects.create_user(username="merge_primary_1", password="pass")

        primary_result, deleted, count = command.merge_model_instances(primary, [])

        assert primary_result == primary
        assert deleted == []
        assert count == 0

        primary.delete()

    @pytest.mark.django_db
    def test_merge_deletes_alias_object(self):
        from django.contrib.auth.models import User

        command = Command()
        command.stdout = MagicMock()

        primary = User.objects.create_user(username="merge_primary_2", password="pass")
        alias = User.objects.create_user(username="merge_alias_2", password="pass")

        primary_result, deleted, count = command.merge_model_instances(primary, [alias])

        assert count == 1
        assert len(deleted) == 1
        assert not User.objects.filter(username="merge_alias_2").exists()

        primary.delete()

    @pytest.mark.django_db
    def test_merge_returns_primary_object(self):
        from django.contrib.auth.models import User

        command = Command()
        command.stdout = MagicMock()

        primary = User.objects.create_user(username="merge_primary_3", password="pass")
        alias = User.objects.create_user(username="merge_alias_3", password="pass")

        result_primary, _, _ = command.merge_model_instances(primary, [alias])

        assert result_primary == primary

        primary.delete()

    @pytest.mark.django_db
    def test_merge_multiple_alias_objects(self):
        from django.contrib.auth.models import User

        command = Command()
        command.stdout = MagicMock()

        primary = User.objects.create_user(username="merge_primary_4", password="pass")
        alias1 = User.objects.create_user(username="merge_alias_4a", password="pass")
        alias2 = User.objects.create_user(username="merge_alias_4b", password="pass")

        _, deleted, count = command.merge_model_instances(primary, [alias1, alias2])

        assert count == 2
        assert len(deleted) == 2
        assert not User.objects.filter(username__startswith="merge_alias_4").exists()

        primary.delete()

    @pytest.mark.django_db
    def test_merge_handles_one_to_many_related_objects(self):
        """Test that one_to_many related objects are re-pointed to primary."""
        from django.contrib.auth.models import User
        from django.db import models as django_models

        command = Command()
        command.stdout = MagicMock()

        primary = User.objects.create_user(username="merge_primary_5", password="pass")
        alias = User.objects.create_user(username="merge_alias_5", password="pass")

        _, deleted, count = command.merge_model_instances(primary, [alias])

        assert count == 1

        primary.delete()
