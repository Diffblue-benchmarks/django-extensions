"""
Tests for django_extensions.management.commands.find_template module.
Covers Command.handle_label for both found and not-found template paths.
"""
import sys
import pytest
from io import StringIO
from unittest.mock import MagicMock, patch

from django.core.management import call_command
from django.template import TemplateDoesNotExist


@pytest.mark.django_db
class TestFindTemplateCommand:
    """Tests for the find_template management command's handle_label method."""

    def _make_command(self):
        from django_extensions.management.commands.find_template import Command
        from django.core.management.color import no_style
        cmd = Command()
        cmd.style = no_style()
        return cmd

    def test_handle_label_template_found_writes_to_stdout(self):
        cmd = self._make_command()
        mock_template = MagicMock()
        mock_template.template.name = "myapp/base.html"

        with patch("django_extensions.management.commands.find_template.loader.get_template", return_value=mock_template):
            with patch.object(sys.stdout, "write") as mock_write:
                cmd.handle_label("myapp/base.html")

        mock_write.assert_called_once_with("myapp/base.html")

    def test_handle_label_template_not_found_writes_to_stderr(self):
        cmd = self._make_command()

        with patch(
            "django_extensions.management.commands.find_template.loader.get_template",
            side_effect=TemplateDoesNotExist("missing.html"),
        ):
            with patch.object(sys.stderr, "write") as mock_write:
                cmd.handle_label("missing.html")

        mock_write.assert_called_once_with("No template found\n")

    def test_handle_label_template_not_found_does_not_write_to_stdout(self):
        cmd = self._make_command()

        with patch(
            "django_extensions.management.commands.find_template.loader.get_template",
            side_effect=TemplateDoesNotExist("missing.html"),
        ):
            with patch.object(sys.stdout, "write") as mock_stdout:
                with patch.object(sys.stderr, "write"):
                    cmd.handle_label("missing.html")

        mock_stdout.assert_not_called()

    def test_handle_label_template_found_does_not_write_to_stderr(self):
        cmd = self._make_command()
        mock_template = MagicMock()
        mock_template.template.name = "myapp/index.html"

        with patch("django_extensions.management.commands.find_template.loader.get_template", return_value=mock_template):
            with patch.object(sys.stderr, "write") as mock_stderr:
                with patch.object(sys.stdout, "write"):
                    cmd.handle_label("myapp/index.html")

        mock_stderr.assert_not_called()
