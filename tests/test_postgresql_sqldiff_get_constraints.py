import io
import pytest
from unittest.mock import MagicMock, patch

from django_extensions.management.commands.sqldiff import PostgresqlSQLDiff


def make_postgresql_diff():
    opts = {
        "dense_output": False,
        "only_existing": True,
        "all_applications": False,
        "include_proxy_models": False,
        "include_defaults": False,
        "sql": False,
        "migrate_for_tests": False,
    }
    with patch.object(PostgresqlSQLDiff, "load", return_value=None):
        diff = PostgresqlSQLDiff([], opts, stdout=io.StringIO(), stderr=io.StringIO())
    return diff


def make_cursor(*fetchall_results):
    """Return a mock cursor whose fetchall() calls return the given results in sequence."""
    cursor = MagicMock()
    cursor.fetchall.side_effect = list(fetchall_results)
    return cursor


class TestPostgresqlSQLDiffGetConstraints:
    def test_empty_table_returns_empty_dict(self):
        diff = make_postgresql_diff()
        cursor = make_cursor([], [], [])
        result = diff.get_constraints(cursor, "test_table", None)
        assert result == {}

    def test_primary_key_constraint(self):
        diff = make_postgresql_diff()
        cursor = make_cursor(
            [("pk_test", "id", "PRIMARY KEY", ["test_table.id"])],
            [],
            [],
        )
        result = diff.get_constraints(cursor, "test_table", None)
        assert "pk_test" in result
        assert result["pk_test"]["primary_key"] is True
        assert result["pk_test"]["unique"] is True
        assert result["pk_test"]["foreign_key"] is None
        assert result["pk_test"]["check"] is False
        assert result["pk_test"]["index"] is False
        assert result["pk_test"]["columns"] == ["id"]

    def test_foreign_key_constraint(self):
        diff = make_postgresql_diff()
        cursor = make_cursor(
            [("fk_user", "user_id", "FOREIGN KEY", ["other_table.id"])],
            [],
            [],
        )
        result = diff.get_constraints(cursor, "test_table", None)
        assert "fk_user" in result
        assert result["fk_user"]["primary_key"] is False
        assert result["fk_user"]["unique"] is False
        assert result["fk_user"]["foreign_key"] == ("other_table", "id")
        assert result["fk_user"]["check"] is False
        assert result["fk_user"]["columns"] == ["user_id"]

    def test_unique_constraint(self):
        diff = make_postgresql_diff()
        cursor = make_cursor(
            [("uq_email", "email", "UNIQUE", ["test_table.email"])],
            [],
            [],
        )
        result = diff.get_constraints(cursor, "test_table", None)
        assert "uq_email" in result
        assert result["uq_email"]["primary_key"] is False
        assert result["uq_email"]["unique"] is True
        assert result["uq_email"]["foreign_key"] is None
        assert result["uq_email"]["columns"] == ["email"]

    def test_multi_column_constraint_appends_columns(self):
        diff = make_postgresql_diff()
        cursor = make_cursor(
            [
                ("uq_multi", "col1", "UNIQUE", ["test_table.col1"]),
                ("uq_multi", "col2", "UNIQUE", ["test_table.col2"]),
            ],
            [],
            [],
        )
        result = diff.get_constraints(cursor, "test_table", None)
        assert "uq_multi" in result
        assert result["uq_multi"]["columns"] == ["col1", "col2"]

    def test_check_constraint(self):
        diff = make_postgresql_diff()
        cursor = make_cursor(
            [],
            [("chk_positive", "amount")],
            [],
        )
        result = diff.get_constraints(cursor, "test_table", None)
        assert "chk_positive" in result
        assert result["chk_positive"]["check"] is True
        assert result["chk_positive"]["primary_key"] is False
        assert result["chk_positive"]["unique"] is False
        assert result["chk_positive"]["foreign_key"] is None
        assert result["chk_positive"]["index"] is False
        assert result["chk_positive"]["columns"] == ["amount"]

    def test_check_constraint_multi_column_appends(self):
        diff = make_postgresql_diff()
        cursor = make_cursor(
            [],
            [
                ("chk_range", "start_date"),
                ("chk_range", "end_date"),
            ],
            [],
        )
        result = diff.get_constraints(cursor, "test_table", None)
        assert "chk_range" in result
        assert result["chk_range"]["columns"] == ["start_date", "end_date"]

    def test_index_constraint(self):
        diff = make_postgresql_diff()
        cursor = make_cursor(
            [],
            [],
            [("idx_name", ["col1"], False, False)],
        )
        result = diff.get_constraints(cursor, "test_table", None)
        assert "idx_name" in result
        assert result["idx_name"]["index"] is True
        assert result["idx_name"]["unique"] is False
        assert result["idx_name"]["primary_key"] is False
        assert result["idx_name"]["foreign_key"] is None
        assert result["idx_name"]["check"] is False
        assert result["idx_name"]["columns"] == ["col1"]

    def test_unique_index(self):
        diff = make_postgresql_diff()
        cursor = make_cursor(
            [],
            [],
            [("idx_unique", ["email"], True, False)],
        )
        result = diff.get_constraints(cursor, "test_table", None)
        assert result["idx_unique"]["unique"] is True
        assert result["idx_unique"]["index"] is True

    def test_primary_key_index(self):
        diff = make_postgresql_diff()
        cursor = make_cursor(
            [],
            [],
            [("idx_pk", ["id"], True, True)],
        )
        result = diff.get_constraints(cursor, "test_table", None)
        assert result["idx_pk"]["primary_key"] is True
        assert result["idx_pk"]["index"] is True

    def test_index_already_in_constraints_is_skipped(self):
        diff = make_postgresql_diff()
        cursor = make_cursor(
            [("existing_idx", "id", "PRIMARY KEY", ["test_table.id"])],
            [],
            [("existing_idx", ["id"], True, True)],
        )
        result = diff.get_constraints(cursor, "test_table", None)
        assert result["existing_idx"]["primary_key"] is True
        assert result["existing_idx"]["index"] is False

    def test_returns_dict(self):
        diff = make_postgresql_diff()
        cursor = make_cursor([], [], [])
        result = diff.get_constraints(cursor, "test_table", None)
        assert isinstance(result, dict)

    def test_multiple_constraint_types_combined(self):
        diff = make_postgresql_diff()
        cursor = make_cursor(
            [("pk_id", "id", "PRIMARY KEY", ["test_table.id"])],
            [("chk_amount", "amount")],
            [("idx_email", ["email"], True, False)],
        )
        result = diff.get_constraints(cursor, "test_table", None)
        assert len(result) == 3
        assert result["pk_id"]["primary_key"] is True
        assert result["chk_amount"]["check"] is True
        assert result["idx_email"]["index"] is True


