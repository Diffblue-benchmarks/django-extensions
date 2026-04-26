import json
import os
from unittest.mock import patch

import pytest
from django.core.management.base import CommandError
from django.core.management.color import no_style
from django.db import DEFAULT_DB_ALIAS

from django_extensions.management.commands.syncdata import Command, SyncDataError, humanize


class TestHumanize:
    def test_with_dirname(self):
        assert humanize("somedir") == "'somedir'"

    def test_with_empty_string(self):
        assert humanize("") == "absolute path"

    def test_with_none(self):
        assert humanize(None) == "absolute path"


class TestAddArguments:
    def test_default_values(self):
        cmd = Command()
        parser = cmd.create_parser("manage.py", "syncdata")
        opts = parser.parse_args([])
        assert opts.remove is True
        assert opts.remove_before is False
        assert opts.database == DEFAULT_DB_ALIAS
        assert opts.fixture_labels is None

    def test_skip_remove_flag(self):
        cmd = Command()
        parser = cmd.create_parser("manage.py", "syncdata")
        opts = parser.parse_args(["--skip-remove"])
        assert opts.remove is False

    def test_remove_before_flag(self):
        cmd = Command()
        parser = cmd.create_parser("manage.py", "syncdata")
        opts = parser.parse_args(["--remove-before"])
        assert opts.remove_before is True

    def test_database_argument(self):
        cmd = Command()
        parser = cmd.create_parser("manage.py", "syncdata")
        opts = parser.parse_args(["--database", "secondary"])
        assert opts.database == "secondary"

    def test_fixture_labels_positional(self):
        cmd = Command()
        parser = cmd.create_parser("manage.py", "syncdata")
        opts = parser.parse_args(["my_fixture"])
        assert opts.fixture_labels == "my_fixture"


@pytest.mark.django_db
class TestRemoveObjectsNotIn:
    def test_removes_objects_not_in_keep_set(self):
        from tests.testapp.models import Author

        a1 = Author.objects.create(name="Alice")
        a2 = Author.objects.create(name="Bob")

        cmd = Command()
        cmd.using = DEFAULT_DB_ALIAS

        cmd.remove_objects_not_in({Author: {a1}}, verbosity=0)

        assert Author.objects.filter(pk=a1.pk).exists()
        assert not Author.objects.filter(pk=a2.pk).exists()

    def test_keeps_all_objects_in_keep_set(self):
        from tests.testapp.models import Author

        a1 = Author.objects.create(name="Alice")
        a2 = Author.objects.create(name="Bob")

        cmd = Command()
        cmd.using = DEFAULT_DB_ALIAS

        cmd.remove_objects_not_in({Author: {a1, a2}}, verbosity=0)

        assert Author.objects.count() == 2

    def test_prints_deleted_object_at_verbosity_2(self, capsys):
        from tests.testapp.models import Author

        Author.objects.create(name="ToDelete")

        cmd = Command()
        cmd.using = DEFAULT_DB_ALIAS

        cmd.remove_objects_not_in({Author: set()}, verbosity=2)

        captured = capsys.readouterr()
        assert "Deleted object" in captured.out

    def test_prints_count_at_verbosity_1(self, capsys):
        from tests.testapp.models import Author

        Author.objects.create(name="ToDelete1")
        Author.objects.create(name="ToDelete2")

        cmd = Command()
        cmd.using = DEFAULT_DB_ALIAS

        cmd.remove_objects_not_in({Author: set()}, verbosity=1)

        captured = capsys.readouterr()
        assert "Deleted 2" in captured.out

    def test_uses_verbose_name_for_single_deletion(self, capsys):
        from tests.testapp.models import Author

        Author.objects.create(name="Single")

        cmd = Command()
        cmd.using = DEFAULT_DB_ALIAS

        cmd.remove_objects_not_in({Author: set()}, verbosity=1)

        captured = capsys.readouterr()
        assert "Deleted 1" in captured.out

    def test_no_deletion_when_keep_set_matches_all(self, capsys):
        from tests.testapp.models import Author

        a1 = Author.objects.create(name="KeepMe")

        cmd = Command()
        cmd.using = DEFAULT_DB_ALIAS

        cmd.remove_objects_not_in({Author: {a1}}, verbosity=1)

        captured = capsys.readouterr()
        assert "Deleted" not in captured.out
        assert Author.objects.filter(pk=a1.pk).exists()


def make_syncdata_options(**kwargs):
    defaults = {
        "verbosity": 0,
        "traceback": False,
        "remove": True,
        "remove_before": False,
    }
    defaults.update(kwargs)
    return defaults


def make_author_fixture(pk, name):
    return json.dumps([{"model": "testapp.author", "pk": pk, "fields": {"name": name}}])


