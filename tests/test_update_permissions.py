import pytest
from io import StringIO
from unittest.mock import MagicMock, patch, call

from django_extensions.management.commands.update_permissions import Command


@pytest.fixture
def command():
    cmd = Command()
    cmd.stdout = StringIO()
    cmd.stderr = StringIO()
    cmd.style = MagicMock()
    cmd.style.SUCCESS = lambda x: x
    return cmd


def test_add_arguments_apps_option():
    cmd = Command()
    parser = MagicMock()
    cmd.add_arguments(parser)
    calls = [str(c) for c in parser.add_argument.call_args_list]
    assert any("--apps" in c for c in calls)


def test_add_arguments_create_only_option():
    cmd = Command()
    parser = MagicMock()
    cmd.add_arguments(parser)
    calls = [str(c) for c in parser.add_argument.call_args_list]
    assert any("--create-only" in c for c in calls)


def test_add_arguments_update_only_option():
    cmd = Command()
    parser = MagicMock()
    cmd.add_arguments(parser)
    calls = [str(c) for c in parser.add_argument.call_args_list]
    assert any("--update-only" in c for c in calls)


@pytest.mark.django_db
def test_handle_no_apps_uses_all_configs(command):
    mock_app = MagicMock()
    mock_app.get_models.return_value = []
    with patch("django_extensions.management.commands.update_permissions.django_apps") as mock_django_apps, \
         patch("django_extensions.management.commands.update_permissions.create_permissions"):
        mock_django_apps.get_app_configs.return_value = [mock_app]
        command.handle(apps=None, create_only=False, update_only=False, verbosity=1)
        mock_django_apps.get_app_configs.assert_called_once()


@pytest.mark.django_db
def test_handle_with_specific_apps(command):
    mock_app = MagicMock()
    mock_app.get_models.return_value = []
    with patch("django_extensions.management.commands.update_permissions.django_apps") as mock_django_apps, \
         patch("django_extensions.management.commands.update_permissions.create_permissions"):
        mock_django_apps.get_app_config.return_value = mock_app
        command.handle(apps="auth", create_only=False, update_only=False, verbosity=1)
        mock_django_apps.get_app_config.assert_called_once_with("auth")


@pytest.mark.django_db
def test_handle_create_only_calls_create_permissions(command):
    mock_app = MagicMock()
    mock_app.get_models.return_value = []
    with patch("django_extensions.management.commands.update_permissions.django_apps") as mock_django_apps, \
         patch("django_extensions.management.commands.update_permissions.create_permissions") as mock_create:
        mock_django_apps.get_app_configs.return_value = [mock_app]
        command.handle(apps=None, create_only=True, update_only=False, verbosity=1)
        mock_create.assert_called_once_with(mock_app, 1)


@pytest.mark.django_db
def test_handle_create_only_skips_update(command):
    mock_app = MagicMock()
    with patch("django_extensions.management.commands.update_permissions.django_apps") as mock_django_apps, \
         patch("django_extensions.management.commands.update_permissions.create_permissions"):
        mock_django_apps.get_app_configs.return_value = [mock_app]
        command.handle(apps=None, create_only=True, update_only=False, verbosity=1)
        mock_app.get_models.assert_not_called()


@pytest.mark.django_db
def test_handle_update_only_skips_create(command):
    mock_app = MagicMock()
    mock_app.get_models.return_value = []
    with patch("django_extensions.management.commands.update_permissions.django_apps") as mock_django_apps, \
         patch("django_extensions.management.commands.update_permissions.create_permissions") as mock_create:
        mock_django_apps.get_app_configs.return_value = [mock_app]
        command.handle(apps=None, create_only=False, update_only=True, verbosity=1)
        mock_create.assert_not_called()


@pytest.mark.django_db
def test_handle_update_only_iterates_models(command):
    mock_app = MagicMock()
    mock_app.get_models.return_value = []
    with patch("django_extensions.management.commands.update_permissions.django_apps") as mock_django_apps, \
         patch("django_extensions.management.commands.update_permissions.create_permissions"):
        mock_django_apps.get_app_configs.return_value = [mock_app]
        command.handle(apps=None, create_only=False, update_only=True, verbosity=1)
        mock_app.get_models.assert_called_once()


