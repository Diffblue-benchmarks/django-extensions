"""
Tests for django_extensions.management.commands.validate_templates module.
"""
import os
import tempfile
import pytest
from unittest.mock import patch, MagicMock

from django.core.management import call_command
from django.core.management.base import CommandError
from django.conf import settings

from django_extensions.management.commands.validate_templates import Command


@pytest.fixture
def templates_settings(settings):
    """Ensure TEMPLATES is configured."""
    if not hasattr(settings, "TEMPLATES") or not settings.TEMPLATES:
        settings.TEMPLATES = [
            {
                "BACKEND": "django.template.backends.django.DjangoTemplates",
                "DIRS": [],
                "APP_DIRS": False,
                "OPTIONS": {},
            }
        ]
    else:
        settings.TEMPLATES[0]["DIRS"] = []
    return settings


class TestIgnoreFilename:
    def test_ignores_ds_store(self):
        cmd = Command()
        assert cmd.ignore_filename(".DS_Store") is True

    def test_ignores_swp_file(self):
        cmd = Command()
        assert cmd.ignore_filename("somefile.swp") is True

    def test_ignores_tilde_file(self):
        cmd = Command()
        assert cmd.ignore_filename("somefile~") is True

    def test_does_not_ignore_normal_html(self):
        cmd = Command()
        assert cmd.ignore_filename("base.html") is False

    def test_ignores_with_full_path(self):
        cmd = Command()
        assert cmd.ignore_filename("/some/path/.DS_Store") is True

    def test_does_not_ignore_py_file(self):
        cmd = Command()
        assert cmd.ignore_filename("template.py") is False