@pytest.mark.django_db
class TestHandle:
    def test_handle_with_no_fixture_labels(self, settings, tmp_path):
        settings.FIXTURE_DIRS = [str(tmp_path)]
        cmd = Command()
        cmd.handle(
            database=DEFAULT_DB_ALIAS,
            fixture_labels=None,
            **make_syncdata_options()
        )

    def test_handle_wraps_syncdata_error_as_command_error(self, settings, tmp_path):
        settings.FIXTURE_DIRS = [str(tmp_path)]
        cmd = Command()
        with pytest.raises(CommandError):
            cmd.handle(
                database=DEFAULT_DB_ALIAS,
                fixture_labels="fixture.unknownfmt",
                **make_syncdata_options()
            )

    def test_handle_splits_fixture_labels_by_comma(self, settings, tmp_path):
        from tests.testapp.models import Author

        (tmp_path / "fix1.json").write_text(make_author_fixture(101, "HandleAuthor1"))
        (tmp_path / "fix2.json").write_text(make_author_fixture(102, "HandleAuthor2"))

        settings.FIXTURE_DIRS = [str(tmp_path)]
        cmd = Command()
        # Use remove=False so both fixtures' objects are retained
        cmd.handle(
            database=DEFAULT_DB_ALIAS,
            fixture_labels="fix1,fix2",
            **make_syncdata_options(remove=False)
        )

        assert Author.objects.filter(name="HandleAuthor1").exists()
        assert Author.objects.filter(name="HandleAuthor2").exists()


