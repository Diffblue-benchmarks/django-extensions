"""
Unit tests for django_extensions.management.commands.delete_squashed_migrations
"""
import argparse
import io
from unittest.mock import MagicMock, mock_open, patch

import pytest

from django.core.management.base import CommandError
from django.db.migrations.loader import AmbiguityError

from django_extensions.management.commands.delete_squashed_migrations import (
    Command,
    py_from_pyc,
)


class TestPyFromPyc:
    def test_converts_pyc_to_py(self):
        assert py_from_pyc("foo/bar.pyc") == "foo/bar.py"

    def test_handles_simple_filename(self):
        assert py_from_pyc("migration.pyc") == "migration.py"

    def test_handles_deep_path(self):
        assert py_from_pyc("/some/deep/path/file.pyc") == "/some/deep/path/file.py"


class TestAddArguments:
    def test_app_label_required(self):
        command = Command()
        parser = argparse.ArgumentParser()
        command.add_arguments(parser)
        args = parser.parse_args(["myapp"])
        assert args.app_label == "myapp"

    def test_squashed_migration_name_defaults_to_none(self):
        command = Command()
        parser = argparse.ArgumentParser()
        command.add_arguments(parser)
        args = parser.parse_args(["myapp"])
        assert args.squashed_migration_name is None

    def test_squashed_migration_name_optional_positional(self):
        command = Command()
        parser = argparse.ArgumentParser()
        command.add_arguments(parser)
        args = parser.parse_args(["myapp", "0001_squashed"])
        assert args.squashed_migration_name == "0001_squashed"

    def test_noinput_sets_interactive_false(self):
        command = Command()
        parser = argparse.ArgumentParser()
        command.add_arguments(parser)
        args = parser.parse_args(["myapp", "--noinput"])
        assert args.interactive is False

    def test_no_input_flag_also_sets_interactive_false(self):
        command = Command()
        parser = argparse.ArgumentParser()
        command.add_arguments(parser)
        args = parser.parse_args(["myapp", "--no-input"])
        assert args.interactive is False

    def test_interactive_defaults_true(self):
        command = Command()
        parser = argparse.ArgumentParser()
        command.add_arguments(parser)
        args = parser.parse_args(["myapp"])
        assert args.interactive is True

    def test_dry_run_flag(self):
        command = Command()
        parser = argparse.ArgumentParser()
        command.add_arguments(parser)
        args = parser.parse_args(["myapp", "--dry-run"])
        assert args.dry_run is True

    def test_dry_run_defaults_false(self):
        command = Command()
        parser = argparse.ArgumentParser()
        command.add_arguments(parser)
        args = parser.parse_args(["myapp"])
        assert args.dry_run is False

    def test_database_defaults_to_default(self):
        command = Command()
        parser = argparse.ArgumentParser()
        command.add_arguments(parser)
        args = parser.parse_args(["myapp"])
        assert args.database == "default"

    def test_database_argument_custom(self):
        command = Command()
        parser = argparse.ArgumentParser()
        command.add_arguments(parser)
        args = parser.parse_args(["myapp", "--database", "secondary"])
        assert args.database == "secondary"


class TestConfirm:
    def test_non_interactive_returns_true(self):
        command = Command()
        command.interactive = False
        assert command.confirm() is True

    def test_interactive_yes_returns_true(self):
        command = Command()
        command.interactive = True
        with patch("builtins.input", return_value="y"):
            result = command.confirm()
        assert result is True

    def test_interactive_uppercase_yes_returns_true(self):
        command = Command()
        command.interactive = True
        with patch("builtins.input", return_value="Y"):
            result = command.confirm()
        assert result is True

    def test_interactive_no_returns_false(self):
        command = Command()
        command.interactive = True
        with patch("builtins.input", return_value="n"):
            result = command.confirm()
        assert result is False

    def test_interactive_empty_input_defaults_to_no(self):
        command = Command()
        command.interactive = True
        with patch("builtins.input", return_value=""):
            result = command.confirm()
        assert result is False


