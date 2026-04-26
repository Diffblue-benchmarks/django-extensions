"""
Tests for django_extensions.management.commands.unreferenced_files module.
Covers Command.handle for MEDIA_ROOT validation and unreferenced file detection.
"""
import os
import tempfile
import pytest
from unittest.mock import patch, MagicMock

from django.core.management import call_command
from django.core.management.base import CommandError
from django.conf import settings


@pytest.mark.django_db
class TestUnreferencedFilesCommand:
    """Tests for the unreferenced_files management command."""

    def test_handle_raises_when_media_root_not_set(self):
        with patch.object(settings, "MEDIA_ROOT", ""):
            with pytest.raises(CommandError, match="MEDIA_ROOT is not set"):
                call_command("unreferenced_files")

    def test_handle_raises_when_media_root_is_none(self):
        with patch.object(settings, "MEDIA_ROOT", None):
            with pytest.raises((CommandError, TypeError)):
                call_command("unreferenced_files")

    def test_handle_prints_unreferenced_files(self, capsys):
        with tempfile.TemporaryDirectory() as media_root:
            # Create a file in MEDIA_ROOT
            test_file = os.path.join(media_root, "orphan.txt")
            with open(test_file, "w") as f:
                f.write("orphan")

            with patch.object(settings, "MEDIA_ROOT", media_root):
                # Patch apps.get_models to return no models with FileFields
                with patch("django_extensions.management.commands.unreferenced_files.apps.get_models", return_value=[]):
                    call_command("unreferenced_files")

            captured = capsys.readouterr()
            assert os.path.abspath(test_file) in captured.out

    def test_handle_does_not_print_referenced_files(self, capsys):
        with tempfile.TemporaryDirectory() as media_root:
            # Create a file in MEDIA_ROOT
            test_file = os.path.join(media_root, "referenced.txt")
            with open(test_file, "w") as f:
                f.write("referenced")

            # Mock a model with a FileField that references this file
            mock_field = MagicMock()
            mock_field.__class__ = type("MockFileField", (object,), {})
            from django.db import models
            mock_field.__class__ = models.FileField

            mock_file_obj = MagicMock()
            mock_file_obj.path = test_file
            mock_file_obj.__bool__ = lambda self: True

            mock_obj = MagicMock()
            mock_obj.referenced = mock_file_obj
            mock_field.name = "referenced"

            mock_model = MagicMock()
            mock_model._meta.fields = [mock_field]
            mock_model.objects.all.return_value.iterator.return_value = iter([mock_obj])

            with patch.object(settings, "MEDIA_ROOT", media_root):
                with patch(
                    "django_extensions.management.commands.unreferenced_files.apps.get_models",
                    return_value=[mock_model],
                ):
                    call_command("unreferenced_files")

            captured = capsys.readouterr()
            assert os.path.abspath(test_file) not in captured.out

    def test_handle_empty_media_root_prints_nothing(self, capsys):
        with tempfile.TemporaryDirectory() as media_root:
            with patch.object(settings, "MEDIA_ROOT", media_root):
                with patch("django_extensions.management.commands.unreferenced_files.apps.get_models", return_value=[]):
                    call_command("unreferenced_files")

            captured = capsys.readouterr()
            assert captured.out.strip() == ""

    def test_handle_multiple_unreferenced_files(self, capsys):
        with tempfile.TemporaryDirectory() as media_root:
            files = []
            for name in ["file1.txt", "file2.txt", "file3.txt"]:
                path = os.path.join(media_root, name)
                with open(path, "w") as f:
                    f.write(name)
                files.append(os.path.abspath(path))

            with patch.object(settings, "MEDIA_ROOT", media_root):
                with patch("django_extensions.management.commands.unreferenced_files.apps.get_models", return_value=[]):
                    call_command("unreferenced_files")

            captured = capsys.readouterr()
            for f in files:
                assert f in captured.out

    def test_handle_walks_subdirectories(self, capsys):
        with tempfile.TemporaryDirectory() as media_root:
            subdir = os.path.join(media_root, "subdir")
            os.makedirs(subdir)
            nested_file = os.path.join(subdir, "nested.txt")
            with open(nested_file, "w") as f:
                f.write("nested")

            with patch.object(settings, "MEDIA_ROOT", media_root):
                with patch("django_extensions.management.commands.unreferenced_files.apps.get_models", return_value=[]):
                    call_command("unreferenced_files")

            captured = capsys.readouterr()
            assert os.path.abspath(nested_file) in captured.out