@pytest.mark.django_db
class TestSyncdata:
    def _cmd(self):
        cmd = Command()
        cmd.using = DEFAULT_DB_ALIAS
        cmd.style = no_style()
        return cmd

    def test_loads_fixture(self, tmp_path, settings):
        from tests.testapp.models import Author

        (tmp_path / "loadtest.json").write_text(make_author_fixture(201, "LoadAuthor"))
        settings.FIXTURE_DIRS = [str(tmp_path)]

        self._cmd().syncdata(["loadtest"], make_syncdata_options())

        assert Author.objects.filter(name="LoadAuthor").exists()

    def test_raises_on_unknown_format(self, tmp_path, settings):
        settings.FIXTURE_DIRS = [str(tmp_path)]

        with pytest.raises(SyncDataError, match="not a known serialization format"):
            self._cmd().syncdata(["fixture.unknownfmt"], make_syncdata_options())

    def test_no_fixtures_found_message_verbosity_2(self, tmp_path, settings, capsys):
        settings.FIXTURE_DIRS = [str(tmp_path)]

        self._cmd().syncdata([], make_syncdata_options(verbosity=2))

        assert "No fixtures found" in capsys.readouterr().out

    def test_prints_installed_objects_verbosity_1(self, tmp_path, settings, capsys):
        (tmp_path / "installed.json").write_text(make_author_fixture(202, "InstAuthor"))
        settings.FIXTURE_DIRS = [str(tmp_path)]

        self._cmd().syncdata(["installed"], make_syncdata_options(verbosity=1))

        assert "Installed" in capsys.readouterr().out

    def test_removes_objects_not_in_fixture(self, tmp_path, settings):
        from tests.testapp.models import Author

        old = Author.objects.create(name="OldAuthor")
        (tmp_path / "newfix.json").write_text(make_author_fixture(301, "NewAuthor"))
        settings.FIXTURE_DIRS = [str(tmp_path)]

        self._cmd().syncdata(["newfix"], make_syncdata_options())

        assert not Author.objects.filter(pk=old.pk).exists()
        assert Author.objects.filter(name="NewAuthor").exists()

    def test_remove_before_option(self, tmp_path, settings):
        from tests.testapp.models import Author

        old = Author.objects.create(name="ExistingAuthor")
        (tmp_path / "preremove.json").write_text(make_author_fixture(302, "PreRemoved"))
        settings.FIXTURE_DIRS = [str(tmp_path)]

        self._cmd().syncdata(["preremove"], make_syncdata_options(remove_before=True))

        assert not Author.objects.filter(pk=old.pk).exists()

    def test_skip_remove_option(self, tmp_path, settings):
        from tests.testapp.models import Author

        existing = Author.objects.create(name="KeepAuthor")
        (tmp_path / "keeptest.json").write_text(make_author_fixture(303, "NewKeep"))
        settings.FIXTURE_DIRS = [str(tmp_path)]

        self._cmd().syncdata(["keeptest"], make_syncdata_options(remove=False))

        assert Author.objects.filter(pk=existing.pk).exists()

    def test_raises_on_zero_objects_fixture(self, tmp_path, settings):
        (tmp_path / "emptyfix.json").write_text(json.dumps([]))
        settings.FIXTURE_DIRS = [str(tmp_path)]

        with pytest.raises(SyncDataError, match="No fixture data found"):
            self._cmd().syncdata(["emptyfix"], make_syncdata_options())

    def test_raises_on_multiple_fixtures_same_name(self, tmp_path, settings):
        # "Multiple fixtures" is raised when the same fixture exists in multiple
        # formats in the same directory (label_found is reset per-directory)
        json_data = make_author_fixture(401, "DupAuthor")
        xml_data = (
            '<?xml version="1.0" encoding="utf-8"?>\n'
            '<django-objects version="1.0">'
            '<object model="testapp.author" pk="401">'
            '<field name="name" type="CharField">DupAuthor</field>'
            '</object></django-objects>'
        )
        (tmp_path / "dup.json").write_text(json_data)
        (tmp_path / "dup.xml").write_text(xml_data)

        settings.FIXTURE_DIRS = [str(tmp_path)]

        with pytest.raises(SyncDataError, match="Multiple fixtures"):
            self._cmd().syncdata(["dup"], make_syncdata_options())

    def test_verbosity_2_output(self, tmp_path, settings, capsys):
        (tmp_path / "verbtest.json").write_text(make_author_fixture(501, "VerbAuthor"))
        settings.FIXTURE_DIRS = [str(tmp_path)]

        self._cmd().syncdata(["verbtest"], make_syncdata_options(verbosity=2))

        out = capsys.readouterr().out
        assert "Loading" in out
        assert "Checking" in out

    def test_abs_path_fixture(self, tmp_path, settings):
        from tests.testapp.models import Author

        fixture_file = tmp_path / "abstest.json"
        fixture_file.write_text(make_author_fixture(601, "AbsAuthor"))
        settings.FIXTURE_DIRS = []

        abs_fixture_name = str(tmp_path / "abstest")
        self._cmd().syncdata([abs_fixture_name], make_syncdata_options())

        assert Author.objects.filter(name="AbsAuthor").exists()

    def test_format_suffix_in_fixture_label(self, tmp_path, settings):
        from tests.testapp.models import Author

        (tmp_path / "suffixed.json").write_text(make_author_fixture(701, "SuffixAuthor"))
        settings.FIXTURE_DIRS = [str(tmp_path)]

        self._cmd().syncdata(["suffixed.json"], make_syncdata_options())

        assert Author.objects.filter(name="SuffixAuthor").exists()

    def test_exception_during_deserialization_raises_syncdata_error(self, tmp_path, settings):
        # Lines 226-232: except Exception block wraps deserialization errors in SyncDataError
        (tmp_path / "badfix.json").write_text("not valid json content")
        settings.FIXTURE_DIRS = [str(tmp_path)]

        with pytest.raises(SyncDataError, match="Problem installing fixture"):
            self._cmd().syncdata(["badfix"], make_syncdata_options())

    def test_show_traceback_on_deserialize_exception(self, tmp_path, settings):
        # Lines 230-231: traceback.print_exc() is called when show_traceback=True
        from unittest.mock import patch

        (tmp_path / "badfix2.json").write_text("not valid json")
        settings.FIXTURE_DIRS = [str(tmp_path)]

        with patch("traceback.print_exc") as mock_print_exc:
            with pytest.raises(SyncDataError):
                self._cmd().syncdata(["badfix2"], make_syncdata_options(traceback=True))
        mock_print_exc.assert_called_once()

    def test_keyboard_interrupt_reraises_during_deserialization(self, tmp_path, settings):
        # Lines 224-225: KeyboardInterrupt is re-raised, not swallowed by except Exception
        from unittest.mock import patch
        import django_extensions.management.commands.syncdata as syncdata_mod

        (tmp_path / "kbdfix.json").write_text(make_author_fixture(901, "KbdAuthor"))
        settings.FIXTURE_DIRS = [str(tmp_path)]

        with patch.object(syncdata_mod.serializers, "deserialize", side_effect=KeyboardInterrupt):
            with pytest.raises(KeyboardInterrupt):
                self._cmd().syncdata(["kbdfix"], make_syncdata_options())

    def test_sequence_sql_executed_and_logged_at_verbosity_2(self, tmp_path, settings, capsys):
        # Lines 262-265: sequence SQL is executed and logged when verbosity > 1
        from unittest.mock import patch
        from django.db import connections as dj_connections

        (tmp_path / "seqfix.json").write_text(make_author_fixture(1001, "SeqAuthor"))
        settings.FIXTURE_DIRS = [str(tmp_path)]

        conn = dj_connections[DEFAULT_DB_ALIAS]
        with patch.object(conn.ops, "sequence_reset_sql", return_value=["-- reset seq"]):
            self._cmd().syncdata(["seqfix"], make_syncdata_options(verbosity=2))

        assert "Resetting sequences" in capsys.readouterr().out