class TestPostgresqlSQLDiffLoadConstraints:
    def test_empty_result_leaves_check_constraints_empty(self):
        diff = make_postgresql_diff()
        diff.check_constraints = {}
        with patch.object(diff, "sql_to_dict", return_value=[]):
            diff.load_constraints()
        assert diff.check_constraints == {}

    def test_check_constraint_is_stored(self):
        diff = make_postgresql_diff()
        diff.check_constraints = {}
        row = {
            "nspname": "public",
            "relname": "myapp_order",
            "attname": "amount",
            "pg_get_constraintdef": "CHECK (amount > 0)",
        }
        with patch.object(diff, "sql_to_dict", return_value=[row]):
            diff.load_constraints()
        key = ("public", "myapp_order", "amount")
        assert key in diff.check_constraints
        assert diff.check_constraints[key] is row

    def test_non_check_constraint_is_not_stored(self):
        diff = make_postgresql_diff()
        diff.check_constraints = {}
        row = {
            "nspname": "public",
            "relname": "myapp_order",
            "attname": "user_id",
            "pg_get_constraintdef": "FOREIGN KEY (user_id) REFERENCES auth_user(id)",
        }
        with patch.object(diff, "sql_to_dict", return_value=[row]):
            diff.load_constraints()
        assert diff.check_constraints == {}

    def test_mixed_rows_only_check_constraints_stored(self):
        diff = make_postgresql_diff()
        diff.check_constraints = {}
        check_row = {
            "nspname": "public",
            "relname": "myapp_order",
            "attname": "amount",
            "pg_get_constraintdef": "CHECK (amount > 0)",
        }
        fk_row = {
            "nspname": "public",
            "relname": "myapp_order",
            "attname": "user_id",
            "pg_get_constraintdef": "FOREIGN KEY (user_id) REFERENCES auth_user(id)",
        }
        with patch.object(diff, "sql_to_dict", return_value=[check_row, fk_row]):
            diff.load_constraints()
        assert len(diff.check_constraints) == 1
        key = ("public", "myapp_order", "amount")
        assert key in diff.check_constraints