@pytest.mark.django_db
def test_handle_updates_permission_name_when_changed(command):
    mock_model = MagicMock()
    mock_model._meta = MagicMock()

    mock_app = MagicMock()
    mock_app.get_models.return_value = [mock_model]

    mock_content_type = MagicMock()
    mock_permission = MagicMock()
    mock_permission.name = "Old name"

    with patch("django_extensions.management.commands.update_permissions.django_apps") as mock_django_apps, \
         patch("django_extensions.management.commands.update_permissions.create_permissions"), \
         patch("django_extensions.management.commands.update_permissions.ContentType") as mock_ct, \
         patch("django_extensions.management.commands.update_permissions.Permission") as mock_perm_model, \
         patch("django_extensions.management.commands.update_permissions._get_all_permissions") as mock_get_perms:
        mock_django_apps.get_app_configs.return_value = [mock_app]
        mock_ct.objects.get_for_model.return_value = mock_content_type
        mock_get_perms.return_value = [("add_foo", "Can add foo")]
        mock_perm_model.objects.get.return_value = mock_permission

        command.handle(apps=None, create_only=False, update_only=False, verbosity=1)

        assert mock_permission.name == "Can add foo"
        mock_permission.save.assert_called_once()


@pytest.mark.django_db
def test_handle_skips_permission_when_not_found(command):
    mock_model = MagicMock()
    mock_model._meta = MagicMock()

    mock_app = MagicMock()
    mock_app.get_models.return_value = [mock_model]

    mock_content_type = MagicMock()

    with patch("django_extensions.management.commands.update_permissions.django_apps") as mock_django_apps, \
         patch("django_extensions.management.commands.update_permissions.create_permissions"), \
         patch("django_extensions.management.commands.update_permissions.ContentType") as mock_ct, \
         patch("django_extensions.management.commands.update_permissions.Permission") as mock_perm_model, \
         patch("django_extensions.management.commands.update_permissions._get_all_permissions") as mock_get_perms:
        mock_django_apps.get_app_configs.return_value = [mock_app]
        mock_ct.objects.get_for_model.return_value = mock_content_type
        mock_get_perms.return_value = [("add_foo", "Can add foo")]
        mock_perm_model.objects.get.side_effect = mock_perm_model.DoesNotExist

        # Should not raise
        command.handle(apps=None, create_only=False, update_only=False, verbosity=1)


@pytest.mark.django_db
def test_handle_no_save_when_name_unchanged(command):
    mock_model = MagicMock()
    mock_model._meta = MagicMock()

    mock_app = MagicMock()
    mock_app.get_models.return_value = [mock_model]

    mock_content_type = MagicMock()
    mock_permission = MagicMock()
    mock_permission.name = "Can add foo"

    with patch("django_extensions.management.commands.update_permissions.django_apps") as mock_django_apps, \
         patch("django_extensions.management.commands.update_permissions.create_permissions"), \
         patch("django_extensions.management.commands.update_permissions.ContentType") as mock_ct, \
         patch("django_extensions.management.commands.update_permissions.Permission") as mock_perm_model, \
         patch("django_extensions.management.commands.update_permissions._get_all_permissions") as mock_get_perms:
        mock_django_apps.get_app_configs.return_value = [mock_app]
        mock_ct.objects.get_for_model.return_value = mock_content_type
        mock_get_perms.return_value = [("add_foo", "Can add foo")]
        mock_perm_model.objects.get.return_value = mock_permission

        command.handle(apps=None, create_only=False, update_only=False, verbosity=1)

        mock_permission.save.assert_not_called()


@pytest.mark.django_db
def test_handle_verbose_output_on_permission_update(command):
    mock_model = MagicMock()
    mock_model._meta = MagicMock()

    mock_app = MagicMock()
    mock_app.get_models.return_value = [mock_model]

    mock_content_type = MagicMock()
    mock_permission = MagicMock()
    mock_permission.name = "Old name"

    with patch("django_extensions.management.commands.update_permissions.django_apps") as mock_django_apps, \
         patch("django_extensions.management.commands.update_permissions.create_permissions"), \
         patch("django_extensions.management.commands.update_permissions.ContentType") as mock_ct, \
         patch("django_extensions.management.commands.update_permissions.Permission") as mock_perm_model, \
         patch("django_extensions.management.commands.update_permissions._get_all_permissions") as mock_get_perms:
        mock_django_apps.get_app_configs.return_value = [mock_app]
        mock_ct.objects.get_for_model.return_value = mock_content_type
        mock_get_perms.return_value = [("add_foo", "Can add foo")]
        mock_perm_model.objects.get.return_value = mock_permission

        command.handle(apps=None, create_only=False, update_only=False, verbosity=2)

        command.stdout.seek(0)
        output = command.stdout.read()
        assert "Update permission" in output
