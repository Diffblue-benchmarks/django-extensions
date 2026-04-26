import os
import tempfile
import pytest
from unittest.mock import patch, MagicMock

from django_extensions.management.commands.create_jobs import copy_template, Command


class TestCopyTemplate:
    def test_copies_template_files_to_destination(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            copy_template("jobs_template", tmpdir, verbosity=0)
            assert os.path.exists(os.path.join(tmpdir, "jobs", "sample.py"))

    def test_creates_subdirectories(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            copy_template("jobs_template", tmpdir, verbosity=0)
            assert os.path.isdir(os.path.join(tmpdir, "jobs", "daily"))
            assert os.path.isdir(os.path.join(tmpdir, "jobs", "hourly"))
            assert os.path.isdir(os.path.join(tmpdir, "jobs", "weekly"))

    def test_skips_existing_files(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            copy_template("jobs_template", tmpdir, verbosity=0)
            sample_path = os.path.join(tmpdir, "jobs", "sample.py")
            original_mtime = os.path.getmtime(sample_path)
            # Write something to detect if overwritten
            with open(sample_path, "w") as f:
                f.write("EXISTING")
            copy_template("jobs_template", tmpdir, verbosity=0)
            with open(sample_path) as f:
                content = f.read()
            assert content == "EXISTING"

    def test_verbosity_gt_1_prints_success_for_new_files(self, capsys):
        with tempfile.TemporaryDirectory() as tmpdir:
            copy_template("jobs_template", tmpdir, verbosity=2)
            captured = capsys.readouterr()
            assert "sample.py" in captured.out

    def test_verbosity_gt_1_prints_error_for_existing_files(self, capsys):
        with tempfile.TemporaryDirectory() as tmpdir:
            copy_template("jobs_template", tmpdir, verbosity=0)
            copy_template("jobs_template", tmpdir, verbosity=2)
            captured = capsys.readouterr()
            assert "already exists" in captured.out

    def test_skips_pyc_files(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            import django_extensions
            template_dir = os.path.join(django_extensions.__path__[0], "conf", "jobs_template")
            pyc_path = os.path.join(template_dir, "fake_module.pyc")
            try:
                with open(pyc_path, "w") as f:
                    f.write("pyc content")
                copy_template("jobs_template", tmpdir, verbosity=0)
                assert not os.path.exists(os.path.join(tmpdir, "fake_module.pyc"))
            finally:
                if os.path.exists(pyc_path):
                    os.remove(pyc_path)

    def test_handles_oserror_on_copymode(self, capsys):
        with tempfile.TemporaryDirectory() as tmpdir:
            with patch("shutil.copymode", side_effect=OSError("permission denied")):
                copy_template("jobs_template", tmpdir, verbosity=0)
            # Files should still be copied even if copymode fails
            assert os.path.exists(os.path.join(tmpdir, "jobs", "sample.py"))

    def test_oserror_writes_to_stderr(self):
        import sys
        from io import StringIO
        with tempfile.TemporaryDirectory() as tmpdir:
            stderr_capture = StringIO()
            with patch("shutil.copymode", side_effect=OSError("permission denied")):
                with patch.object(sys.stderr, "write") as mock_write:
                    copy_template("jobs_template", tmpdir, verbosity=0)
                    assert mock_write.called


class TestCommandHandleAppConfig:
    def test_handle_app_config_calls_copy_template(self):
        cmd = Command()
        app_mock = MagicMock()
        app_mock.path = "/fake/app/path"

        with patch("django_extensions.management.commands.create_jobs.copy_template") as mock_copy:
            cmd.handle_app_config(app_mock, verbosity=0)
            mock_copy.assert_called_once_with("jobs_template", "/fake/app/path", verbosity=0)

    def test_handle_app_config_passes_options(self):
        cmd = Command()
        app_mock = MagicMock()
        app_mock.path = "/some/path"

        with patch("django_extensions.management.commands.create_jobs.copy_template") as mock_copy:
            cmd.handle_app_config(app_mock, verbosity=2, extra_option="value")
            mock_copy.assert_called_once_with(
                "jobs_template", "/some/path", verbosity=2, extra_option="value"
            )
