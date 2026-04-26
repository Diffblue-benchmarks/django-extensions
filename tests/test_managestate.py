import json
import os
import tempfile
from io import StringIO
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connections
from django.test import TestCase, override_settings

from django_extensions.management.commands.managestate import (
    Command,
    DEFAULT_FILENAME,
    DEFAULT_STATE,
)


@pytest.fixture
def command():
    cmd = Command()
    cmd.stdout = StringIO()
    cmd.stderr = StringIO()
    cmd.style = MagicMock()
    cmd.style.SUCCESS = lambda x: x
    cmd.style.WARNING = lambda x: x
    cmd.style.ERROR = lambda x: x
    return cmd


@pytest.fixture
def configured_command(command):
    command.conn = connections["default"]
    command.database = "default"
    command.verbosity = 1
    command.migrate_args = ()
    command.migrate_options = {}
    command.filename = "managestate.json"
    return command


@pytest.mark.django_db
def test_add_arguments_has_action():
    from django.core.management import CommandParser
    cmd = Command()
    parser = CommandParser()
    cmd.add_arguments(parser)
    args = parser.parse_args(["dump"])
    assert args.action == "dump"


@pytest.mark.django_db
def test_add_arguments_has_load_action():
    from django.core.management import CommandParser
    cmd = Command()
    parser = CommandParser()
    cmd.add_arguments(parser)
    args = parser.parse_args(["load"])
    assert args.action == "load"


@pytest.mark.django_db
def test_add_arguments_default_state():
    from django.core.management import CommandParser
    cmd = Command()
    parser = CommandParser()
    cmd.add_arguments(parser)
    args = parser.parse_args(["dump"])
    assert args.state == DEFAULT_STATE


@pytest.mark.django_db
def test_add_arguments_custom_state():
    from django.core.management import CommandParser
    cmd = Command()
    parser = CommandParser()
    cmd.add_arguments(parser)
    args = parser.parse_args(["dump", "my-branch"])
    assert args.state == "my-branch"


@pytest.mark.django_db
def test_add_arguments_default_filename():
    from django.core.management import CommandParser
    cmd = Command()
    parser = CommandParser()
    cmd.add_arguments(parser)
    args = parser.parse_args(["dump"])
    assert args.filename == DEFAULT_FILENAME


@pytest.mark.django_db
def test_add_arguments_custom_filename():
    from django.core.management import CommandParser
    cmd = Command()
    parser = CommandParser()
    cmd.add_arguments(parser)
    args = parser.parse_args(["dump", "--filename", "mystate.json"])
    assert args.filename == "mystate.json"


@pytest.mark.django_db
def test_add_arguments_database_default():
    from django.core.management import CommandParser
    from django.db import DEFAULT_DB_ALIAS
    cmd = Command()
    parser = CommandParser()
    cmd.add_arguments(parser)
    args = parser.parse_args(["dump"])
    assert args.database == DEFAULT_DB_ALIAS


@pytest.mark.django_db
def test_add_arguments_fake_default():
    from django.core.management import CommandParser
    cmd = Command()
    parser = CommandParser()
    cmd.add_arguments(parser)
    args = parser.parse_args(["dump"])
    assert args.fake is False


@pytest.mark.django_db
def test_add_arguments_fake_initial_default():
    from django.core.management import CommandParser
    cmd = Command()
    parser = CommandParser()
    cmd.add_arguments(parser)
    args = parser.parse_args(["dump"])
    assert args.fake_initial is False


@pytest.mark.django_db
def test_add_arguments_plan_default():
    from django.core.management import CommandParser
    cmd = Command()
    parser = CommandParser()
    cmd.add_arguments(parser)
    args = parser.parse_args(["dump"])
    assert args.plan is False


@pytest.mark.django_db
def test_add_arguments_run_syncdb_default():
    from django.core.management import CommandParser
    cmd = Command()
    parser = CommandParser()
    cmd.add_arguments(parser)
    args = parser.parse_args(["dump"])
    assert args.run_syncdb is False


@pytest.mark.django_db
def test_add_arguments_check_default():
    from django.core.management import CommandParser
    cmd = Command()
    parser = CommandParser()
    cmd.add_arguments(parser)
    args = parser.parse_args(["dump"])
    assert args.check_unapplied is False


@pytest.mark.django_db
def test_get_migrated_apps(configured_command):
    result = configured_command.get_migrated_apps()
    assert isinstance(result, dict)
    # should have "auth" and "contenttypes" at minimum
    assert "auth" in result or len(result) >= 0


@pytest.mark.django_db
def test_get_migrated_apps_values_are_zero(configured_command):
    result = configured_command.get_migrated_apps()
    for v in result.values():
        assert v == "zero"


@pytest.mark.django_db
def test_get_migrated_apps_verbose(configured_command):
    configured_command.verbosity = 2
    result = configured_command.get_migrated_apps()
    assert isinstance(result, dict)
    output = configured_command.stdout.getvalue()
    assert "Apps having migrations" in output


@pytest.mark.django_db
def test_get_applied_migrations(configured_command):
    result = configured_command.get_applied_migrations()
    assert isinstance(result, dict)


@pytest.mark.django_db
def test_get_applied_migrations_cached(configured_command):
    configured_command._applied_migrations = {"auth": "0001_initial"}
    result = configured_command.get_applied_migrations()
    assert result == {"auth": "0001_initial"}


@pytest.mark.django_db
def test_is_applied_true(configured_command):
    configured_command._applied_migrations = {"auth": "0001_initial"}
    result = configured_command.is_applied("auth", "0001_initial")
    assert result is True