@pytest.mark.django_db
class TestValidateTemplatesCommand:
    def test_add_arguments_no_apps(self, templates_settings):
        """--no-apps flag is accepted."""
        with patch("django_extensions.management.commands.validate_templates.get_template_setting", return_value=[]):
            call_command("validate_templates", "--no-apps")

    def test_add_arguments_break(self, templates_settings):
        """--break flag is accepted."""
        with patch("django_extensions.management.commands.validate_templates.get_template_setting", return_value=[]):
            call_command("validate_templates", "--break")

    def test_add_arguments_include(self, templates_settings):
        """--include flag accepts paths."""
        with tempfile.TemporaryDirectory() as tmpdir:
            with patch("django_extensions.management.commands.validate_templates.get_template_setting", return_value=[]):
                call_command("validate_templates", "--include", tmpdir, "--no-apps")

    def test_add_arguments_ignore_app(self, templates_settings):
        """--ignore-app flag is accepted."""
        with patch("django_extensions.management.commands.validate_templates.get_template_setting", return_value=[]):
            call_command("validate_templates", "--ignore-app", "django_extensions", "--no-apps")

    def test_handle_no_errors_empty_dirs(self, capsys, templates_settings):
        """With no template dirs and --no-apps, reports 0 errors."""
        with patch("django_extensions.management.commands.validate_templates.get_template_setting", return_value=[]):
            call_command("validate_templates", "--no-apps")
        captured = capsys.readouterr()
        assert "0 errors" in captured.out

    def test_handle_valid_template(self, capsys, templates_settings):
        """A valid template does not cause errors."""
        with tempfile.TemporaryDirectory() as tmpdir:
            template_file = os.path.join(tmpdir, "valid.html")
            with open(template_file, "w") as f:
                f.write("<html>Hello {{ name }}</html>")
            with patch("django_extensions.management.commands.validate_templates.get_template_setting", return_value=[tmpdir]):
                call_command("validate_templates", "--no-apps")
        captured = capsys.readouterr()
        assert "0 errors" in captured.out

    def test_handle_invalid_template_raises_command_error(self, templates_settings):
        """An invalid template raises CommandError."""
        with tempfile.TemporaryDirectory() as tmpdir:
            bad_template = os.path.join(tmpdir, "bad.html")
            with open(bad_template, "w") as f:
                f.write("{% invalid_tag %}")
            with patch("django_extensions.management.commands.validate_templates.get_template_setting", return_value=[tmpdir]):
                with pytest.raises(CommandError, match="errors found"):
                    call_command("validate_templates", "--no-apps")

    def test_handle_break_on_first_error(self, templates_settings):
        """--break raises CommandError with 'Errors found' message."""
        with tempfile.TemporaryDirectory() as tmpdir:
            bad_template = os.path.join(tmpdir, "bad.html")
            with open(bad_template, "w") as f:
                f.write("{% invalid_tag %}")
            with patch("django_extensions.management.commands.validate_templates.get_template_setting", return_value=[tmpdir]):
                with pytest.raises(CommandError, match="Errors found"):
                    call_command("validate_templates", "--no-apps", "--break")

    def test_handle_skips_ignored_filenames(self, capsys, templates_settings):
        """Files matching ignore patterns are skipped without errors."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Create a file with invalid template content but ignored name
            swp_file = os.path.join(tmpdir, "bad.swp")
            with open(swp_file, "w") as f:
                f.write("{% invalid_tag %}")
            with patch("django_extensions.management.commands.validate_templates.get_template_setting", return_value=[tmpdir]):
                call_command("validate_templates", "--no-apps")
        captured = capsys.readouterr()
        assert "0 errors" in captured.out

    def test_handle_verbosity_prints_filepath(self, capsys, templates_settings):
        """With verbosity > 1, file paths are printed."""
        with tempfile.TemporaryDirectory() as tmpdir:
            template_file = os.path.join(tmpdir, "shown.html")
            with open(template_file, "w") as f:
                f.write("<p>Hi</p>")
            with patch("django_extensions.management.commands.validate_templates.get_template_setting", return_value=[tmpdir]):
                call_command("validate_templates", "--no-apps", verbosity=2)
        captured = capsys.readouterr()
        assert "shown.html" in captured.out

    def test_handle_uses_validate_templates_ignores_setting(self, templates_settings):
        """VALIDATE_TEMPLATES_IGNORES setting overrides default ignores."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # This file would normally be processed but we add it to ignores
            template_file = os.path.join(tmpdir, "custom_ignored.html")
            with open(template_file, "w") as f:
                f.write("{% invalid_tag %}")
            templates_settings.VALIDATE_TEMPLATES_IGNORES = {"custom_ignored.html"}
            with patch("django_extensions.management.commands.validate_templates.get_template_setting", return_value=[tmpdir]):
                # Should not raise because the file is ignored
                call_command("validate_templates", "--no-apps")
            del templates_settings.VALIDATE_TEMPLATES_IGNORES

    def test_handle_include_adds_template_dir(self, capsys, templates_settings):
        """--include adds the specified dir to template dirs."""
        with tempfile.TemporaryDirectory() as tmpdir:
            template_file = os.path.join(tmpdir, "included.html")
            with open(template_file, "w") as f:
                f.write("<p>included</p>")
            with patch("django_extensions.management.commands.validate_templates.get_template_setting", return_value=[]):
                call_command("validate_templates", "--no-apps", "--include", tmpdir, verbosity=2)
        captured = capsys.readouterr()
        assert "included.html" in captured.out

    def test_handle_ignore_app_skips_app(self, templates_settings):
        """--ignore-app skips the specified app when scanning templates."""
        with patch("django_extensions.management.commands.validate_templates.get_template_setting", return_value=[]):
            # Should not raise
            call_command("validate_templates", "--ignore-app", "django_extensions")

    def test_handle_extra_template_dirs_setting(self, capsys, templates_settings):
        """VALIDATE_TEMPLATES_EXTRA_TEMPLATE_DIRS setting adds extra dirs."""
        with tempfile.TemporaryDirectory() as tmpdir:
            template_file = os.path.join(tmpdir, "extra.html")
            with open(template_file, "w") as f:
                f.write("<p>extra</p>")
            templates_settings.VALIDATE_TEMPLATES_EXTRA_TEMPLATE_DIRS = [tmpdir]
            with patch("django_extensions.management.commands.validate_templates.get_template_setting", return_value=[]):
                call_command("validate_templates", "--no-apps", verbosity=2)
            del templates_settings.VALIDATE_TEMPLATES_EXTRA_TEMPLATE_DIRS
        captured = capsys.readouterr()
        assert "extra.html" in captured.out