class TestFindMigration:
    def test_find_migration_success(self):
        command = Command()
        loader = MagicMock()
        migration = MagicMock()
        loader.get_migration_by_prefix.return_value = migration
        result = command.find_migration(loader, "myapp", "0001")
        assert result is migration

    def test_find_migration_ambiguity_raises_command_error(self):
        command = Command()
        loader = MagicMock()
        loader.get_migration_by_prefix.side_effect = AmbiguityError
        with pytest.raises(CommandError, match="More than one migration matches"):
            command.find_migration(loader, "myapp", "0001")

    def test_find_migration_key_error_raises_command_error(self):
        command = Command()
        loader = MagicMock()
        loader.get_migration_by_prefix.side_effect = KeyError
        with pytest.raises(CommandError, match="Cannot find a migration matching"):
            command.find_migration(loader, "myapp", "0001")


class TestHandleCommand:
    def _make_command(self):
        command = Command()
        command.stdout = io.StringIO()
        command.stderr = io.StringIO()
        command.style = MagicMock()
        command.style.MIGRATE_HEADING.side_effect = lambda x: x
        return command

    def _options(self, **kwargs):
        opts = {
            "verbosity": 0,
            "interactive": False,
            "dry_run": False,
            "app_label": "myapp",
            "squashed_migration_name": None,
            "database": "default",
        }
        opts.update(kwargs)
        return opts

    def test_handle_raises_if_app_not_migrated(self):
        command = self._make_command()
        mock_loader = MagicMock()
        mock_loader.migrated_apps = set()
        with patch(
            "django_extensions.management.commands.delete_squashed_migrations.MigrationLoader",
            return_value=mock_loader,
        ):
            with pytest.raises(CommandError, match="does not have migrations"):
                command.handle(**self._options(app_label="nonexistent"))

    def test_handle_raises_if_named_migration_has_no_replaces(self):
        command = self._make_command()
        mock_loader = MagicMock()
        mock_loader.migrated_apps = {"myapp"}
        squashed_mig = MagicMock()
        squashed_mig.replaces = []
        squashed_mig.app_label = "myapp"
        squashed_mig.name = "0001_squashed"
        with patch(
            "django_extensions.management.commands.delete_squashed_migrations.MigrationLoader",
            return_value=mock_loader,
        ), patch.object(command, "find_migration", return_value=squashed_mig):
            with pytest.raises(CommandError, match="not a squashed migration"):
                command.handle(**self._options(squashed_migration_name="0001_squashed"))

    def test_handle_raises_if_no_squashed_migration_in_app(self):
        command = self._make_command()
        mock_loader = MagicMock()
        mock_loader.migrated_apps = {"myapp"}
        mig = MagicMock()
        mig.app_label = "myapp"
        mig.name = "0001_initial"
        mig.replaces = []
        mock_loader.graph.leaf_nodes.return_value = [("myapp", "0001_initial")]
        mock_loader.get_migration.return_value = mig
        mock_loader.graph.forwards_plan.return_value = [("myapp", "0001_initial")]
        with patch(
            "django_extensions.management.commands.delete_squashed_migrations.MigrationLoader",
            return_value=mock_loader,
        ):
            with pytest.raises(CommandError, match="Cannot find a squashed migration"):
                command.handle(**self._options())

    def test_handle_finds_squashed_migration_from_leaf_nodes(self, tmp_path):
        command = self._make_command()
        mock_loader = MagicMock()
        mock_loader.migrated_apps = {"myapp"}

        mig1 = MagicMock()
        mig1.app_label = "myapp"
        mig1.name = "0001_squashed"
        mig1.replaces = [("myapp", "0000_init")]

        mock_loader.graph.leaf_nodes.return_value = [("myapp", "0001_squashed")]
        mock_loader.get_migration.return_value = mig1
        mock_loader.graph.forwards_plan.return_value = [("myapp", "0001_squashed")]

        replaced_mig = MagicMock()
        mock_loader.disk_migrations = {("myapp", "0000_init"): replaced_mig}

        py_file = str(tmp_path / "0000_init.py")
        squashed_file = str(tmp_path / "0001_squashed.py")
        open(py_file, "w").close()
        with open(squashed_file, "w") as f:
            f.write("class Migration:\n    replaces = [('myapp', '0000_init')]\n")

        with patch(
            "django_extensions.management.commands.delete_squashed_migrations.MigrationLoader",
            return_value=mock_loader,
        ), patch(
            "inspect.getfile",
            side_effect=[py_file, squashed_file],
        ):
            command.handle(**self._options())

        assert not (tmp_path / "0000_init.py").exists()
        assert (tmp_path / "0001_squashed.py").exists()

    def test_handle_dry_run_does_not_delete_files(self, tmp_path):
        command = self._make_command()
        mock_loader = MagicMock()
        mock_loader.migrated_apps = {"myapp"}

        squashed_mig = MagicMock()
        squashed_mig.replaces = [("myapp", "0001_initial")]
        squashed_mig.app_label = "myapp"
        squashed_mig.name = "0002_squashed"

        replaced_mig = MagicMock()
        mock_loader.disk_migrations = {("myapp", "0001_initial"): replaced_mig}

        py_file = str(tmp_path / "0001_initial.py")
        squashed_file = str(tmp_path / "0002_squashed.py")
        open(py_file, "w").close()
        with open(squashed_file, "w") as f:
            f.write("class Migration:\n    replaces = [('myapp', '0001_initial')]\n")

        with patch(
            "django_extensions.management.commands.delete_squashed_migrations.MigrationLoader",
            return_value=mock_loader,
        ), patch.object(command, "find_migration", return_value=squashed_mig), patch(
            "inspect.getfile",
            side_effect=[py_file, squashed_file],
        ), patch(
            "os.remove"
        ) as mock_remove:
            command.handle(
                **self._options(dry_run=True, squashed_migration_name="0002_squashed")
            )
        mock_remove.assert_not_called()

    def test_handle_missing_disk_migration_logs_to_stderr(self, tmp_path):
        command = self._make_command()
        mock_loader = MagicMock()
        mock_loader.migrated_apps = {"myapp"}

        squashed_mig = MagicMock()
        squashed_mig.replaces = [("myapp", "0001_missing")]
        squashed_mig.app_label = "myapp"
        squashed_mig.name = "0002_squashed"

        mock_loader.disk_migrations = {}

        squashed_file = str(tmp_path / "0002_squashed.py")
        with open(squashed_file, "w") as f:
            f.write("class Migration:\n    replaces = [('myapp', '0001_missing')]\n")

        with patch(
            "django_extensions.management.commands.delete_squashed_migrations.MigrationLoader",
            return_value=mock_loader,
        ), patch.object(command, "find_migration", return_value=squashed_mig), patch(
            "inspect.getfile",
            return_value=squashed_file,
        ):
            command.handle(
                **self._options(verbosity=1, squashed_migration_name="0002_squashed")
            )

        assert "Couldn't find migration file" in command.stderr.getvalue()

    def test_handle_raises_if_replaces_not_found_in_file(self, tmp_path):
        command = self._make_command()
        mock_loader = MagicMock()
        mock_loader.migrated_apps = {"myapp"}

        squashed_mig = MagicMock()
        squashed_mig.replaces = [("myapp", "0001_initial")]
        squashed_mig.app_label = "myapp"
        squashed_mig.name = "0002_squashed"

        replaced_mig = MagicMock()
        mock_loader.disk_migrations = {("myapp", "0001_initial"): replaced_mig}

        py_file = str(tmp_path / "0001_initial.py")
        squashed_file = str(tmp_path / "0002_squashed.py")
        open(py_file, "w").close()
        # No replaces= in squashed file
        with open(squashed_file, "w") as f:
            f.write("class Migration:\n    pass\n")

        with patch(
            "django_extensions.management.commands.delete_squashed_migrations.MigrationLoader",
            return_value=mock_loader,
        ), patch.object(command, "find_migration", return_value=squashed_mig), patch(
            "inspect.getfile",
            side_effect=[py_file, squashed_file],
        ):
            with pytest.raises(CommandError, match="Couldn't find 'replaces ='"):
                command.handle(**self._options(squashed_migration_name="0002_squashed"))

    def test_handle_removes_replaces_from_squashed_file(self, tmp_path):
        command = self._make_command()
        mock_loader = MagicMock()
        mock_loader.migrated_apps = {"myapp"}

        squashed_mig = MagicMock()
        squashed_mig.replaces = [("myapp", "0001_initial")]
        squashed_mig.app_label = "myapp"
        squashed_mig.name = "0002_squashed"

        replaced_mig = MagicMock()
        mock_loader.disk_migrations = {("myapp", "0001_initial"): replaced_mig}

        py_file = str(tmp_path / "0001_initial.py")
        squashed_file = str(tmp_path / "0002_squashed.py")
        open(py_file, "w").close()
        with open(squashed_file, "w") as f:
            f.write("class Migration:\n    replaces = [('myapp', '0001_initial')]\n")

        with patch(
            "django_extensions.management.commands.delete_squashed_migrations.MigrationLoader",
            return_value=mock_loader,
        ), patch.object(command, "find_migration", return_value=squashed_mig), patch(
            "inspect.getfile",
            side_effect=[py_file, squashed_file],
        ):
            command.handle(**self._options(squashed_migration_name="0002_squashed"))

        content = squashed_file and open(squashed_file).read()
        assert "replaces" not in content

    def test_handle_pyc_file_also_queues_py_file(self, tmp_path):
        command = self._make_command()
        mock_loader = MagicMock()
        mock_loader.migrated_apps = {"myapp"}

        squashed_mig = MagicMock()
        squashed_mig.replaces = [("myapp", "0001_initial")]
        squashed_mig.app_label = "myapp"
        squashed_mig.name = "0002_squashed"

        replaced_mig = MagicMock()
        mock_loader.disk_migrations = {("myapp", "0001_initial"): replaced_mig}

        pyc_file = str(tmp_path / "0001_initial.pyc")
        py_file = str(tmp_path / "0001_initial.py")
        squashed_file = str(tmp_path / "0002_squashed.py")
        open(py_file, "w").close()
        with open(squashed_file, "w") as f:
            f.write("class Migration:\n    replaces = [('myapp', '0001_initial')]\n")

        removed_files = []

        def fake_remove(fn):
            removed_files.append(fn)

        with patch(
            "django_extensions.management.commands.delete_squashed_migrations.MigrationLoader",
            return_value=mock_loader,
        ), patch.object(command, "find_migration", return_value=squashed_mig), patch(
            "inspect.getfile",
            side_effect=[pyc_file, squashed_file],
        ), patch(
            "os.remove", side_effect=fake_remove
        ):
            command.handle(**self._options(squashed_migration_name="0002_squashed"))

        assert pyc_file in removed_files
        assert py_file in removed_files

    def test_handle_interactive_confirm_cancel_aborts(self, tmp_path):
        command = self._make_command()
        command.interactive = True
        mock_loader = MagicMock()
        mock_loader.migrated_apps = {"myapp"}

        squashed_mig = MagicMock()
        squashed_mig.replaces = [("myapp", "0001_initial")]
        squashed_mig.app_label = "myapp"
        squashed_mig.name = "0002_squashed"

        replaced_mig = MagicMock()
        mock_loader.disk_migrations = {("myapp", "0001_initial"): replaced_mig}

        py_file = str(tmp_path / "0001_initial.py")
        squashed_file = str(tmp_path / "0002_squashed.py")
        open(py_file, "w").close()
        with open(squashed_file, "w") as f:
            f.write("class Migration:\n    replaces = [('myapp', '0001_initial')]\n")

        with patch(
            "django_extensions.management.commands.delete_squashed_migrations.MigrationLoader",
            return_value=mock_loader,
        ), patch.object(command, "find_migration", return_value=squashed_mig), patch(
            "inspect.getfile",
            side_effect=[py_file, squashed_file],
        ), patch(
            "builtins.input", return_value="n"
        ), patch(
            "os.remove"
        ) as mock_remove:
            command.handle(
                **self._options(
                    interactive=True, squashed_migration_name="0002_squashed"
                )
            )

        mock_remove.assert_not_called()

    def test_handle_oserror_on_delete_logs_to_stderr(self, tmp_path):
        command = self._make_command()
        mock_loader = MagicMock()
        mock_loader.migrated_apps = {"myapp"}

        squashed_mig = MagicMock()
        squashed_mig.replaces = [("myapp", "0001_initial")]
        squashed_mig.app_label = "myapp"
        squashed_mig.name = "0002_squashed"

        replaced_mig = MagicMock()
        mock_loader.disk_migrations = {("myapp", "0001_initial"): replaced_mig}

        py_file = str(tmp_path / "0001_initial.py")
        squashed_file = str(tmp_path / "0002_squashed.py")
        with open(squashed_file, "w") as f:
            f.write("class Migration:\n    replaces = [('myapp', '0001_initial')]\n")

        with patch(
            "django_extensions.management.commands.delete_squashed_migrations.MigrationLoader",
            return_value=mock_loader,
        ), patch.object(command, "find_migration", return_value=squashed_mig), patch(
            "inspect.getfile",
            side_effect=[py_file, squashed_file],
        ), patch(
            "os.remove", side_effect=OSError("Permission denied")
        ):
            command.handle(
                **self._options(verbosity=1, squashed_migration_name="0002_squashed")
            )

        assert "Couldn't delete" in command.stderr.getvalue()
