"""
Tests for django_extensions.management.debug_cursor module.
Covers monkey_patch_cursordebugwrapper and PrintQueryWrapperMixin.execute.
"""
import pytest
from unittest.mock import patch

from django_extensions.management.debug_cursor import monkey_patch_cursordebugwrapper


@pytest.mark.django_db
class TestMonkeyPatchCursorDebugWrapper:
    """Tests for the monkey_patch_cursordebugwrapper context manager."""

    def test_no_print_sql_yields_without_patching(self):
        from django.db.backends import utils

        original = utils.CursorDebugWrapper
        with monkey_patch_cursordebugwrapper(print_sql=None):
            assert utils.CursorDebugWrapper is original

    def test_print_sql_false_yields_without_patching(self):
        from django.db.backends import utils

        original = utils.CursorDebugWrapper
        with monkey_patch_cursordebugwrapper(print_sql=False):
            assert utils.CursorDebugWrapper is original

    def test_print_sql_patches_cursor_debug_wrapper(self):
        from django.db.backends import utils

        original = utils.CursorDebugWrapper
        with monkey_patch_cursordebugwrapper(print_sql=True, logger=lambda x: None):
            assert utils.CursorDebugWrapper is not original

    def test_print_sql_restores_cursor_debug_wrapper_after_context(self):
        from django.db.backends import utils

        original = utils.CursorDebugWrapper
        with monkey_patch_cursordebugwrapper(print_sql=True, logger=lambda x: None):
            pass
        assert utils.CursorDebugWrapper is original

    def test_force_debug_cursor_set_inside_context(self):
        from django.db import connections

        with monkey_patch_cursordebugwrapper(print_sql=True, logger=lambda x: None):
            for name in connections:
                assert connections[name].force_debug_cursor is True

    def test_force_debug_cursor_restored_after_context(self):
        from django.db import connections

        original_values = {name: connections[name].force_debug_cursor for name in connections}
        with monkey_patch_cursordebugwrapper(print_sql=True, logger=lambda x: None):
            pass
        for name in connections:
            assert connections[name].force_debug_cursor == original_values[name]

    def test_execute_logs_sql_query(self):
        from django.db import connection

        logged = []
        with monkey_patch_cursordebugwrapper(print_sql=True, logger=logged.append):
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
        assert len(logged) >= 1
        assert any("SELECT" in str(msg) or "1" in str(msg) for msg in logged)

    def test_execute_logs_execution_time(self):
        from django.db import connection

        logged = []
        with monkey_patch_cursordebugwrapper(print_sql=True, logger=logged.append):
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
        assert any("Execution time" in str(msg) for msg in logged)

    def test_execute_truncates_sql_when_truncate_set(self):
        from django.db import connection
        import re

        logged = []
        with monkey_patch_cursordebugwrapper(print_sql=True, truncate=4, logger=logged.append):
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
        # Strip ANSI escape codes before checking length (pygments may add colors after truncation)
        sql_log = logged[0] if logged else ""
        ansi_escape = re.compile(r'\x1b\[[0-9;]*m')
        clean_log = ansi_escape.sub("", str(sql_log)).strip()
        assert len(clean_log) <= 4

    def test_execute_logs_location_when_print_sql_location_true(self):
        from django.db import connection

        logged = []
        with monkey_patch_cursordebugwrapper(
            print_sql=True, print_sql_location=True, logger=logged.append
        ):
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
        assert any("Location of SQL Call" in str(msg) for msg in logged)

    def test_execute_uses_default_truncate_from_settings_when_none(self):
        from django.db import connection
        from django_extensions.settings import DEFAULT_PRINT_SQL_TRUNCATE_CHARS

        logged = []
        with patch(
            "django.conf.settings.DJANGO_EXTENSIONS_PRINT_SQL_TRUNCATE",
            DEFAULT_PRINT_SQL_TRUNCATE_CHARS,
            create=True,
        ):
            with monkey_patch_cursordebugwrapper(print_sql=True, truncate=None, logger=logged.append):
                with connection.cursor() as cursor:
                    cursor.execute("SELECT 1")
        assert logged

    def test_sqlparse_disabled_via_setting(self):
        from django.db import connection

        logged = []
        with patch("django.conf.settings.DJANGO_EXTENSIONS_SQLPARSE_ENABLED", False, create=True):
            with monkey_patch_cursordebugwrapper(print_sql=True, logger=logged.append):
                with connection.cursor() as cursor:
                    cursor.execute("SELECT 1")
        assert logged

    def test_pygments_disabled_via_setting(self):
        from django.db import connection

        logged = []
        with patch("django.conf.settings.DJANGO_EXTENSIONS_PYGMENTS_ENABLED", False, create=True):
            with monkey_patch_cursordebugwrapper(print_sql=True, logger=logged.append):
                with connection.cursor() as cursor:
                    cursor.execute("SELECT 1")
        assert logged

    def test_execute_with_params(self):
        from django.db import connection

        logged = []
        with monkey_patch_cursordebugwrapper(print_sql=True, logger=logged.append):
            with connection.cursor() as cursor:
                cursor.execute("SELECT %s", [1])
        assert len(logged) >= 1

    def test_custom_logger_receives_calls(self):
        from django.db import connection

        call_count = []

        def custom_logger(msg):
            call_count.append(msg)

        with monkey_patch_cursordebugwrapper(print_sql=True, logger=custom_logger):
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
        assert len(call_count) >= 2  # SQL + Execution time

    def test_truncate_none_uses_default(self):
        from django.db import connection

        logged = []
        with monkey_patch_cursordebugwrapper(print_sql=True, truncate=None, logger=logged.append):
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
        assert logged

    def test_context_manager_can_be_used_multiple_times(self):
        from django.db.backends import utils

        original = utils.CursorDebugWrapper
        with monkey_patch_cursordebugwrapper(print_sql=True, logger=lambda x: None):
            pass
        assert utils.CursorDebugWrapper is original

        with monkey_patch_cursordebugwrapper(print_sql=True, logger=lambda x: None):
            pass
        assert utils.CursorDebugWrapper is original

    def test_print_sql_location_false_does_not_log_location(self):
        from django.db import connection

        logged = []
        with monkey_patch_cursordebugwrapper(
            print_sql=True, print_sql_location=False, logger=logged.append
        ):
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
        assert not any("Location of SQL Call" in str(msg) for msg in logged)