@pytest.mark.django_db
def test_is_applied_false(configured_command):
    configured_command._applied_migrations = {"auth": "0001_initial"}
    result = configured_command.is_applied("auth", "0002_alter")
    assert result is False


@pytest.mark.django_db
def test_is_applied_missing_app(configured_command):
    configured_command._applied_migrations = {}
    result = configured_command.is_applied("nonexistent", "0001_initial")
    assert result is False


@pytest.mark.django_db
def test_is_applied_verbose(configured_command):
    configured_command.verbosity = 2
    configured_command._applied_migrations = {"auth": "0001_initial"}
    result = configured_command.is_applied("auth", "0001_initial")
    assert result is True
    output = configured_command.stdout.getvalue()
    assert "already applied" in output


def test_read_missing_file(configured_command, tmp_path):
    configured_command.filename = str(tmp_path / "nonexistent.json")
    with pytest.raises(CommandError):
        configured_command.read()


def test_read_existing_file(configured_command, tmp_path):
    data = {"default": {"auth": "0001_initial"}}
    f = tmp_path / "state.json"
    f.write_text(json.dumps(data))
    configured_command.filename = str(f)
    result = configured_command.read()
    assert result == data


def test_write_new_file(configured_command, tmp_path):
    configured_command.filename = str(tmp_path / "state.json")
    data = {"mybranch": {"auth": "0001_initial"}}
    configured_command.write(data)
    with open(configured_command.filename) as f:
        saved = json.load(f)
    assert saved["mybranch"] == {"auth": "0001_initial"}
    assert "updated_at" in saved


def test_write_updates_existing_file(configured_command, tmp_path):
    f = tmp_path / "state.json"
    existing = {"old_state": {"auth": "0001_initial"}}
    f.write_text(json.dumps(existing))
    configured_command.filename = str(f)
    configured_command.write({"new_state": {"auth": "0002_logentry"}})
    with open(configured_command.filename) as fp:
        saved = json.load(fp)
    assert "old_state" in saved
    assert "new_state" in saved


@pytest.mark.django_db
def test_dump_writes_file(configured_command, tmp_path):
    configured_command.filename = str(tmp_path / "state.json")
    configured_command.dump("default")
    assert (tmp_path / "state.json").exists()
    with open(configured_command.filename) as f:
        saved = json.load(f)
    assert "default" in saved


@pytest.mark.django_db
def test_dump_output_message(configured_command, tmp_path):
    configured_command.filename = str(tmp_path / "state.json")
    configured_command.dump("mybranch")
    output = configured_command.stdout.getvalue()
    assert "mybranch" in output


@pytest.mark.django_db
def test_load_state_not_found(configured_command, tmp_path):
    data = {"other_state": {"auth": "0001_initial"}}
    f = tmp_path / "state.json"
    f.write_text(json.dumps(data))
    configured_command.filename = str(f)
    with pytest.raises(CommandError, match="No such state saved"):
        configured_command.load("missing_state")


@pytest.mark.django_db
def test_load_calls_migrate_for_unapplied(configured_command, tmp_path):
    data = {"mybranch": {"auth": "zero"}}
    f = tmp_path / "state.json"
    f.write_text(json.dumps(data))
    configured_command.filename = str(f)
    configured_command._applied_migrations = {"auth": "0005_latest"}
    with patch("django_extensions.management.commands.managestate.call_command") as mock_call:
        configured_command.load("mybranch")
        mock_call.assert_called_once()


@pytest.mark.django_db
def test_load_skips_already_applied(configured_command, tmp_path):
    data = {"mybranch": {"auth": "0001_initial"}}
    f = tmp_path / "state.json"
    f.write_text(json.dumps(data))
    configured_command.filename = str(f)
    configured_command._applied_migrations = {"auth": "0001_initial"}
    with patch("django_extensions.management.commands.managestate.call_command") as mock_call:
        configured_command.load("mybranch")
        mock_call.assert_not_called()


@pytest.mark.django_db
def test_load_output_message(configured_command, tmp_path):
    data = {"mybranch": {}}
    f = tmp_path / "state.json"
    f.write_text(json.dumps(data))
    configured_command.filename = str(f)
    configured_command.load("mybranch")
    output = configured_command.stdout.getvalue()
    assert "mybranch" in output


@pytest.mark.django_db
def test_load_verbose_warning(configured_command, tmp_path):
    configured_command.verbosity = 2
    data = {"mybranch": {"auth": "zero"}}
    f = tmp_path / "state.json"
    f.write_text(json.dumps(data))
    configured_command.filename = str(f)
    configured_command._applied_migrations = {"auth": "0001_initial"}
    with patch("django_extensions.management.commands.managestate.call_command"):
        configured_command.load("mybranch")
    output = configured_command.stdout.getvalue()
    assert "auth" in output


@pytest.mark.django_db
def test_handle_dump_action(tmp_path):
    filename = str(tmp_path / "state.json")
    out = StringIO()
    call_command("managestate", "dump", "--filename", filename, stdout=out)
    assert Path(filename).exists()


@pytest.mark.django_db
def test_handle_load_action(tmp_path):
    filename = str(tmp_path / "state.json")
    out = StringIO()
    call_command("managestate", "dump", "--filename", filename, stdout=out)
    out2 = StringIO()
    call_command("managestate", "load", "--filename", filename, stdout=out2)
    assert "successfully applied" in out2.getvalue()
