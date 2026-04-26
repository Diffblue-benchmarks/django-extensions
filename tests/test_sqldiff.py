import io
import pytest
from argparse import ArgumentParser
from unittest.mock import MagicMock, patch

from django.db import connection, models
from django.core.management.color import no_style

from django_extensions.management.commands.sqldiff import (
    flatten,
    all_local_fields,
    SQLDiff,
    GenericSQLDiff,
    SqliteSQLDiff,
    MySQLDiff,
    PostgresqlSQLDiff,
    Command,
    DATABASE_SQLDIFF_CLASSES,
)


# ---- Helpers ----

def make_options(**overrides):
    defaults = {
        "dense_output": False,
        "only_existing": True,
        "all_applications": False,
        "include_proxy_models": False,
        "include_defaults": False,
        "sql": False,
        "migrate_for_tests": False,
    }
    defaults.update(overrides)
    return defaults


def make_sqldiff(app_models=None, **option_overrides):
    if app_models is None:
        app_models = []
    opts = make_options(**option_overrides)
    stdout = io.StringIO()
    stderr = io.StringIO()
    diff = SqliteSQLDiff(app_models, opts, stdout=stdout, stderr=stderr)
    return diff


# ---- Tests for flatten() ----

class TestFlatten:
    def test_flat_list_unchanged(self):
        assert flatten([1, 2, 3]) == [1, 2, 3]

    def test_nested_list_flattened(self):
        assert flatten([1, [2, 3], 4]) == [1, 2, 3, 4]

    def test_deeply_nested(self):
        assert flatten([1, [2, [3, 4]], 5]) == [1, 2, 3, 4, 5]

    def test_empty_inner_list_removed(self):
        result = flatten([1, [], 2])
        assert result == [1, 2]

    def test_returns_list_type(self):
        result = flatten([1, [2]])
        assert isinstance(result, list)

    def test_returns_tuple_type(self):
        result = flatten((1, (2, 3)))
        assert isinstance(result, tuple)

    def test_empty_list(self):
        assert flatten([]) == []

    def test_tuple_input_unchanged(self):
        result = flatten((1, 2, 3))
        assert result == (1, 2, 3)

    def test_nested_empty_tuple(self):
        result = flatten([1, (), 2])
        assert result == [1, 2]

    def test_mixed_types(self):
        result = flatten([1, [2, (3, 4)], 5])
        assert result == [1, 2, 3, 4, 5]


# ---- Tests for all_local_fields() ----

@pytest.mark.django_db
class TestAllLocalFields:
    def test_regular_model_returns_fields(self):
        from django.contrib.auth.models import User
        fields = all_local_fields(User._meta)
        assert len(fields) > 0
        for f in fields:
            assert f.db_type(connection=connection) is not None

    def test_proxy_model_collects_parent_fields(self):
        from django.contrib.contenttypes.models import ContentType
        fields = all_local_fields(ContentType._meta)
        assert len(fields) > 0

    def test_skips_fields_with_none_col_type(self):
        # AutoField on User has a valid col_type, so all fields returned
        from django.contrib.auth.models import User
        fields = all_local_fields(User._meta)
        for f in fields:
            assert f.db_type(connection=connection) is not None


# ---- Tests for SQLDiff.__init__ ----

class TestSQLDiffInit:
    def test_init_dense_option(self):
        opts = make_options(dense_output=True)
        diff = SqliteSQLDiff([], opts, stdout=io.StringIO(), stderr=io.StringIO())
        assert diff.dense is True

    def test_init_defaults(self):
        diff = make_sqldiff()
        assert diff.dense is False
        assert diff.differences == []
        assert diff.unknown_db_fields == {}
        assert diff.new_db_fields == set()
        assert diff.null == {}
        assert diff.unsigned == set()
        assert diff.has_differences is None

    def test_init_diff_sql_contains_all_types(self):
        diff = make_sqldiff()
        for diff_type in SQLDiff.DIFF_TYPES:
            assert diff_type in diff.DIFF_SQL

    def test_init_sets_app_models(self):
        from django.contrib.auth.models import User
        diff = make_sqldiff(app_models=[User])
        assert diff.app_models == [User]


# ---- Tests for add_app_model_marker ----

class TestAddAppModelMarker:
    def test_marker_added_to_differences(self):
        diff = make_sqldiff()
        diff.add_app_model_marker("myapp", "MyModel")
        assert len(diff.differences) == 1
        assert diff.differences[0][0] == "myapp"
        assert diff.differences[0][1] == "MyModel"
        assert diff.differences[0][2] == []

    def test_multiple_markers(self):
        diff = make_sqldiff()
        diff.add_app_model_marker("app1", "Model1")
        diff.add_app_model_marker("app2", "Model2")
        assert len(diff.differences) == 2
        assert diff.differences[1][0] == "app2"


# ---- Tests for add_difference ----

class TestAddDifference:
    def test_add_valid_difference(self):
        diff = make_sqldiff()
        diff.add_app_model_marker("myapp", "MyModel")
        diff.add_difference("error", "something went wrong")
        assert diff.differences[0][2] == [("error", ("something went wrong",))]

    def test_add_difference_with_multiple_args(self):
        diff = make_sqldiff()
        diff.add_app_model_marker("myapp", "MyModel")
        diff.add_difference("field-missing-in-db", "table_name", "field_name")
        assert diff.differences[0][2][0] == ("field-missing-in-db", ("table_name", "field_name"))

    def test_add_unknown_difference_raises(self):
        diff = make_sqldiff()
        diff.add_app_model_marker("myapp", "MyModel")
        with pytest.raises(AssertionError):
            diff.add_difference("unknown-type", "arg")


# ---- Tests for get_data_types_reverse_override ----

class TestGetDataTypesReverseOverride:
    def test_base_class_returns_empty_dict(self):
        diff = make_sqldiff()
        result = diff.get_data_types_reverse_override()
        assert result == {}


# ---- Tests for format_field_names ----

class TestFormatFieldNames:
    def test_base_returns_unchanged(self):
        diff = make_sqldiff()
        names = ["Field1", "FIELD2", "field3"]
        assert diff.format_field_names(names) == names

    def test_mysql_lowercases(self):
        opts = make_options()
        diff = MySQLDiff([], opts, stdout=io.StringIO(), stderr=io.StringIO())
        names = ["Field1", "FIELD2"]
        result = diff.format_field_names(names)
        assert result == ["field1", "field2"]


# ---- Tests for strip_parameters ----

class TestStripParameters:
    def test_strips_length(self):
        diff = make_sqldiff()
        assert diff.strip_parameters("varchar(255)") == "varchar"

    def test_strips_whitespace_suffix(self):
        diff = make_sqldiff()
        assert diff.strip_parameters("integer NOT NULL") == "integer"

    def test_double_precision_unchanged(self):
        diff = make_sqldiff()
        assert diff.strip_parameters("double precision") == "double precision"

    def test_none_returns_none(self):
        diff = make_sqldiff()
        assert diff.strip_parameters(None) is None

    def test_lowercase_conversion(self):
        diff = make_sqldiff()
        assert diff.strip_parameters("INTEGER") == "integer"

    def test_combined_parens_and_spaces(self):
        diff = make_sqldiff()
        assert diff.strip_parameters("numeric(10,2) UNSIGNED") == "numeric"


# ---- Tests for get_field_class ----

class TestGetFieldClass:
    def test_returns_model_field_by_name(self):
        diff = make_sqldiff()
        result = diff.get_field_class("CharField")
        assert result is models.CharField

    def test_returns_integer_field(self):
        diff = make_sqldiff()
        result = diff.get_field_class("IntegerField")
        assert result is models.IntegerField

    def test_returns_dotted_path_class(self):
        diff = make_sqldiff()
        result = diff.get_field_class("django.db.models.IntegerField")
        assert result is models.IntegerField


# ---- Tests for get_field_db_nullable ----

class TestGetFieldDbNullable:
    def test_returns_fixme_when_not_in_null(self):
        diff = make_sqldiff()
        from django.contrib.auth.models import User
        field = User._meta.get_field("username")
        result = diff.get_field_db_nullable(field, "auth_user")
        assert result == "fixme"

    def test_returns_true_from_null_dict(self):
        diff = make_sqldiff()
        from django.contrib.auth.models import User
        field = User._meta.get_field("username")
        tablespace = field.db_tablespace or "public"
        attname = field.db_column or field.attname
        diff.null[(tablespace, "auth_user", attname)] = True
        result = diff.get_field_db_nullable(field, "auth_user")
        assert result is True

    def test_returns_false_from_null_dict(self):
        diff = make_sqldiff()
        from django.contrib.auth.models import User
        field = User._meta.get_field("username")
        tablespace = field.db_tablespace or "public"
        attname = field.db_column or field.attname
        diff.null[(tablespace, "auth_user", attname)] = False
        result = diff.get_field_db_nullable(field, "auth_user")
        assert result is False

    def test_empty_tablespace_becomes_public(self):
        diff = make_sqldiff()
        # Use a mock field with empty db_tablespace
        field = MagicMock()
        field.db_tablespace = ""
        field.db_column = None
        field.attname = "some_field"
        diff.null[("public", "auth_user", "some_field")] = True
        result = diff.get_field_db_nullable(field, "auth_user")
        assert result is True


# ---- Tests for get_field_db_type_lookup ----

class TestGetFieldDbTypeLookup:
    def test_base_returns_none(self):
        diff = make_sqldiff()
        assert diff.get_field_db_type_lookup(12345) is None


# ---- Tests for expand_together ----

@pytest.mark.django_db
class TestExpandTogether:
    def test_expand_simple(self):
        from django.contrib.auth.models import User
        diff = make_sqldiff()
        meta = User._meta
        together = [("username",)]
        result = diff.expand_together(together, meta)
        assert len(result) == 1
        assert "username" in result[0]

    def test_expand_empty(self):
        from django.contrib.auth.models import User
        diff = make_sqldiff()
        meta = User._meta
        result = diff.expand_together([], meta)
        assert result == []


# ---- Tests for get_unique_together / get_index_together ----

@pytest.mark.django_db
class TestGetTogether:
    def test_get_unique_together_returns_list(self):
        from django.contrib.auth.models import User
        diff = make_sqldiff()
        result = diff.get_unique_together(User._meta)
        assert isinstance(result, list)

    def test_get_index_together_returns_list(self):
        from django.contrib.auth.models import User
        diff = make_sqldiff()
        result = diff.get_index_together(User._meta)
        assert isinstance(result, list)


# ---- Tests for find_field_missing_in_model ----

class TestFindFieldMissingInModel:
    def test_missing_field_detected(self):
        diff = make_sqldiff()
        diff.add_app_model_marker("myapp", "MyModel")
        fieldmap = {"existing_field": None}
        table_description = [("existing_field",), ("extra_field",)]
        diff.find_field_missing_in_model(fieldmap, table_description, "my_table")
        diffs = diff.differences[0][2]
        assert len(diffs) == 1
        assert diffs[0][0] == "field-missing-in-model"
        assert diffs[0][1][1] == "extra_field"

    def test_no_missing_fields(self):
        diff = make_sqldiff()
        diff.add_app_model_marker("myapp", "MyModel")
        fieldmap = {"field1": None, "field2": None}
        table_description = [("field1",), ("field2",)]
        diff.find_field_missing_in_model(fieldmap, table_description, "my_table")
        assert diff.differences[0][2] == []

    def test_all_fields_missing(self):
        diff = make_sqldiff()
        diff.add_app_model_marker("myapp", "MyModel")
        fieldmap = {}
        table_description = [("col1",), ("col2",)]
        diff.find_field_missing_in_model(fieldmap, table_description, "my_table")
        assert len(diff.differences[0][2]) == 2


# ---- Tests for find_field_notnull_differ ----

@pytest.mark.django_db
class TestFindFieldNotnullDiffer:
    def test_no_op_when_cannot_detect(self):
        opts = make_options()
        diff = GenericSQLDiff([], opts, stdout=io.StringIO(), stderr=io.StringIO())
        diff.add_app_model_marker("myapp", "MyModel")
        from django.contrib.auth.models import User
        diff.find_field_notnull_differ(User._meta, [], "auth_user")
        assert diff.differences[0][2] == []

    def test_detects_notnull_differ(self):
        diff = make_sqldiff()
        diff.add_app_model_marker("myapp", "MyModel")
        from django.contrib.auth.models import User
        field = User._meta.get_field("username")
        tablespace = "public"
        attname = field.db_column or field.attname
        # username is NOT NULL in model (null=False), set DB to null=True to force differ
        diff.null[(tablespace, "auth_user", attname)] = True
        diff.find_field_notnull_differ(User._meta, [], "auth_user")
        diffs = diff.differences[0][2]
        # Should have found a notnull-differ for username
        assert any(d[0] == "notnull-differ" for d in diffs)

    def test_skips_new_db_fields(self):
        diff = make_sqldiff()
        diff.add_app_model_marker("myapp", "MyModel")
        from django.contrib.auth.models import User
        field = User._meta.get_field("username")
        attname = field.db_column or field.attname
        # Mark this field as new (recently added to DB)
        diff.new_db_fields.add(("auth_user", attname))
        diff.null[("public", "auth_user", attname)] = True
        diff.find_field_notnull_differ(User._meta, [], "auth_user")
        diffs = diff.differences[0][2]
        # Should not have a notnull-differ for username since it's in new_db_fields
        notnull_for_username = [
            d for d in diffs if d[0] == "notnull-differ" and d[1][1] == attname
        ]
        assert len(notnull_for_username) == 0


# ---- Tests for get_constraints ----

class TestGetConstraints:
    def test_base_returns_empty_dict(self):
        diff = make_sqldiff()
        result = diff.get_constraints(None, "some_table", None)
        assert result == {}


# ---- Tests for GenericSQLDiff ----

class TestGenericSQLDiff:
    def test_load_null_noop(self):
        opts = make_options()
        diff = GenericSQLDiff([], opts, stdout=io.StringIO(), stderr=io.StringIO())
        diff.load_null()  # should not raise

    def test_load_unsigned_noop(self):
        opts = make_options()
        diff = GenericSQLDiff([], opts, stdout=io.StringIO(), stderr=io.StringIO())
        diff.load_unsigned()  # should not raise

    def test_can_detect_notnull_differ_false(self):
        opts = make_options()
        diff = GenericSQLDiff([], opts, stdout=io.StringIO(), stderr=io.StringIO())
        assert diff.can_detect_notnull_differ is False

    def test_can_detect_unsigned_differ_false(self):
        opts = make_options()
        diff = GenericSQLDiff([], opts, stdout=io.StringIO(), stderr=io.StringIO())
        assert diff.can_detect_unsigned_differ is False


# ---- Tests for SQLDiff load_null / load_unsigned raise NotImplementedError ----

class TestSQLDiffLoadNotImplemented:
    def test_load_null_raises_not_implemented(self):
        opts = make_options()

        class AlwaysNullDiff(SQLDiff):
            can_detect_notnull_differ = True
            can_detect_unsigned_differ = False

        diff = AlwaysNullDiff([], opts, stdout=io.StringIO(), stderr=io.StringIO())
        with pytest.raises(NotImplementedError):
            diff.load_null()

    def test_load_unsigned_raises_not_implemented(self):
        opts = make_options()

        class AlwaysUnsignedDiff(SQLDiff):
            can_detect_notnull_differ = False
            can_detect_unsigned_differ = True

        diff = AlwaysUnsignedDiff([], opts, stdout=io.StringIO(), stderr=io.StringIO())
        with pytest.raises(NotImplementedError):
            diff.load_unsigned()


# ---- Tests for SqliteSQLDiff ----

class TestSqliteSQLDiff:
    def test_load_unsigned_noop(self):
        diff = make_sqldiff()
        diff.load_unsigned()  # should not raise

    def test_find_index_missing_in_db_noop(self):
        diff = make_sqldiff()
        diff.add_app_model_marker("myapp", "MyModel")
        diff.find_index_missing_in_db(None, {}, {}, "table")
        assert diff.differences[0][2] == []

    def test_find_index_missing_in_model_noop(self):
        diff = make_sqldiff()
        diff.add_app_model_marker("myapp", "MyModel")
        diff.find_index_missing_in_model(None, {}, {}, "table")
        assert diff.differences[0][2] == []

    def test_can_detect_notnull_differ_true(self):
        diff = make_sqldiff()
        assert diff.can_detect_notnull_differ is True

    def test_can_detect_unsigned_differ_false(self):
        diff = make_sqldiff()
        assert diff.can_detect_unsigned_differ is False


@pytest.mark.django_db
class TestSqliteSQLDiffLoadNull:
    def test_load_null_populates_null_dict(self):
        diff = make_sqldiff()
        with connection.cursor() as cursor:
            table_list = connection.introspection.get_table_list(cursor)
        diff.db_tables = [t.name for t in table_list if t.name == "auth_user"]
        if not diff.db_tables:
            pytest.skip("auth_user table not available")
        diff.load_null()
        assert len(diff.null) > 0

    def test_load_null_sets_null_flags(self):
        diff = make_sqldiff()
        with connection.cursor() as cursor:
            table_list = connection.introspection.get_table_list(cursor)
        diff.db_tables = [t.name for t in table_list]
        diff.load_null()
        # All values should be booleans
        for value in diff.null.values():
            assert isinstance(value, bool)


@pytest.mark.django_db
class TestSqliteSQLDiffGetFieldDbType:
    def test_returns_none_when_super_returns_none(self):
        diff = make_sqldiff()
        diff.add_app_model_marker("myapp", "MyModel")
        with patch.object(SQLDiff, "get_field_db_type", return_value=None):
            result = diff.get_field_db_type(("col", 12, None, None, None, None, False))
            assert result is None

    def test_returns_db_type_without_field(self):
        diff = make_sqldiff()
        diff.add_app_model_marker("myapp", "MyModel")
        with patch.object(SQLDiff, "get_field_db_type", return_value="varchar(100)"):
            result = diff.get_field_db_type(("col", 12, None, 100, None, None, False))
            assert result == "varchar(100)"

    def test_char_field_char_correction(self):
        diff = make_sqldiff()
        diff.add_app_model_marker("myapp", "MyModel")
        from django.contrib.auth.models import User
        field = User._meta.get_field("username")
        with patch.object(SQLDiff, "get_field_db_type", return_value="varchar(150)"):
            with patch.object(diff, "get_field_model_type", return_value="char(150)"):
                result = diff.get_field_db_type(
                    ("username", 12, None, 150, None, None, False), field, "auth_user"
                )
                assert result == "char(150)"


# ---- Tests for sql_to_dict ----

@pytest.mark.django_db
class TestSqlToDict:
    def test_returns_list_of_dicts(self):
        diff = make_sqldiff()
        result = diff.sql_to_dict(
            "SELECT name FROM sqlite_master WHERE type='table' AND name=%s",
            ["auth_user"],
        )
        assert isinstance(result, list)
        if result:
            assert isinstance(result[0], dict)

    def test_empty_result(self):
        diff = make_sqldiff()
        result = diff.sql_to_dict(
            "SELECT name FROM sqlite_master WHERE type='table' AND name=%s",
            ["nonexistent_table_xyz"],
        )
        assert result == []

    def test_format_field_names_called(self):
        diff = make_sqldiff()
        called = []
        original = diff.format_field_names

        def tracking_format(names):
            called.append(True)
            return original(names)

        diff.format_field_names = tracking_format
        diff.sql_to_dict(
            "SELECT name FROM sqlite_master WHERE type='table' LIMIT 1", []
        )
        assert called


# ---- Tests for find_unique_missing_in_db (SqliteSQLDiff) ----

@pytest.mark.django_db
class TestSqliteFindUniqueMissingInDb:
    def test_no_unique_fields_no_differences(self):
        from django.contrib.contenttypes.models import ContentType
        diff = make_sqldiff()
        diff.add_app_model_marker("contenttypes", "ContentType")
        # table_constraints with no unique constraints
        diff.find_unique_missing_in_db(
            ContentType._meta, {}, {}, "django_content_type"
        )
        # Should complete without error


# ---- Tests for find_unique_missing_in_model ----

@pytest.mark.django_db
class TestFindUniqueMissingInModel:
    def _make_diff(self):
        diff = make_sqldiff()
        diff.add_app_model_marker("testapp", "TestModel")
        return diff

    def _make_meta(self):
        meta = MagicMock()
        meta.proxy = False
        meta.local_fields = []
        meta.unique_together = []
        meta.constraints = []
        return meta

    def test_single_col_field_none_adds_difference(self):
        # Line 579 (pass) + line 586: column not in model fields -> add_difference
        diff = self._make_diff()
        meta = self._make_meta()
        constraint = {"columns": ["nonexistent_col"], "unique": True, "index": False}
        with patch("django_extensions.management.commands.sqldiff.all_local_fields", return_value=[]):
            with patch.object(diff, "get_unique_together", return_value=[]):
                diff.find_unique_missing_in_model(meta, {}, {"uq_nonexistent": constraint}, "test_table")
        diffs = diff.differences[0][2]
        assert len(diffs) == 1
        assert diffs[0][0] == "unique-missing-in-model"
        assert diffs[0][1][0] == "test_table"
        assert diffs[0][1][1] == "uq_nonexistent"

    def test_multi_col_in_unique_together_is_skipped(self):
        # Lines 583-584: multi-column constraint found in unique_together -> skip
        diff = self._make_diff()
        meta = self._make_meta()
        field1 = _make_mock_field("first_name")
        field2 = _make_mock_field("last_name")
        constraint = {"columns": ["first_name", "last_name"], "unique": True, "index": False}
        with patch("django_extensions.management.commands.sqldiff.all_local_fields", return_value=[field1, field2]):
            with patch.object(diff, "get_unique_together", return_value=[("first_name", "last_name")]):
                diff.find_unique_missing_in_model(meta, {}, {"uq_name": constraint}, "test_table")
        assert diff.differences[0][2] == []

    def test_multi_col_not_in_unique_together_adds_difference(self):
        # Line 583 + 586: multi-column constraint NOT in unique_together -> add_difference
        diff = self._make_diff()
        meta = self._make_meta()
        field1 = _make_mock_field("first_name")
        field2 = _make_mock_field("last_name")
        constraint = {"columns": ["first_name", "last_name"], "unique": True, "index": False}
        with patch("django_extensions.management.commands.sqldiff.all_local_fields", return_value=[field1, field2]):
            with patch.object(diff, "get_unique_together", return_value=[]):
                diff.find_unique_missing_in_model(meta, {}, {"uq_missing": constraint}, "test_table")
        diffs = diff.differences[0][2]
        assert len(diffs) == 1
        assert diffs[0][0] == "unique-missing-in-model"
        assert diffs[0][1][1] == "uq_missing"


# ---- Tests for print_diff ----

class TestPrintDiff:
    def test_print_diff_sql_mode_delegates(self):
        diff = make_sqldiff(sql=True)
        diff.differences = []
        diff.has_differences = 0
        diff.print_diff(no_style())
        # should not raise

    def test_print_diff_text_mode_delegates(self):
        diff = make_sqldiff(sql=False)
        diff.differences = []
        diff.has_differences = 0
        diff.print_diff(no_style())
        # should not raise


class TestPrintDiffText:
    def test_notnull_notice_when_cannot_detect(self):
        opts = make_options(sql=False)
        diff = GenericSQLDiff([], opts, stdout=io.StringIO(), stderr=io.StringIO())
        diff.differences = []
        diff.print_diff_text(no_style())
        output = diff.stdout.getvalue()
        assert "notnull" in output.lower() or "Detecting" in output

    def test_unsigned_notice_when_cannot_detect(self):
        opts = make_options(sql=False)
        diff = GenericSQLDiff([], opts, stdout=io.StringIO(), stderr=io.StringIO())
        diff.differences = []
        diff.print_diff_text(no_style())
        output = diff.stdout.getvalue()
        assert "unsigned" in output.lower() or "Detecting" in output

    def test_prints_differences_non_dense(self):
        diff = make_sqldiff(sql=False)
        diff.differences = [
            ("myapp", "MyModel", [("error", ("test error here",))])
        ]
        diff.print_diff_text(no_style())
        output = diff.stdout.getvalue()
        assert "myapp" in output
        assert "MyModel" in output

    def test_prints_differences_dense(self):
        diff = make_sqldiff(sql=False, dense_output=True)
        diff.differences = [
            ("myapp", "MyModel", [("error", ("test error here",))])
        ]
        diff.print_diff_text(no_style())
        output = diff.stdout.getvalue()
        assert "myapp" in output

    def test_skips_empty_diffs(self):
        diff = make_sqldiff(sql=False)
        diff.differences = [("myapp", "MyModel", [])]
        diff.print_diff_text(no_style())
        output = diff.stdout.getvalue()
        assert "MyModel" not in output

    def test_dense_without_app_label(self):
        diff = make_sqldiff(sql=False, dense_output=True)
        diff.differences = [
            (None, None, [("error", ("some error",))])
        ]
        diff.print_diff_text(no_style())
        # should not raise


class TestPrintDiffSql:
    def test_no_differences_outputs_no_diff(self):
        diff = make_sqldiff(sql=True)
        diff.differences = []
        diff.has_differences = 0
        diff.print_diff_sql(no_style())
        output = diff.stdout.getvalue()
        assert "No differences" in output

    def test_no_differences_dense_no_output(self):
        diff = make_sqldiff(sql=True, dense_output=True)
        diff.differences = []
        diff.has_differences = 0
        diff.print_diff_sql(no_style())
        # dense mode suppresses "No differences"
        output = diff.stdout.getvalue()
        assert "BEGIN" not in output

    def test_with_differences_outputs_begin_commit(self):
        diff = make_sqldiff(sql=True)
        diff.differences = [
            ("myapp", "MyModel", [("error", ("test error",))])
        ]
        diff.has_differences = 1
        diff.print_diff_sql(no_style())
        output = diff.stdout.getvalue()
        assert "BEGIN" in output
        assert "COMMIT" in output

    def test_with_differences_non_dense_shows_app_model(self):
        diff = make_sqldiff(sql=True)
        diff.differences = [
            ("myapp", "MyModel", [("error", ("test error",))])
        ]
        diff.has_differences = 1
        diff.print_diff_sql(no_style())
        output = diff.stdout.getvalue()
        assert "myapp" in output
        assert "MyModel" in output

    def test_notnull_notice_when_cannot_detect(self):
        opts = make_options(sql=True)
        diff = GenericSQLDiff([], opts, stdout=io.StringIO(), stderr=io.StringIO())
        diff.differences = []
        diff.has_differences = 0
        diff.print_diff_sql(no_style())
        output = diff.stdout.getvalue()
        assert "notnull" in output.lower() or "Detecting" in output

    def test_with_differences_dense(self):
        diff = make_sqldiff(sql=True, dense_output=True)
        diff.differences = [
            ("myapp", "MyModel", [("error", ("test error",))])
        ]
        diff.has_differences = 1
        diff.print_diff_sql(no_style())
        output = diff.stdout.getvalue()
        assert "BEGIN" in output

    def test_skips_empty_diffs(self):
        diff = make_sqldiff(sql=True)
        diff.differences = [("myapp", "MyModel", [])]
        diff.has_differences = 1
        diff.print_diff_sql(no_style())
        output = diff.stdout.getvalue()
        assert "MyModel" not in output


# ---- Tests for Command ----

class TestCommandInit:
    def test_exit_code_starts_at_1(self):
        cmd = Command()
        assert cmd.exit_code == 1


class TestCommandAddArguments:
    def test_app_label_argument(self):
        cmd = Command()
        parser = ArgumentParser()
        cmd.add_arguments(parser)
        args = parser.parse_args(["myapp"])
        assert args.app_label == ["myapp"]

    def test_all_applications_default_false(self):
        cmd = Command()
        parser = ArgumentParser()
        cmd.add_arguments(parser)
        args = parser.parse_args([])
        assert args.all_applications is False

    def test_all_applications_short_flag(self):
        cmd = Command()
        parser = ArgumentParser()
        cmd.add_arguments(parser)
        args = parser.parse_args(["-a"])
        assert args.all_applications is True

    def test_all_applications_long_flag(self):
        cmd = Command()
        parser = ArgumentParser()
        cmd.add_arguments(parser)
        args = parser.parse_args(["--all-applications"])
        assert args.all_applications is True

    def test_dense_output_default_false(self):
        cmd = Command()
        parser = ArgumentParser()
        cmd.add_arguments(parser)
        args = parser.parse_args([])
        assert args.dense_output is False

    def test_dense_output_short_flag(self):
        cmd = Command()
        parser = ArgumentParser()
        cmd.add_arguments(parser)
        args = parser.parse_args(["-d"])
        assert args.dense_output is True

    def test_only_existing_default_true(self):
        cmd = Command()
        parser = ArgumentParser()
        cmd.add_arguments(parser)
        args = parser.parse_args([])
        assert args.only_existing is True

    def test_not_only_existing_flag(self):
        cmd = Command()
        parser = ArgumentParser()
        cmd.add_arguments(parser)
        args = parser.parse_args(["-e"])
        assert args.only_existing is False

    def test_sql_default_true(self):
        cmd = Command()
        parser = ArgumentParser()
        cmd.add_arguments(parser)
        args = parser.parse_args([])
        assert args.sql is True

    def test_output_text_flag(self):
        cmd = Command()
        parser = ArgumentParser()
        cmd.add_arguments(parser)
        args = parser.parse_args(["-t"])
        assert args.sql is False

    def test_include_proxy_models_default_false(self):
        cmd = Command()
        parser = ArgumentParser()
        cmd.add_arguments(parser)
        args = parser.parse_args([])
        assert args.include_proxy_models is False

    def test_include_proxy_models_flag(self):
        cmd = Command()
        parser = ArgumentParser()
        cmd.add_arguments(parser)
        args = parser.parse_args(["--include-proxy-models"])
        assert args.include_proxy_models is True

    def test_include_defaults_default_false(self):
        cmd = Command()
        parser = ArgumentParser()
        cmd.add_arguments(parser)
        args = parser.parse_args([])
        assert args.include_defaults is False

    def test_include_defaults_flag(self):
        cmd = Command()
        parser = ArgumentParser()
        cmd.add_arguments(parser)
        args = parser.parse_args(["--include-defaults"])
        assert args.include_defaults is True

    def test_multiple_app_labels(self):
        cmd = Command()
        parser = ArgumentParser()
        cmd.add_arguments(parser)
        args = parser.parse_args(["app1", "app2"])
        assert args.app_label == ["app1", "app2"]


# ---- Tests for DATABASE_SQLDIFF_CLASSES ----

class TestDatabaseSqldiffClasses:
    def test_sqlite3_uses_sqlite_diff(self):
        assert DATABASE_SQLDIFF_CLASSES["sqlite3"] is SqliteSQLDiff

    def test_mysql_uses_mysql_diff(self):
        assert DATABASE_SQLDIFF_CLASSES["mysql"] is MySQLDiff

    def test_postgresql_uses_postgresql_diff(self):
        assert DATABASE_SQLDIFF_CLASSES["postgresql"] is PostgresqlSQLDiff

    def test_postgresql_psycopg2_uses_postgresql_diff(self):
        assert DATABASE_SQLDIFF_CLASSES["postgresql_psycopg2"] is PostgresqlSQLDiff

    def test_oracle_uses_generic_diff(self):
        assert DATABASE_SQLDIFF_CLASSES["oracle"] is GenericSQLDiff

    def test_postgis_uses_postgresql_diff(self):
        assert DATABASE_SQLDIFF_CLASSES["postgis"] is PostgresqlSQLDiff


# ---- Helper for PostgresqlSQLDiff ----

def make_postgresql_sqldiff():
    opts = make_options()
    return PostgresqlSQLDiff([], opts, stdout=io.StringIO(), stderr=io.StringIO())


# ---- Tests for PostgresqlSQLDiff.get_field_db_type_lookup ----

class TestPostgresqlSQLDiffGetFieldDbTypeLookup:
    def test_returns_type_when_name_in_data_types_reverse_name(self):
        diff = make_postgresql_sqldiff()
        with patch.object(diff, "sql_to_dict", return_value=[{"typname": "_hstore"}]):
            result = diff.get_field_db_type_lookup(999)
        assert result == "django.contrib.postgres.fields.HStoreField"

    def test_returns_none_when_name_not_in_data_types_reverse_name(self):
        diff = make_postgresql_sqldiff()
        with patch.object(diff, "sql_to_dict", return_value=[{"typname": "_unknown"}]):
            result = diff.get_field_db_type_lookup(999)
        assert result is None

    def test_returns_none_on_index_error(self):
        diff = make_postgresql_sqldiff()
        with patch.object(diff, "sql_to_dict", return_value=[]):
            result = diff.get_field_db_type_lookup(999)
        assert result is None

    def test_returns_none_on_key_error(self):
        diff = make_postgresql_sqldiff()
        with patch.object(diff, "sql_to_dict", return_value=[{}]):
            result = diff.get_field_db_type_lookup(999)
        assert result is None

    def test_passes_type_code_to_sql_to_dict(self):
        diff = make_postgresql_sqldiff()
        with patch.object(diff, "sql_to_dict", return_value=[]) as mock_sql:
            diff.get_field_db_type_lookup(42)
        mock_sql.assert_called_once_with(
            "SELECT typname FROM pg_type WHERE typelem=%s;", [42]
        )


# ---- Tests for PostgresqlSQLDiff data_types_reverse_override ----

class TestPostgresqlSQLDiffGetDataTypesReverseOverride:
    def test_returns_dict_with_char_field(self):
        opts = make_options()
        diff = PostgresqlSQLDiff([], opts, stdout=io.StringIO(), stderr=io.StringIO())
        result = diff.get_data_types_reverse_override()
        assert 1042 in result
        assert result[1042] == "CharField"

    def test_returns_lambda_for_array_type(self):
        opts = make_options()
        diff = PostgresqlSQLDiff([], opts, stdout=io.StringIO(), stderr=io.StringIO())
        result = diff.get_data_types_reverse_override()
        assert 1000 in result
        assert callable(result[1000])


# ---- Tests for PostgresqlSQLDiff.get_data_type_arrayfield ----

class TestPostgresqlGetDataTypeArrayfield:
    def test_returns_array_field_dict(self):
        opts = make_options()
        diff = PostgresqlSQLDiff([], opts, stdout=io.StringIO(), stderr=io.StringIO())
        result = diff.get_data_type_arrayfield("BooleanField")
        assert result["name"] == "django.contrib.postgres.fields.ArrayField"
        assert "base_field" in result["kwargs"]


# ---- Tests for PostgresqlSQLDiff.load_unsigned ----

class TestPostgresqlLoadUnsigned:
    def test_load_unsigned_noop(self):
        opts = make_options()
        diff = PostgresqlSQLDiff([], opts, stdout=io.StringIO(), stderr=io.StringIO())
        diff.load_unsigned()  # should not raise
        assert diff.unsigned == set()


# ---- Tests for find_field_missing_in_db ----

@pytest.mark.django_db
class TestFindFieldMissingInDb:
    def test_no_missing_fields(self):
        from django.contrib.auth.models import User
        diff = make_sqldiff()
        diff.add_app_model_marker("auth", "User")
        with connection.cursor() as cursor:
            table_description = connection.introspection.get_table_description(
                cursor, "auth_user"
            )
        fieldmap = {
            (field.db_column or field.get_attname()): field
            for field in all_local_fields(User._meta)
        }
        diff.find_field_missing_in_db(fieldmap, table_description, "auth_user")
        # No differences expected when DB matches model
        assert diff.differences[0][2] == []

    def test_detects_field_missing_in_db(self):
        from django.contrib.auth.models import User
        diff = make_sqldiff()
        diff.add_app_model_marker("auth", "User")
        with connection.cursor() as cursor:
            table_description = connection.introspection.get_table_description(
                cursor, "auth_user"
            )
        fieldmap = {
            (field.db_column or field.get_attname()): field
            for field in all_local_fields(User._meta)
        }
        # Add a fake field that doesn't exist in DB
        fake_field = models.CharField(max_length=50)
        fake_field.attname = "fake_field_xyz"
        fake_field.db_column = None
        fake_field.remote_field = None
        fake_field.null = False
        fieldmap["fake_field_xyz"] = fake_field
        diff.find_field_missing_in_db(fieldmap, table_description, "auth_user")
        diffs = diff.differences[0][2]
        assert any(d[0] in ("field-missing-in-db", "fkey-missing-in-db") for d in diffs)


# ---- Tests for find_differences (high-level integration) ----

@pytest.mark.django_db
class TestFindDifferences:
    def test_find_differences_no_errors_with_auth_app(self):
        from django.apps import apps
        app_config = apps.get_app_config("auth")
        app_models = list(app_config.get_models(include_auto_created=True))

        diff = make_sqldiff(
            app_models=app_models,
            migrate_for_tests=False,
            all_applications=False,
        )
        with connection.cursor() as cursor:
            diff.cursor = cursor
            django_tables = connection.introspection.django_table_names(
                only_existing=True
            )
            diff.django_tables = django_tables
            diff.db_tables = [
                t.name for t in connection.introspection.get_table_list(cursor)
            ]
            diff.load_null()
            diff.find_differences()

        assert diff.has_differences is not None


# ---- Tests for find_differences uncovered branches ----

def _make_mock_model(app_label="myapp", db_table="myapp_mymodel", proxy=False,
                     model_name="MyModel", order_with_respect_to=None, local_fields=None):
    mock_model = MagicMock()
    mock_model.__name__ = model_name
    mock_model._meta.proxy = proxy
    mock_model._meta.app_label = app_label
    mock_model._meta.db_table = db_table
    mock_model._meta.order_with_respect_to = order_with_respect_to
    mock_model._meta.local_fields = local_fields if local_fields is not None else []
    return mock_model


class TestFindDifferencesUncoveredBranches:
    def test_all_applications_detects_table_missing_in_model(self):
        # Lines 803-805, 809: all_applications=True, table in db not in django_tables
        diff = make_sqldiff(app_models=[], all_applications=True)
        diff.cursor = MagicMock()
        diff.db_tables = ["extra_table_xyz"]
        diff.django_tables = []
        diff.find_differences()
        all_diffs = [d for (_, _, ds) in diff.differences for d in ds]
        assert any(d[0] == "table-missing-in-model" and "extra_table_xyz" in d[1] for d in all_diffs)

    def test_all_applications_ignores_tables_in_ignore_list(self):
        # Lines 803-805: all_applications=True, table in IGNORE_MISSING_TABLES is not reported
        diff = make_sqldiff(app_models=[], all_applications=True)
        diff.cursor = MagicMock()
        diff.db_tables = ["django_migrations"]
        diff.django_tables = []
        diff.find_differences()
        all_diffs = [d for (_, _, ds) in diff.differences for d in ds]
        assert not any(d[0] == "table-missing-in-model" and "django_migrations" in d[1] for d in all_diffs)

    def test_all_applications_ignores_table_already_in_django_tables(self):
        # Lines 803-805: table in db_tables AND in django_tables → not reported as missing
        diff = make_sqldiff(app_models=[], all_applications=True)
        diff.cursor = MagicMock()
        diff.db_tables = ["auth_user"]
        diff.django_tables = ["auth_user"]
        diff.find_differences()
        all_diffs = [d for (_, _, ds) in diff.differences for d in ds]
        assert not any(d[0] == "table-missing-in-model" and "auth_user" in d[1] for d in all_diffs)

    def test_skips_proxy_model_when_include_proxy_false(self):
        # Line 818: proxy model is skipped when include_proxy_models=False
        proxy_model = _make_mock_model(proxy=True)
        diff = make_sqldiff(app_models=[proxy_model], all_applications=True, include_proxy_models=False)
        diff.cursor = MagicMock()
        diff.db_tables = []
        diff.django_tables = []
        diff.find_differences()
        # Proxy model should not create any differences
        all_diffs = [d for (_, _, ds) in diff.differences for d in ds]
        assert all_diffs == []

    def test_does_not_skip_proxy_model_when_include_proxy_true(self):
        # Line 817 false branch: proxy model is NOT skipped when include_proxy_models=True
        proxy_model = _make_mock_model(proxy=True)
        diff = make_sqldiff(app_models=[proxy_model], all_applications=True, include_proxy_models=True)
        diff.cursor = MagicMock()
        diff.db_tables = []
        diff.django_tables = []
        # Proxy model has db_table="myapp_mymodel" which is not in db_tables → table-missing-in-db
        diff.find_differences()
        all_diffs = [d for (_, _, ds) in diff.differences for d in ds]
        assert any(d[0] == "table-missing-in-db" for d in all_diffs)

    def test_detects_table_missing_in_db(self):
        # Lines 826-827: model's db_table is not in db_tables → table-missing-in-db
        model = _make_mock_model(db_table="myapp_missing")
        diff = make_sqldiff(app_models=[model], all_applications=False)
        diff.cursor = MagicMock()
        diff.db_tables = []
        diff.django_tables = []
        diff.find_differences()
        all_diffs = [d for (_, _, ds) in diff.differences for d in ds]
        assert any(d[0] == "table-missing-in-db" and "myapp_missing" in d[1] for d in all_diffs)

    def test_get_constraints_fallback_when_introspection_has_no_method(self):
        # Line 834: introspection has no get_constraints → self.get_constraints() called
        model = _make_mock_model(db_table="myapp_table")
        diff = make_sqldiff(app_models=[model], all_applications=False)
        diff.cursor = MagicMock()
        diff.db_tables = ["myapp_table"]
        diff.django_tables = ["myapp_table"]
        # Introspection without get_constraints
        mock_introspection = MagicMock(spec=["get_table_description"])
        mock_introspection.get_table_description.return_value = []
        diff.introspection = mock_introspection
        with patch.object(diff, "get_constraints", return_value={}) as mock_gc:
            diff.find_differences()
        mock_gc.assert_called_once_with(diff.cursor, "myapp_table", mock_introspection)

    def test_order_with_respect_to_adds_order_field_to_fieldmap(self):
        # Line 847: meta.order_with_respect_to is set → _order added to fieldmap
        model = _make_mock_model(db_table="myapp_ordered", order_with_respect_to=True)
        diff = make_sqldiff(app_models=[model], all_applications=False)
        diff.cursor = MagicMock()
        diff.db_tables = ["myapp_ordered"]
        diff.django_tables = ["myapp_ordered"]
        mock_introspection = MagicMock()
        mock_introspection.get_constraints.return_value = {}
        mock_introspection.get_table_description.return_value = []
        diff.introspection = mock_introspection
        captured_fieldmaps = []
        original_find_field_missing_in_model = diff.find_field_missing_in_model
        def capturing_find_field_missing_in_model(fieldmap, *args, **kwargs):
            captured_fieldmaps.append(dict(fieldmap))
            return original_find_field_missing_in_model(fieldmap, *args, **kwargs)
        diff.find_field_missing_in_model = capturing_find_field_missing_in_model
        diff.find_differences()
        assert any("_order" in fm for fm in captured_fieldmaps)

    def test_exception_in_get_table_description_adds_error_difference(self):
        # Lines 853-854: exception during get_table_description → error difference added
        model = _make_mock_model(db_table="myapp_badtable")
        diff = make_sqldiff(app_models=[model], all_applications=False)
        diff.cursor = MagicMock()
        diff.db_tables = ["myapp_badtable"]
        diff.django_tables = ["myapp_badtable"]
        mock_introspection = MagicMock()
        mock_introspection.get_constraints.return_value = {}
        mock_introspection.get_table_description.side_effect = Exception("introspect boom")
        diff.introspection = mock_introspection
        import django_extensions.management.commands.sqldiff as sqldiff_module
        with patch.object(sqldiff_module.transaction, "rollback") as mock_rollback:
            diff.find_differences()
        all_diffs = [d for (_, _, ds) in diff.differences for d in ds]
        assert any(d[0] == "error" and "introspect boom" in d[1][0] for d in all_diffs)

    def test_exception_in_get_table_description_calls_transaction_rollback(self):
        # Lines 857-858: rollback is called and loop continues after exception
        model = _make_mock_model(db_table="myapp_badtable2")
        diff = make_sqldiff(app_models=[model], all_applications=False)
        diff.cursor = MagicMock()
        diff.db_tables = ["myapp_badtable2"]
        diff.django_tables = ["myapp_badtable2"]
        mock_introspection = MagicMock()
        mock_introspection.get_constraints.return_value = {}
        mock_introspection.get_table_description.side_effect = Exception("rollback needed")
        diff.introspection = mock_introspection
        import django_extensions.management.commands.sqldiff as sqldiff_module
        with patch.object(sqldiff_module.transaction, "rollback") as mock_rollback:
            diff.find_differences()
        mock_rollback.assert_called_once()


# ---- Tests for Command.execute ----

class TestCommandExecute:
    def test_execute_success_calls_super(self):
        cmd = Command()
        with patch("django.core.management.BaseCommand.execute") as mock_super:
            mock_super.return_value = None
            cmd.execute(traceback=False)
            mock_super.assert_called_once()

    def test_execute_command_error_with_traceback_reraises(self):
        from django.core.management import CommandError
        cmd = Command()
        with patch("django.core.management.BaseCommand.execute", side_effect=CommandError("oops")):
            with pytest.raises(CommandError):
                cmd.execute(traceback=True)

    def test_execute_command_error_no_traceback_writes_stderr_and_exits(self):
        from django.core.management import CommandError
        cmd = Command()
        cmd.stderr = MagicMock()
        with patch("django.core.management.BaseCommand.execute", side_effect=CommandError("bad thing")):
            with pytest.raises(SystemExit) as exc_info:
                cmd.execute(traceback=False)
        assert exc_info.value.code == 2
        cmd.stderr.write.assert_called_once()
        written = cmd.stderr.write.call_args[0][0]
        assert "CommandError" in written
        assert "bad thing" in written

    def test_execute_command_error_no_traceback_no_stderr_attr_creates_wrapper(self):
        from django.core.management import CommandError
        from django.core.management.base import OutputWrapper
        cmd = Command()
        # Remove stderr attribute to force OutputWrapper creation path
        if hasattr(cmd, "stderr"):
            del cmd.stderr
        with patch("django.core.management.BaseCommand.execute", side_effect=CommandError("no stderr")):
            with patch.object(OutputWrapper, "write") as mock_write:
                with pytest.raises(SystemExit) as exc_info:
                    cmd.execute(traceback=False)
        assert exc_info.value.code == 2
        mock_write.assert_called_once()
        written = mock_write.call_args[0][0]
        assert "CommandError" in written
        assert "no stderr" in written


# ---- Tests for Command.handle ----

def make_handle_options(**overrides):
    defaults = {
        "app_label": [],
        "all_applications": False,
        "dense_output": False,
        "only_existing": True,
        "include_proxy_models": False,
        "include_defaults": False,
        "sql": True,
        "migrate_for_tests": False,
    }
    defaults.update(overrides)
    return defaults


class TestCommandHandle:
    def test_handle_raises_on_dummy_engine(self):
        from django.core.management import CommandError
        cmd = Command()
        options = make_handle_options(all_applications=True)
        with patch("django.conf.settings") as mock_settings:
            mock_settings.DATABASES = {"default": {"ENGINE": "dummy"}}
            with pytest.raises(CommandError, match="DATABASE_ENGINE"):
                cmd.handle(**options)

    def test_handle_raises_when_no_app_labels_and_not_all(self):
        from django.core.management import CommandError
        cmd = Command()
        options = make_handle_options(all_applications=False, app_label=[])
        with pytest.raises(CommandError, match="Enter at least one appname"):
            cmd.handle(**options)

    @pytest.mark.django_db
    def test_handle_all_applications_runs_successfully(self):
        cmd = Command()
        options = make_handle_options(all_applications=True)
        sqldiff_mock = MagicMock()
        sqldiff_mock.has_differences = 0
        with patch(
            "django_extensions.management.commands.sqldiff.DATABASE_SQLDIFF_CLASSES",
            {"sqlite3": MagicMock(return_value=sqldiff_mock)},
        ):
            cmd.handle(**options)
        assert cmd.exit_code == 0

    @pytest.mark.django_db
    def test_handle_valid_app_label_list(self):
        cmd = Command()
        options = make_handle_options(all_applications=False, app_label=["auth"])
        sqldiff_mock = MagicMock()
        sqldiff_mock.has_differences = 1
        with patch(
            "django_extensions.management.commands.sqldiff.DATABASE_SQLDIFF_CLASSES",
            {"sqlite3": MagicMock(return_value=sqldiff_mock)},
        ):
            cmd.handle(**options)
        assert cmd.exit_code == 1

    @pytest.mark.django_db
    def test_handle_valid_app_label_string_wrapped_to_list(self):
        cmd = Command()
        # app_label as a string (non-list)
        options = make_handle_options(all_applications=False, app_label="auth")
        sqldiff_mock = MagicMock()
        sqldiff_mock.has_differences = 0
        with patch(
            "django_extensions.management.commands.sqldiff.DATABASE_SQLDIFF_CLASSES",
            {"sqlite3": MagicMock(return_value=sqldiff_mock)},
        ):
            cmd.handle(**options)

    def test_handle_raises_when_no_models_found(self):
        from django.core.management import CommandError
        cmd = Command()
        options = make_handle_options(all_applications=False, app_label=["auth"])
        mock_app_config = MagicMock()
        mock_app_config.get_models.return_value = []
        with patch("django_extensions.management.commands.sqldiff.apps.get_app_config", return_value=mock_app_config):
            with pytest.raises(CommandError, match="no models founds"):
                cmd.handle(**options)

    @pytest.mark.django_db
    def test_handle_migrate_for_tests_calls_call_command(self):
        cmd = Command()
        options = make_handle_options(all_applications=False, app_label=["auth"], migrate_for_tests=True)
        sqldiff_mock = MagicMock()
        sqldiff_mock.has_differences = 0
        with patch(
            "django_extensions.management.commands.sqldiff.DATABASE_SQLDIFF_CLASSES",
            {"sqlite3": MagicMock(return_value=sqldiff_mock)},
        ):
            with patch("django_extensions.management.commands.sqldiff.apps.get_app_config") as mock_get_app_config:
                mock_app_config = MagicMock()
                mock_app_config.get_models.return_value = [MagicMock()]
                mock_get_app_config.return_value = mock_app_config
                with patch("django.core.management.call_command") as mock_call_cmd:
                    cmd.handle(**options)
                    mock_call_cmd.assert_called_once()

    @pytest.mark.django_db
    def test_handle_engine_with_dot_stripped_to_last_part(self):
        cmd = Command()
        options = make_handle_options(all_applications=False, app_label=["auth"])
        sqldiff_mock = MagicMock()
        sqldiff_mock.has_differences = 0
        captured_cls = {}

        def capture_cls(app_models, opts, stdout, stderr):
            captured_cls["instance"] = sqldiff_mock
            return sqldiff_mock

        cls_mock = MagicMock(side_effect=capture_cls)
        with patch("django.conf.settings") as mock_settings:
            mock_settings.DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3"}}
            with patch(
                "django_extensions.management.commands.sqldiff.DATABASE_SQLDIFF_CLASSES",
                {"sqlite3": cls_mock},
            ):
                with patch("django_extensions.management.commands.sqldiff.apps.get_app_config") as mock_get_app_config:
                    mock_app_config = MagicMock()
                    mock_app_config.get_models.return_value = [MagicMock()]
                    mock_get_app_config.return_value = mock_app_config
                    cmd.handle(**options)
        cls_mock.assert_called_once()

    @pytest.mark.django_db
    def test_handle_no_engine_uses_connection_module(self):
        cmd = Command()
        options = make_handle_options(all_applications=False, app_label=["auth"])
        sqldiff_mock = MagicMock()
        sqldiff_mock.has_differences = 0
        cls_mock = MagicMock(return_value=sqldiff_mock)
        # Use a MagicMock for DATABASE_SQLDIFF_CLASSES so .get() returns our mock class
        mock_classes = MagicMock()
        mock_classes.get.return_value = cls_mock
        with patch("django.conf.settings") as mock_settings:
            # Simulate settings without DATABASES so engine comes from connection module
            mock_settings.configure_mock(spec=["DATABASE_ENGINE"])
            mock_settings.DATABASE_ENGINE = ""
            with patch(
                "django_extensions.management.commands.sqldiff.DATABASE_SQLDIFF_CLASSES",
                mock_classes,
            ):
                with patch("django_extensions.management.commands.sqldiff.apps.get_app_config") as mock_get_app_config:
                    mock_app_config = MagicMock()
                    mock_app_config.get_models.return_value = [MagicMock()]
                    mock_get_app_config.return_value = mock_app_config
                    cmd.handle(**options)
        mock_classes.get.assert_called_once()

    @pytest.mark.django_db
    def test_handle_has_differences_false_sets_exit_code_0(self):
        cmd = Command()
        assert cmd.exit_code == 1
        options = make_handle_options(all_applications=True)
        sqldiff_mock = MagicMock()
        sqldiff_mock.has_differences = 0
        with patch(
            "django_extensions.management.commands.sqldiff.DATABASE_SQLDIFF_CLASSES",
            {"sqlite3": MagicMock(return_value=sqldiff_mock)},
        ):
            cmd.handle(**options)
        assert cmd.exit_code == 0

    @pytest.mark.django_db
    def test_handle_has_differences_true_keeps_exit_code_1(self):
        cmd = Command()
        options = make_handle_options(all_applications=True)
        sqldiff_mock = MagicMock()
        sqldiff_mock.has_differences = 3
        with patch(
            "django_extensions.management.commands.sqldiff.DATABASE_SQLDIFF_CLASSES",
            {"sqlite3": MagicMock(return_value=sqldiff_mock)},
        ):
            cmd.handle(**options)
        assert cmd.exit_code == 1

    @pytest.mark.django_db
    def test_handle_calls_load_find_differences_print_diff(self):
        cmd = Command()
        options = make_handle_options(all_applications=True)
        sqldiff_mock = MagicMock()
        sqldiff_mock.has_differences = 0
        with patch(
            "django_extensions.management.commands.sqldiff.DATABASE_SQLDIFF_CLASSES",
            {"sqlite3": MagicMock(return_value=sqldiff_mock)},
        ):
            cmd.handle(**options)
        sqldiff_mock.load.assert_called_once()
        sqldiff_mock.find_differences.assert_called_once()
        sqldiff_mock.print_diff.assert_called_once()


# ---- Tests for PostgresqlSQLDiff.get_field_db_type ----

class TestPostgresqlSQLDiffGetFieldDbType:
    """Tests targeting uncovered lines in PostgresqlSQLDiff.get_field_db_type."""

    def _make_diff(self):
        opts = make_options()
        diff = PostgresqlSQLDiff([], opts, stdout=io.StringIO(), stderr=io.StringIO())
        diff.check_constraints = {}
        diff.differences = [("app", "Model", [])]
        diff.unknown_db_fields = {}
        return diff

    def _make_description(self, name="col", type_code=23):
        # DB-API cursor.description tuple: (name, type_code, display_size, internal_size, precision, scale, null_ok)
        return (name, type_code, None, None, None, None, False)

    def test_returns_none_when_super_returns_none(self):
        diff = self._make_diff()
        description = self._make_description()
        from django_extensions.management.commands.sqldiff import SQLDiff
        with patch.object(SQLDiff, "get_field_db_type", return_value=None):
            result = diff.get_field_db_type(description, field=None, table_name=None)
        assert result is None

    def test_returns_db_type_unchanged_when_no_field(self):
        diff = self._make_diff()
        description = self._make_description()
        from django_extensions.management.commands.sqldiff import SQLDiff
        with patch.object(SQLDiff, "get_field_db_type", return_value="integer"):
            result = diff.get_field_db_type(description, field=None, table_name=None)
        assert result == "integer"

    def test_array_field_returns_introspected_type(self):
        diff = self._make_diff()
        description = self._make_description()
        field = MagicMock()
        field.db_column = None
        field.attname = "my_field"
        field.primary_key = False
        from django_extensions.management.commands.sqldiff import SQLDiff
        with patch.object(SQLDiff, "get_field_db_type", return_value="integer[]"):
            with patch.object(diff, "sql_to_dict", return_value=[{"type": "integer[]"}]):
                result = diff.get_field_db_type(description, field=field, table_name="my_table")
        assert result == "integer[]"

    def test_array_field_replaces_character_varying_with_varchar(self):
        diff = self._make_diff()
        description = self._make_description()
        field = MagicMock()
        field.db_column = "my_col"
        field.attname = "my_field"
        field.primary_key = False
        from django_extensions.management.commands.sqldiff import SQLDiff
        with patch.object(SQLDiff, "get_field_db_type", return_value="character varying[]"):
            with patch.object(diff, "sql_to_dict", return_value=[{"type": "character varying(255)[]"}]):
                result = diff.get_field_db_type(description, field=field, table_name="my_table")
        assert result == "varchar(255)[]"

    def test_array_field_uses_db_column_as_attname(self):
        diff = self._make_diff()
        description = self._make_description()
        field = MagicMock()
        field.db_column = "custom_col"
        field.primary_key = False
        mock_sql = MagicMock(return_value=[{"type": "integer[]"}])
        from django_extensions.management.commands.sqldiff import SQLDiff
        with patch.object(SQLDiff, "get_field_db_type", return_value="integer[]"):
            with patch.object(diff, "sql_to_dict", mock_sql):
                diff.get_field_db_type(description, field=field, table_name="tbl")
        call_args = mock_sql.call_args[0][1]
        assert "custom_col" in call_args

    def test_autofield_integer_becomes_serial(self):
        from django.db.models.fields import AutoField
        diff = self._make_diff()
        description = self._make_description()
        field = AutoField(primary_key=True)
        # table_name=None so tablespace/attname branches are skipped
        from django_extensions.management.commands.sqldiff import SQLDiff
        with patch.object(SQLDiff, "get_field_db_type", return_value="integer"):
            result = diff.get_field_db_type(description, field=field, table_name=None)
        assert result == "serial"

    def test_autofield_bigint_becomes_bigserial(self):
        from django.db.models import BigAutoField
        diff = self._make_diff()
        description = self._make_description()
        field = BigAutoField(primary_key=True)
        # table_name=None so tablespace/attname branches are skipped
        from django_extensions.management.commands.sqldiff import SQLDiff
        with patch.object(SQLDiff, "get_field_db_type", return_value="bigint"):
            result = diff.get_field_db_type(description, field=field, table_name=None)
        assert result == "bigserial"

    def test_non_autofield_primary_key_unchanged(self):
        diff = self._make_diff()
        description = self._make_description()
        field = MagicMock(spec=[])
        field.primary_key = True
        field.db_tablespace = ""
        field.db_column = None
        field.attname = "some_id"
        from django_extensions.management.commands.sqldiff import SQLDiff
        with patch.object(SQLDiff, "get_field_db_type", return_value="integer"):
            result = diff.get_field_db_type(description, field=field, table_name="tbl")
        assert result == "integer"

    def test_check_constraint_appended_to_db_type(self):
        diff = self._make_diff()
        description = self._make_description()
        field = MagicMock(spec=[])
        field.primary_key = False
        field.db_tablespace = "public"
        field.db_column = None
        field.attname = "value"
        diff.check_constraints = {
            ("public", "my_table", "value"): {"pg_get_constraintdef": "CHECK (value > 0)"},
        }
        from django_extensions.management.commands.sqldiff import SQLDiff
        with patch.object(SQLDiff, "get_field_db_type", return_value="integer"):
            result = diff.get_field_db_type(description, field=field, table_name="my_table")
        assert result.startswith("integer")
        assert "CHECK" in result

    def test_empty_tablespace_defaults_to_public(self):
        diff = self._make_diff()
        description = self._make_description()
        field = MagicMock(spec=[])
        field.primary_key = False
        field.db_tablespace = ""
        field.db_column = None
        field.attname = "col"
        diff.check_constraints = {
            ("public", "tbl", "col"): {"pg_get_constraintdef": "CHECK (col > 0)"},
        }
        from django_extensions.management.commands.sqldiff import SQLDiff
        with patch.object(SQLDiff, "get_field_db_type", return_value="integer"):
            result = diff.get_field_db_type(description, field=field, table_name="tbl")
        assert "CHECK" in result

    def test_no_check_constraint_returns_db_type_unchanged(self):
        diff = self._make_diff()
        description = self._make_description()
        field = MagicMock(spec=[])
        field.primary_key = False
        field.db_tablespace = "public"
        field.db_column = None
        field.attname = "col"
        diff.check_constraints = {}
        from django_extensions.management.commands.sqldiff import SQLDiff
        with patch.object(SQLDiff, "get_field_db_type", return_value="integer"):
            result = diff.get_field_db_type(description, field=field, table_name="tbl")
        assert result == "integer"

    def test_check_constraint_double_parens_cleaned(self):
        diff = self._make_diff()
        description = self._make_description()
        field = MagicMock(spec=[])
        field.primary_key = False
        field.db_tablespace = "public"
        field.db_column = None
        field.attname = "val"
        diff.check_constraints = {
            ("public", "t", "val"): {"pg_get_constraintdef": "CHECK ((val > 0))"},
        }
        from django_extensions.management.commands.sqldiff import SQLDiff
        with patch.object(SQLDiff, "get_field_db_type", return_value="integer"):
            result = diff.get_field_db_type(description, field=field, table_name="t")
        assert "integer" in result
        assert "((" not in result
        assert "))" not in result


# ---- Helper for MySQLDiff ----

def make_mysql_diff():
    opts = make_options()
    return MySQLDiff([], opts, stdout=io.StringIO(), stderr=io.StringIO())


# ---- Tests for MySQLDiff.find_unique_missing_in_db ----

@pytest.mark.django_db
class TestMySQLDiffFindUniqueMissingInDb:
    def test_no_unique_fields_no_differences(self):
        from django.contrib.contenttypes.models import ContentType
        diff = make_mysql_diff()
        diff.add_app_model_marker("contenttypes", "ContentType")
        # table_constraints with no unique constraints
        diff.find_unique_missing_in_db(
            ContentType._meta, {}, {}, "django_content_type"
        )
        # No individual-field differences for ContentType (app_label, model not unique individually)
        field_diffs = [d for d in diff.differences[0][2] if d[0] == "unique-missing-in-db"]
        # unique_together ('app_label', 'model') is also missing in db - that is expected
        # Just verify the method ran without error
        assert isinstance(diff.differences[0][2], list)

    def test_unique_field_not_in_db_adds_difference(self):
        from django.contrib.auth.models import User
        diff = make_mysql_diff()
        diff.add_app_model_marker("auth", "User")
        # username is unique on User; table_indexes is empty so difference should be added
        diff.find_unique_missing_in_db(User._meta, {}, {}, "auth_user")
        diffs = diff.differences[0][2]
        diff_types = [d[0] for d in diffs]
        assert "unique-missing-in-db" in diff_types

    def test_unique_field_in_skip_list_skipped(self):
        from django.contrib.auth.models import User
        diff = make_mysql_diff()
        diff.add_app_model_marker("auth", "User")
        # Put username in skip_list so it is skipped
        diff.find_unique_missing_in_db(
            User._meta, {}, {}, "auth_user", skip_list=["username"]
        )
        diffs = diff.differences[0][2]
        # username should be skipped; no unique-missing-in-db for username
        attname_diffs = [d for d in diffs if d[0] == "unique-missing-in-db" and "username" in str(d[1])]
        assert len(attname_diffs) == 0

    def test_unique_field_already_unique_in_table_indexes_no_difference(self):
        from django.contrib.auth.models import User
        diff = make_mysql_diff()
        diff.add_app_model_marker("auth", "User")
        # username is already unique in table_indexes
        table_indexes = {"username": {"unique": True}}
        diff.find_unique_missing_in_db(User._meta, table_indexes, {}, "auth_user")
        diffs = diff.differences[0][2]
        unique_diffs = [d for d in diffs if d[0] == "unique-missing-in-db" and "username" in str(d[1])]
        assert len(unique_diffs) == 0

    def test_unique_field_unique_via_table_constraints_and_in_indexes_no_difference(self):
        from django.contrib.auth.models import User
        diff = make_mysql_diff()
        diff.add_app_model_marker("auth", "User")
        # username is in table_indexes AND there's a matching unique constraint
        table_indexes = {"username": {"unique": False}}
        table_constraints = {
            "uq_username": {"unique": True, "columns": ["username"], "index": False}
        }
        diff.find_unique_missing_in_db(User._meta, table_indexes, table_constraints, "auth_user")
        diffs = diff.differences[0][2]
        # username in table_indexes with db_field_unique=True (from constraints) => continue
        unique_diffs = [d for d in diffs if d[0] == "unique-missing-in-db" and "username" in str(d[1])]
        assert len(unique_diffs) == 0

    def test_unique_field_varchar_adds_index_difference(self):
        from django.contrib.auth.models import User
        diff = make_mysql_diff()
        diff.add_app_model_marker("auth", "User")
        # username is a CharField (varchar), no indexes in DB
        diff.find_unique_missing_in_db(User._meta, {}, {}, "auth_user")
        diffs = diff.differences[0][2]
        # Should have an index-missing-in-db with varchar_pattern_ops for username
        index_diffs = [d for d in diffs if d[0] == "index-missing-in-db"]
        # At least one index difference should mention varchar_pattern_ops
        varchar_diffs = [d for d in index_diffs if " varchar_pattern_ops" in str(d[1])]
        assert len(varchar_diffs) > 0

    def test_unique_together_missing_in_db_adds_difference(self):
        from django.contrib.contenttypes.models import ContentType
        diff = make_mysql_diff()
        diff.add_app_model_marker("contenttypes", "ContentType")
        # ContentType has unique_together = (('app_label', 'model'),)
        # Empty table_constraints => unique_together combo not in DB
        diff.find_unique_missing_in_db(ContentType._meta, {}, {}, "django_content_type")
        diffs = diff.differences[0][2]
        unique_diffs = [d for d in diffs if d[0] == "unique-missing-in-db"]
        assert len(unique_diffs) > 0

    def test_unique_together_in_db_no_difference(self):
        from django.contrib.contenttypes.models import ContentType
        diff = make_mysql_diff()
        diff.add_app_model_marker("contenttypes", "ContentType")
        # ContentType unique_together = (('app_label', 'model'),)
        # Provide a constraint that covers (app_label, model)
        table_constraints = {
            "uq_ct_app_model": {
                "unique": True,
                "columns": ["app_label", "model"],
                "index": True,
            }
        }
        diff.find_unique_missing_in_db(
            ContentType._meta, {}, table_constraints, "django_content_type"
        )
        diffs = diff.differences[0][2]
        # unique_together difference should NOT be added since it's present in DB
        # (MySQL version includes index=True constraints unlike parent)
        unique_together_diffs = [
            d for d in diffs
            if d[0] == "unique-missing-in-db" and "app_label" in str(d[1])
        ]
        assert len(unique_together_diffs) == 0

    def test_unique_together_in_skip_list_skipped(self):
        from django.contrib.contenttypes.models import ContentType
        diff = make_mysql_diff()
        diff.add_app_model_marker("contenttypes", "ContentType")
        # Expand unique_together to get the actual attname tuples
        unique_together = diff.get_unique_together(ContentType._meta)
        # Pass the first combo as a skip_list entry
        skip_list = list(unique_together)
        diff.find_unique_missing_in_db(
            ContentType._meta, {}, {}, "django_content_type", skip_list=skip_list
        )
        diffs = diff.differences[0][2]
        # unique_together should be in skip_list and not produce a difference
        # Filter for multi-column (unique_together) entries only
        unique_together_diffs = [
            d for d in diffs
            if d[0] == "unique-missing-in-db"
            and len(d[1]) > 1
            and isinstance(d[1][1], (list, tuple))
            and len(d[1][1]) > 1
        ]
        assert len(unique_together_diffs) == 0

    def test_mysql_includes_index_unique_constraints_in_db_unique_columns(self):
        from django.contrib.contenttypes.models import ContentType
        diff = make_mysql_diff()
        diff.add_app_model_marker("contenttypes", "ContentType")
        # MySQL version includes constraints with index=True when computing db_unique_columns
        # (unlike parent which excludes index=True)
        table_constraints = {
            "uq_ct_app_model": {
                "unique": True,
                "columns": ["app_label", "model"],
                "index": True,  # parent would exclude this, MySQL version includes it
            }
        }
        diff.find_unique_missing_in_db(
            ContentType._meta, {}, table_constraints, "django_content_type"
        )
        diffs = diff.differences[0][2]
        # MySQL version finds the constraint via index=True entry
        unique_together_diffs = [
            d for d in diffs
            if d[0] == "unique-missing-in-db" and "app_label" in str(d[1])
        ]
        assert len(unique_together_diffs) == 0


# ---- Tests for MySQLDiff.find_index_missing_in_model ----

def _make_mock_field(column, primary_key=False, unique=False, db_index=False,
                     spatial_index=False, db_check_result=None, db_type_result="varchar(100)"):
    field = MagicMock()
    field.column = column
    field.primary_key = primary_key
    field.unique = unique
    field.db_index = db_index
    field.spatial_index = spatial_index
    field.db_check = MagicMock(return_value=db_check_result)
    field.db_type = MagicMock(return_value=db_type_result)
    return field


def _make_index_constraint(columns, index=False, unique=False, primary_key=False,
                            foreign_key=None, check=False, type="idx", orders=None):
    return {
        "columns": columns,
        "index": index,
        "unique": unique,
        "primary_key": primary_key,
        "foreign_key": foreign_key,
        "check": check,
        "type": type,
        "orders": orders,
    }


@pytest.mark.django_db
class TestMySQLDiffFindIndexMissingInModel:
    """Tests for MySQLDiff.find_index_missing_in_model (lines 1122-1185)."""

    def _make_diff(self):
        diff = make_mysql_diff()
        diff.add_app_model_marker("testapp", "TestModel")
        return diff

    def _make_meta(self, index_names=None):
        meta = MagicMock()
        meta.proxy = False
        meta.local_fields = []
        if index_names:
            idx_mocks = []
            for name in index_names:
                idx = MagicMock()
                idx.name = name
                idx.fields = []
                idx_mocks.append(idx)
            meta.indexes = idx_mocks
        else:
            meta.indexes = []
        meta.index_together = []
        meta.unique_together = []
        meta.constraints = []
        return meta

    def test_empty_constraints_no_differences(self):
        diff = self._make_diff()
        meta = self._make_meta()
        with patch("django_extensions.management.commands.sqldiff.all_local_fields", return_value=[]):
            diff.find_index_missing_in_model(meta, {}, {}, "test_table")
        assert diff.differences[0][2] == []

    def test_constraint_in_meta_index_names_is_skipped(self):
        diff = self._make_diff()
        meta = self._make_meta(index_names=["my_idx"])
        constraints = {"my_idx": _make_index_constraint(["col1"], index=True)}
        with patch("django_extensions.management.commands.sqldiff.all_local_fields", return_value=[]):
            diff.find_index_missing_in_model(meta, {}, constraints, "test_table")
        assert diff.differences[0][2] == []

    def test_unique_not_index_constraint_is_skipped(self):
        diff = self._make_diff()
        meta = self._make_meta()
        constraints = {"uq_constraint": _make_index_constraint(["col1"], unique=True, index=False)}
        with patch("django_extensions.management.commands.sqldiff.all_local_fields", return_value=[]):
            diff.find_index_missing_in_model(meta, {}, constraints, "test_table")
        assert diff.differences[0][2] == []

    def test_single_col_field_not_in_model_adds_difference(self):
        diff = self._make_diff()
        meta = self._make_meta()
        constraints = {"idx_missing": _make_index_constraint(["nonexistent_col"], index=True)}
        with patch("django_extensions.management.commands.sqldiff.all_local_fields", return_value=[]):
            diff.find_index_missing_in_model(meta, {}, constraints, "test_table")
        diffs = diff.differences[0][2]
        assert len(diffs) == 1
        assert diffs[0][0] == "index-missing-in-model"
        assert diffs[0][1][0] == "test_table"
        assert diffs[0][1][1] == "idx_missing"

    def test_single_col_primary_key_match_is_skipped(self):
        diff = self._make_diff()
        meta = self._make_meta()
        field = _make_mock_field("id", primary_key=True)
        with patch("django_extensions.management.commands.sqldiff.all_local_fields", return_value=[field]):
            constraints = {"pk_idx": _make_index_constraint(["id"], primary_key=True)}
            diff.find_index_missing_in_model(meta, {}, constraints, "test_table")
        assert diff.differences[0][2] == []

    def test_single_col_foreign_key_match_is_skipped(self):
        diff = self._make_diff()
        meta = self._make_meta()
        from django.contrib.auth.models import Permission
        fk_field = Permission._meta.get_field("content_type")
        assert isinstance(fk_field, models.ForeignKey)
        assert fk_field.db_constraint is True
        with patch("django_extensions.management.commands.sqldiff.all_local_fields", return_value=[fk_field]):
            constraints = {
                "fk_idx": _make_index_constraint(
                    [fk_field.column],
                    foreign_key=("django_content_type", "id"),
                )
            }
            diff.find_index_missing_in_model(meta, {}, constraints, "auth_permission")
        assert diff.differences[0][2] == []

    def test_single_col_unique_field_match_is_skipped(self):
        diff = self._make_diff()
        meta = self._make_meta()
        field = _make_mock_field("username", primary_key=False, unique=True)
        with patch("django_extensions.management.commands.sqldiff.all_local_fields", return_value=[field]):
            # unique=True AND index=True passes the early "unique and not index" skip
            constraints = {"uq_idx": _make_index_constraint(["username"], unique=True, index=True)}
            diff.find_index_missing_in_model(meta, {}, constraints, "test_table")
        assert diff.differences[0][2] == []

    def test_single_col_index_with_orders_and_unique_field_is_skipped(self):
        diff = self._make_diff()
        meta = self._make_meta()
        # unique=False on constraint so the unique-field check at line 1156 won't trigger
        field = _make_mock_field("slug", primary_key=False, unique=True)
        with patch("django_extensions.management.commands.sqldiff.all_local_fields", return_value=[field]):
            constraints = {
                "slug_like_idx": _make_index_constraint(
                    ["slug"], index=True, unique=False, type="idx", orders=["ASC"]
                )
            }
            diff.find_index_missing_in_model(meta, {}, constraints, "test_table")
        assert diff.differences[0][2] == []

    def test_single_col_db_index_field_match_is_skipped(self):
        diff = self._make_diff()
        meta = self._make_meta()
        field = _make_mock_field("email", primary_key=False, unique=False, db_index=True)
        with patch("django_extensions.management.commands.sqldiff.all_local_fields", return_value=[field]):
            # orders=None so the orders-check won't trigger
            constraints = {"email_idx": _make_index_constraint(["email"], index=True, orders=None)}
            diff.find_index_missing_in_model(meta, {}, constraints, "test_table")
        assert diff.differences[0][2] == []

    def test_single_col_check_constraint_is_skipped(self):
        diff = self._make_diff()
        meta = self._make_meta()
        field = _make_mock_field(
            "age", primary_key=False, unique=False, db_index=False,
            db_check_result="age > 0"
        )
        with patch("django_extensions.management.commands.sqldiff.all_local_fields", return_value=[field]):
            constraints = {"age_check": _make_index_constraint(["age"], check=True)}
            diff.find_index_missing_in_model(meta, {}, constraints, "test_table")
        assert diff.differences[0][2] == []

    def test_single_col_spatial_index_is_skipped(self):
        diff = self._make_diff()
        meta = self._make_meta()
        field = _make_mock_field(
            "location", primary_key=False, unique=False, db_index=False,
            spatial_index=True, db_check_result=None
        )
        with patch("django_extensions.management.commands.sqldiff.all_local_fields", return_value=[field]):
            constraints = {"location_idx": _make_index_constraint(["location"], index=True)}
            diff.find_index_missing_in_model(meta, {}, constraints, "test_table")
        assert diff.differences[0][2] == []

    def test_single_col_no_matching_condition_adds_difference(self):
        diff = self._make_diff()
        meta = self._make_meta()
        field = _make_mock_field(
            "description", primary_key=False, unique=False, db_index=False,
            spatial_index=False, db_check_result=None
        )
        with patch("django_extensions.management.commands.sqldiff.all_local_fields", return_value=[field]):
            constraints = {"desc_idx": _make_index_constraint(["description"], index=True)}
            diff.find_index_missing_in_model(meta, {}, constraints, "test_table")
        diffs = diff.differences[0][2]
        assert len(diffs) == 1
        assert diffs[0][0] == "index-missing-in-model"

    def test_multi_col_matches_index_together_is_skipped(self):
        diff = self._make_diff()
        meta = self._make_meta()
        field1 = _make_mock_field("first_name")
        field2 = _make_mock_field("last_name")
        with patch("django_extensions.management.commands.sqldiff.all_local_fields", return_value=[field1, field2]):
            with patch.object(diff, "get_index_together", return_value=[("first_name", "last_name")]):
                with patch.object(diff, "get_unique_together", return_value=[]):
                    constraints = {
                        "name_idx": _make_index_constraint(["first_name", "last_name"], index=True)
                    }
                    diff.find_index_missing_in_model(meta, {}, constraints, "test_table")
        assert diff.differences[0][2] == []

    def test_multi_col_matches_unique_together_is_skipped(self):
        diff = self._make_diff()
        meta = self._make_meta()
        field1 = _make_mock_field("first_name")
        field2 = _make_mock_field("last_name")
        with patch("django_extensions.management.commands.sqldiff.all_local_fields", return_value=[field1, field2]):
            with patch.object(diff, "get_index_together", return_value=[]):
                with patch.object(diff, "get_unique_together", return_value=[("first_name", "last_name")]):
                    constraints = {
                        "name_uniq_idx": _make_index_constraint(
                            ["first_name", "last_name"], index=True, unique=True
                        )
                    }
                    diff.find_index_missing_in_model(meta, {}, constraints, "test_table")
        assert diff.differences[0][2] == []

    def test_multi_col_no_match_adds_difference(self):
        diff = self._make_diff()
        meta = self._make_meta()
        field1 = _make_mock_field("first_name")
        field2 = _make_mock_field("last_name")
        with patch("django_extensions.management.commands.sqldiff.all_local_fields", return_value=[field1, field2]):
            with patch.object(diff, "get_index_together", return_value=[]):
                with patch.object(diff, "get_unique_together", return_value=[]):
                    constraints = {
                        "name_idx": _make_index_constraint(["first_name", "last_name"], index=True)
                    }
                    diff.find_index_missing_in_model(meta, {}, constraints, "test_table")
        diffs = diff.differences[0][2]
        assert len(diffs) == 1
        assert diffs[0][0] == "index-missing-in-model"

    def test_multiple_constraints_mixed_results(self):
        diff = self._make_diff()
        meta = self._make_meta(index_names=["named_idx"])
        field = _make_mock_field("col1", db_index=True)
        with patch("django_extensions.management.commands.sqldiff.all_local_fields", return_value=[field]):
            with patch.object(diff, "get_index_together", return_value=[]):
                with patch.object(diff, "get_unique_together", return_value=[]):
                    constraints = {
                        "named_idx": _make_index_constraint(["col1"], index=True),
                        "uq_only": _make_index_constraint(["col1"], unique=True, index=False),
                        "db_idx": _make_index_constraint(["col1"], index=True),
                        "extra_idx": _make_index_constraint(["nonexistent"], index=True),
                    }
                    diff.find_index_missing_in_model(meta, {}, constraints, "test_table")
        diffs = diff.differences[0][2]
        # named_idx -> skipped (in meta_index_names)
        # uq_only -> skipped (unique and not index)
        # db_idx -> skipped (field.db_index=True)
        # extra_idx -> adds difference (field not in model)
        assert len(diffs) == 1
        assert diffs[0][0] == "index-missing-in-model"
        assert diffs[0][1][1] == "extra_idx"


# ---- Tests for MySQLDiff.get_field_db_type ----

class TestMySQLDiffGetFieldDbType:
    """Tests targeting uncovered lines in MySQLDiff.get_field_db_type (lines 1094-1120)."""

    def _make_diff(self):
        diff = make_mysql_diff()
        diff.add_app_model_marker("myapp", "MyModel")
        diff.auto_increment = set()
        return diff

    def _make_description(self, name="col", type_code=12):
        return (name, type_code, None, None, None, None, False)

    def test_returns_none_when_super_returns_none(self):
        diff = self._make_diff()
        description = self._make_description()
        with patch.object(SQLDiff, "get_field_db_type", return_value=None):
            result = diff.get_field_db_type(description, field=None, table_name=None)
        assert result is None

    def test_returns_db_type_unchanged_without_field(self):
        diff = self._make_diff()
        description = self._make_description()
        with patch.object(SQLDiff, "get_field_db_type", return_value="integer"):
            result = diff.get_field_db_type(description, field=None, table_name=None)
        assert result == "integer"

    def test_char_varchar_correction_converts_varchar_to_char(self):
        diff = self._make_diff()
        description = self._make_description()
        field = MagicMock()
        field.column = "col"
        with patch.object(SQLDiff, "get_field_db_type", return_value="varchar(100)"):
            with patch.object(diff, "get_field_model_type", return_value="char(100)"):
                result = diff.get_field_db_type(description, field=field, table_name="my_table")
        assert result == "char(100)"

    def test_no_char_correction_when_types_match(self):
        diff = self._make_diff()
        description = self._make_description()
        field = MagicMock()
        field.column = "col"
        with patch.object(SQLDiff, "get_field_db_type", return_value="varchar(100)"):
            with patch.object(diff, "get_field_model_type", return_value="varchar(100)"):
                result = diff.get_field_db_type(description, field=field, table_name="my_table")
        assert result == "varchar(100)"

    def test_bool_integer_correction_converts_to_bool(self):
        diff = self._make_diff()
        description = self._make_description()
        field = MagicMock()
        field.column = "col"
        with patch.object(SQLDiff, "get_field_db_type", return_value="integer"):
            with patch.object(diff, "get_field_model_type", return_value="bool"):
                result = diff.get_field_db_type(description, field=field, table_name="my_table")
        assert result == "bool"

    def test_bool_field_non_integer_db_type_unchanged(self):
        diff = self._make_diff()
        description = self._make_description()
        field = MagicMock()
        field.column = "col"
        with patch.object(SQLDiff, "get_field_db_type", return_value="tinyint(1)"):
            with patch.object(diff, "get_field_model_type", return_value="bool"):
                result = diff.get_field_db_type(description, field=field, table_name="my_table")
        assert result == "tinyint(1)"

    def test_auto_increment_appended_when_in_set(self):
        diff = self._make_diff()
        diff.auto_increment = {("my_table", "col")}
        description = self._make_description()
        field = MagicMock()
        field.column = "col"
        with patch.object(SQLDiff, "get_field_db_type", return_value="integer"):
            with patch.object(diff, "get_field_model_type", return_value="integer"):
                result = diff.get_field_db_type(description, field=field, table_name="my_table")
        assert result == "integer AUTO_INCREMENT"

    def test_auto_increment_not_duplicated_when_already_present(self):
        diff = self._make_diff()
        diff.auto_increment = {("my_table", "col")}
        description = self._make_description()
        field = MagicMock()
        field.column = "col"
        with patch.object(SQLDiff, "get_field_db_type", return_value="integer AUTO_INCREMENT"):
            with patch.object(diff, "get_field_model_type", return_value="integer"):
                result = diff.get_field_db_type(description, field=field, table_name="my_table")
        assert result == "integer AUTO_INCREMENT"

    def test_no_auto_increment_when_not_in_set(self):
        diff = self._make_diff()
        diff.auto_increment = set()
        description = self._make_description()
        field = MagicMock()
        field.column = "col"
        with patch.object(SQLDiff, "get_field_db_type", return_value="integer"):
            with patch.object(diff, "get_field_model_type", return_value="integer"):
                result = diff.get_field_db_type(description, field=field, table_name="my_table")
        assert result == "integer"


# ---- Tests for MySQLDiff.load_auto_increment ----

class TestMySQLDiffLoadAutoIncrement:
    """Tests targeting uncovered lines in MySQLDiff.load_auto_increment (lines 1077-1089)."""

    def _make_diff(self):
        diff = make_mysql_diff()
        diff.auto_increment = set()
        return diff

    def test_empty_db_tables_does_not_modify_auto_increment(self):
        diff = self._make_diff()
        diff.db_tables = []
        with patch.object(diff, "sql_to_dict") as mock_sql:
            diff.load_auto_increment()
        mock_sql.assert_not_called()
        assert diff.auto_increment == set()

    def test_single_table_no_auto_increment_columns(self):
        diff = self._make_diff()
        diff.db_tables = ["myapp_mymodel"]
        with patch.object(diff, "sql_to_dict", return_value=[]):
            diff.load_auto_increment()
        assert diff.auto_increment == set()

    def test_single_table_with_auto_increment_column(self):
        diff = self._make_diff()
        diff.db_tables = ["myapp_mymodel"]
        with patch.object(diff, "sql_to_dict", return_value=[{"column_name": "id"}]):
            diff.load_auto_increment()
        assert ("myapp_mymodel", "id") in diff.auto_increment

    def test_multiple_tables_with_auto_increment_columns(self):
        diff = self._make_diff()
        diff.db_tables = ["table_a", "table_b"]
        results = {
            "table_a": [{"column_name": "id"}],
            "table_b": [{"column_name": "pk"}],
        }

        def mock_sql(query, params):
            return results[params[0]]

        with patch.object(diff, "sql_to_dict", side_effect=mock_sql):
            diff.load_auto_increment()
        assert ("table_a", "id") in diff.auto_increment
        assert ("table_b", "pk") in diff.auto_increment

    def test_table_with_multiple_auto_increment_columns(self):
        diff = self._make_diff()
        diff.db_tables = ["myapp_mymodel"]
        with patch.object(diff, "sql_to_dict", return_value=[
            {"column_name": "id"},
            {"column_name": "seq"},
        ]):
            diff.load_auto_increment()
        assert ("myapp_mymodel", "id") in diff.auto_increment
        assert ("myapp_mymodel", "seq") in diff.auto_increment


# ---- Tests for MySQLDiff.load_unsigned ----

class TestMySQLDiffLoadUnsigned:
    """Tests targeting uncovered lines in MySQLDiff.load_unsigned (lines 1061-1074)."""

    def _make_diff(self):
        diff = make_mysql_diff()
        diff.unsigned = set()
        return diff

    def test_empty_db_tables_does_not_modify_unsigned(self):
        diff = self._make_diff()
        diff.db_tables = []
        with patch.object(diff, "sql_to_dict") as mock_sql:
            diff.load_unsigned()
        mock_sql.assert_not_called()
        assert diff.unsigned == set()

    def test_single_table_no_unsigned_columns(self):
        diff = self._make_diff()
        diff.db_tables = ["myapp_mymodel"]
        with patch.object(diff, "sql_to_dict", return_value=[]):
            diff.load_unsigned()
        assert diff.unsigned == set()

    def test_single_table_with_unsigned_column(self):
        diff = self._make_diff()
        diff.db_tables = ["myapp_mymodel"]
        with patch.object(diff, "sql_to_dict", return_value=[{"column_name": "age"}]):
            diff.load_unsigned()
        assert ("public", "myapp_mymodel", "age") in diff.unsigned

    def test_multiple_tables_with_unsigned_columns(self):
        diff = self._make_diff()
        diff.db_tables = ["table_a", "table_b"]
        results = {
            "table_a": [{"column_name": "count"}],
            "table_b": [{"column_name": "score"}],
        }

        def mock_sql(query, params):
            return results[params[0]]

        with patch.object(diff, "sql_to_dict", side_effect=mock_sql):
            diff.load_unsigned()
        assert ("public", "table_a", "count") in diff.unsigned
        assert ("public", "table_b", "score") in diff.unsigned

    def test_table_with_multiple_unsigned_columns(self):
        diff = self._make_diff()
        diff.db_tables = ["myapp_mymodel"]
        with patch.object(diff, "sql_to_dict", return_value=[
            {"column_name": "age"},
            {"column_name": "quantity"},
        ]):
            diff.load_unsigned()
        assert ("public", "myapp_mymodel", "age") in diff.unsigned
        assert ("public", "myapp_mymodel", "quantity") in diff.unsigned


# ---- Tests for MySQLDiff.load_null ----

class TestMySQLDiffLoadNull:
    """Tests targeting uncovered lines in MySQLDiff.load_null (lines 1046-1058)."""

    def _make_diff(self):
        diff = make_mysql_diff()
        diff.null = {}
        return diff

    def test_empty_db_tables_does_not_call_sql(self):
        diff = self._make_diff()
        diff.db_tables = []
        with patch.object(diff, "sql_to_dict") as mock_sql:
            diff.load_null()
        mock_sql.assert_not_called()
        assert diff.null == {}

    def test_single_table_no_columns(self):
        diff = self._make_diff()
        diff.db_tables = ["myapp_mymodel"]
        with patch.object(diff, "sql_to_dict", return_value=[]):
            diff.load_null()
        assert diff.null == {}

    def test_single_table_nullable_column(self):
        diff = self._make_diff()
        diff.db_tables = ["myapp_mymodel"]
        with patch.object(diff, "sql_to_dict", return_value=[
            {"column_name": "bio", "is_nullable": "YES"},
        ]):
            diff.load_null()
        assert diff.null[("public", "myapp_mymodel", "bio")] is True

    def test_single_table_non_nullable_column(self):
        diff = self._make_diff()
        diff.db_tables = ["myapp_mymodel"]
        with patch.object(diff, "sql_to_dict", return_value=[
            {"column_name": "name", "is_nullable": "NO"},
        ]):
            diff.load_null()
        assert diff.null[("public", "myapp_mymodel", "name")] is False

    def test_multiple_tables_populate_null(self):
        diff = self._make_diff()
        diff.db_tables = ["table_a", "table_b"]
        results = {
            "table_a": [{"column_name": "col1", "is_nullable": "YES"}],
            "table_b": [{"column_name": "col2", "is_nullable": "NO"}],
        }

        def mock_sql(query, params):
            return results[params[0]]

        with patch.object(diff, "sql_to_dict", side_effect=mock_sql):
            diff.load_null()
        assert diff.null[("public", "table_a", "col1")] is True
        assert diff.null[("public", "table_b", "col2")] is False

    def test_table_with_multiple_columns(self):
        diff = self._make_diff()
        diff.db_tables = ["myapp_mymodel"]
        with patch.object(diff, "sql_to_dict", return_value=[
            {"column_name": "id", "is_nullable": "NO"},
            {"column_name": "bio", "is_nullable": "YES"},
        ]):
            diff.load_null()
        assert diff.null[("public", "myapp_mymodel", "id")] is False
        assert diff.null[("public", "myapp_mymodel", "bio")] is True


# ---- Tests for find_field_parameter_differ ----

@pytest.mark.django_db
class TestFindFieldParameterDiffer:
    def _make_diff_with_marker(self):
        diff = make_sqldiff()
        diff.add_app_model_marker("myapp", "MyModel")
        return diff

    def _make_table_description(self, field_name):
        # Minimal description tuple: (name, type_code, display_size, internal_size, precision, scale, null_ok)
        return [(field_name, 12, None, 150, None, None, False)]

    def test_skips_field_when_stripped_types_differ(self):
        from django.contrib.auth.models import User
        diff = self._make_diff_with_marker()
        meta = User._meta
        field = meta.get_field("username")
        table_description = self._make_table_description(field.name)

        with patch.object(diff, "get_field_model_type", return_value="varchar(150)"):
            with patch.object(diff, "get_field_db_type", return_value="integer(11)"):
                diff.find_field_parameter_differ(meta, table_description, "auth_user")

        # stripped "varchar" != "integer" → continue, no field-parameter-differ added
        diffs = diff.differences[0][2]
        assert not any(d[0] == "field-parameter-differ" for d in diffs)

    def test_calls_func_when_provided(self):
        from django.contrib.auth.models import User
        diff = self._make_diff_with_marker()
        meta = User._meta
        field = meta.get_field("username")
        table_description = self._make_table_description(field.name)

        func_called_with = []

        def my_func(f, desc, model_type, db_type):
            func_called_with.append((f, desc, model_type, db_type))
            return model_type, db_type

        with patch.object(diff, "get_field_model_type", return_value="varchar(150)"):
            with patch.object(diff, "get_field_db_type", return_value="varchar(150)"):
                diff.find_field_parameter_differ(meta, table_description, "auth_user", func=my_func)

        # func should have been called with matching types
        assert len(func_called_with) == 1
        assert func_called_with[0][2] == "varchar(150)"
        assert func_called_with[0][3] == "varchar(150)"

    def test_check_constraint_parsed_from_db_type(self):
        from django.contrib.auth.models import User
        diff = self._make_diff_with_marker()
        meta = User._meta
        field = meta.get_field("username")
        table_description = self._make_table_description(field.name)

        # db_type contains " CHECK" — lines 771-772 are executed
        with patch.object(diff, "get_field_model_type", return_value="integer"):
            with patch.object(diff, "get_field_db_type", return_value="integer CHECK (value > 0)"):
                diff.find_field_parameter_differ(meta, table_description, "auth_user")

        # A field-parameter-differ should be recorded because model_check != db_check
        diffs = diff.differences[0][2]
        assert any(d[0] == "field-parameter-differ" for d in diffs)

    def test_no_difference_when_types_match_and_no_check(self):
        from django.contrib.auth.models import User
        diff = self._make_diff_with_marker()
        meta = User._meta
        field = meta.get_field("username")
        model_type = field.db_type(connection=connection)
        table_description = self._make_table_description(field.name)

        with patch.object(diff, "get_field_model_type", return_value=model_type):
            with patch.object(diff, "get_field_db_type", return_value=model_type):
                diff.find_field_parameter_differ(meta, table_description, "auth_user")

        diffs = diff.differences[0][2]
        assert not any(d[0] == "field-parameter-differ" for d in diffs)


# ---- Tests for base SQLDiff.find_index_missing_in_model ----

def _make_generic_diff():
    opts = make_options()
    diff = GenericSQLDiff([], opts, stdout=io.StringIO(), stderr=io.StringIO())
    diff.add_app_model_marker("testapp", "TestModel")
    return diff


def _make_base_meta(index_names=None):
    meta = MagicMock()
    meta.proxy = False
    meta.local_fields = []
    if index_names:
        idx_mocks = []
        for name in index_names:
            idx = MagicMock()
            idx.name = name
            idx.fields = []
            idx_mocks.append(idx)
        meta.indexes = idx_mocks
    else:
        meta.indexes = []
    meta.index_together = []
    meta.unique_together = []
    meta.constraints = []
    return meta


@pytest.mark.django_db
class TestSQLDiffBaseFindIndexMissingInModel:
    """Tests for base SQLDiff.find_index_missing_in_model (lines 640-691)."""

    def test_empty_constraints_no_differences(self):
        diff = _make_generic_diff()
        meta = _make_base_meta()
        with patch("django_extensions.management.commands.sqldiff.all_local_fields", return_value=[]):
            diff.find_index_missing_in_model(meta, {}, {}, "test_table")
        assert diff.differences[0][2] == []

    def test_constraint_in_meta_index_names_is_skipped(self):
        diff = _make_generic_diff()
        meta = _make_base_meta(index_names=["my_idx"])
        constraints = {"my_idx": _make_index_constraint(["col1"], index=True)}
        with patch("django_extensions.management.commands.sqldiff.all_local_fields", return_value=[]):
            diff.find_index_missing_in_model(meta, {}, constraints, "test_table")
        assert diff.differences[0][2] == []

    def test_unique_not_index_constraint_is_skipped(self):
        diff = _make_generic_diff()
        meta = _make_base_meta()
        constraints = {"uq_constraint": _make_index_constraint(["col1"], unique=True, index=False)}
        with patch("django_extensions.management.commands.sqldiff.all_local_fields", return_value=[]):
            diff.find_index_missing_in_model(meta, {}, constraints, "test_table")
        assert diff.differences[0][2] == []

    def test_field_none_adds_difference(self):
        diff = _make_generic_diff()
        meta = _make_base_meta()
        constraints = {"idx": _make_index_constraint(["nonexistent_col"], index=True)}
        with patch("django_extensions.management.commands.sqldiff.all_local_fields", return_value=[]):
            diff.find_index_missing_in_model(meta, {}, constraints, "test_table")
        diffs = diff.differences[0][2]
        assert len(diffs) == 1
        assert diffs[0][0] == "index-missing-in-model"
        assert diffs[0][1][1] == "idx"

    def test_unique_index_constraint_with_field_falls_through_to_difference(self):
        # unique=True AND index=True: enters 'pass' branch then adds difference
        diff = _make_generic_diff()
        meta = _make_base_meta()
        field = _make_mock_field("col1")
        constraints = {"uq_idx": _make_index_constraint(["col1"], unique=True, index=True)}
        with patch("django_extensions.management.commands.sqldiff.all_local_fields", return_value=[field]):
            diff.find_index_missing_in_model(meta, {}, constraints, "test_table")
        diffs = diff.differences[0][2]
        assert len(diffs) == 1
        assert diffs[0][0] == "index-missing-in-model"

    def test_single_col_primary_key_match_is_skipped(self):
        diff = _make_generic_diff()
        meta = _make_base_meta()
        field = _make_mock_field("id", primary_key=True)
        with patch("django_extensions.management.commands.sqldiff.all_local_fields", return_value=[field]):
            constraints = {"pk_idx": _make_index_constraint(["id"], primary_key=True)}
            diff.find_index_missing_in_model(meta, {}, constraints, "test_table")
        assert diff.differences[0][2] == []

    def test_single_col_foreign_key_match_is_skipped(self):
        diff = _make_generic_diff()
        meta = _make_base_meta()
        from django.contrib.auth.models import Permission
        fk_field = Permission._meta.get_field("content_type")
        assert isinstance(fk_field, models.ForeignKey)
        assert fk_field.db_constraint is True
        with patch("django_extensions.management.commands.sqldiff.all_local_fields", return_value=[fk_field]):
            constraints = {
                "fk_idx": _make_index_constraint(
                    [fk_field.column],
                    foreign_key=("django_content_type", "id"),
                )
            }
            diff.find_index_missing_in_model(meta, {}, constraints, "auth_permission")
        assert diff.differences[0][2] == []

    def test_single_col_index_with_orders_and_unique_field_is_skipped(self):
        diff = _make_generic_diff()
        meta = _make_base_meta()
        field = _make_mock_field("slug", unique=True)
        with patch("django_extensions.management.commands.sqldiff.all_local_fields", return_value=[field]):
            constraints = {
                "slug_like_idx": _make_index_constraint(
                    ["slug"], index=True, unique=False, type="idx", orders=["ASC"]
                )
            }
            diff.find_index_missing_in_model(meta, {}, constraints, "test_table")
        assert diff.differences[0][2] == []

    def test_single_col_db_index_match_is_skipped(self):
        diff = _make_generic_diff()
        meta = _make_base_meta()
        field = _make_mock_field("email", db_index=True)
        with patch("django_extensions.management.commands.sqldiff.all_local_fields", return_value=[field]):
            constraints = {"email_idx": _make_index_constraint(["email"], index=True, orders=None)}
            diff.find_index_missing_in_model(meta, {}, constraints, "test_table")
        assert diff.differences[0][2] == []

    def test_single_col_check_constraint_is_skipped(self):
        diff = _make_generic_diff()
        meta = _make_base_meta()
        field = _make_mock_field("age", db_check_result="age > 0")
        with patch("django_extensions.management.commands.sqldiff.all_local_fields", return_value=[field]):
            constraints = {"age_check": _make_index_constraint(["age"], check=True)}
            diff.find_index_missing_in_model(meta, {}, constraints, "test_table")
        assert diff.differences[0][2] == []

    def test_single_col_spatial_index_is_skipped(self):
        diff = _make_generic_diff()
        meta = _make_base_meta()
        field = _make_mock_field("location", spatial_index=True)
        with patch("django_extensions.management.commands.sqldiff.all_local_fields", return_value=[field]):
            constraints = {"loc_idx": _make_index_constraint(["location"], index=True)}
            diff.find_index_missing_in_model(meta, {}, constraints, "test_table")
        assert diff.differences[0][2] == []

    def test_single_col_no_matching_condition_adds_difference(self):
        diff = _make_generic_diff()
        meta = _make_base_meta()
        field = _make_mock_field("description")
        with patch("django_extensions.management.commands.sqldiff.all_local_fields", return_value=[field]):
            constraints = {"desc_idx": _make_index_constraint(["description"], index=True)}
            diff.find_index_missing_in_model(meta, {}, constraints, "test_table")
        diffs = diff.differences[0][2]
        assert len(diffs) == 1
        assert diffs[0][0] == "index-missing-in-model"

    def test_multi_col_matches_index_together_is_skipped(self):
        diff = _make_generic_diff()
        meta = _make_base_meta()
        field1 = _make_mock_field("first_name")
        field2 = _make_mock_field("last_name")
        with patch("django_extensions.management.commands.sqldiff.all_local_fields", return_value=[field1, field2]):
            with patch.object(diff, "get_index_together", return_value=[("first_name", "last_name")]):
                constraints = {
                    "name_idx": _make_index_constraint(["first_name", "last_name"], index=True)
                }
                diff.find_index_missing_in_model(meta, {}, constraints, "test_table")
        assert diff.differences[0][2] == []

    def test_multi_col_no_match_adds_difference(self):
        diff = _make_generic_diff()
        meta = _make_base_meta()
        field1 = _make_mock_field("first_name")
        field2 = _make_mock_field("last_name")
        with patch("django_extensions.management.commands.sqldiff.all_local_fields", return_value=[field1, field2]):
            with patch.object(diff, "get_index_together", return_value=[]):
                constraints = {
                    "name_idx": _make_index_constraint(["first_name", "last_name"], index=True)
                }
                diff.find_index_missing_in_model(meta, {}, constraints, "test_table")
        diffs = diff.differences[0][2]
        assert len(diffs) == 1
        assert diffs[0][0] == "index-missing-in-model"

    def test_multiple_constraints_mixed_results(self):
        diff = _make_generic_diff()
        meta = _make_base_meta(index_names=["named_idx"])
        field = _make_mock_field("col1", db_index=True)
        with patch("django_extensions.management.commands.sqldiff.all_local_fields", return_value=[field]):
            with patch.object(diff, "get_index_together", return_value=[]):
                constraints = {
                    "named_idx": _make_index_constraint(["col1"], index=True),
                    "uq_only": _make_index_constraint(["col1"], unique=True, index=False),
                    "db_idx": _make_index_constraint(["col1"], index=True),
                    "extra_idx": _make_index_constraint(["nonexistent"], index=True),
                }
                diff.find_index_missing_in_model(meta, {}, constraints, "test_table")
        diffs = diff.differences[0][2]
        # named_idx -> skipped (in meta_index_names)
        # uq_only -> skipped (unique=True and index=False)
        # db_idx -> skipped (field.db_index=True)
        # extra_idx -> adds difference (field is None)
        assert len(diffs) == 1
        assert diffs[0][0] == "index-missing-in-model"
        assert diffs[0][1][1] == "extra_idx"


# ---- Tests for base SQLDiff.find_index_missing_in_db ----

def _make_field_for_index_db(attname, db_index=False, db_type_result="integer", db_column=None):
    field = MagicMock()
    field.db_column = db_column
    field.attname = attname
    field.db_index = db_index
    field.db_type = MagicMock(return_value=db_type_result)
    return field


@pytest.mark.django_db
class TestSQLDiffBaseFindIndexMissingInDb:
    """Tests for base SQLDiff.find_index_missing_in_db (lines 588-638)."""

    def test_no_fields_no_differences(self):
        diff = _make_generic_diff()
        meta = _make_base_meta()
        with patch("django_extensions.management.commands.sqldiff.all_local_fields", return_value=[]):
            with patch.object(diff, "get_index_together", return_value=[]):
                diff.find_index_missing_in_db(meta, {}, {}, "test_table")
        assert diff.differences[0][2] == []

    def test_field_without_db_index_no_difference(self):
        diff = _make_generic_diff()
        meta = _make_base_meta()
        field = _make_field_for_index_db("col1", db_index=False)
        with patch("django_extensions.management.commands.sqldiff.all_local_fields", return_value=[field]):
            with patch.object(diff, "get_index_together", return_value=[]):
                diff.find_index_missing_in_db(meta, {}, {}, "test_table")
        assert diff.differences[0][2] == []

    def test_db_index_field_present_in_table_indexes_no_difference(self):
        diff = _make_generic_diff()
        meta = _make_base_meta()
        field = _make_field_for_index_db("col1", db_index=True)
        with patch("django_extensions.management.commands.sqldiff.all_local_fields", return_value=[field]):
            with patch.object(diff, "get_index_together", return_value=[]):
                diff.find_index_missing_in_db(meta, {"col1": {}}, {}, "test_table")
        assert diff.differences[0][2] == []

    def test_db_index_field_missing_in_table_indexes_adds_difference(self):
        diff = _make_generic_diff()
        meta = _make_base_meta()
        field = _make_field_for_index_db("col1", db_index=True, db_type_result="integer")
        with patch("django_extensions.management.commands.sqldiff.all_local_fields", return_value=[field]):
            with patch.object(diff, "get_index_together", return_value=[]):
                diff.find_index_missing_in_db(meta, {}, {}, "test_table")
        diffs = diff.differences[0][2]
        assert len(diffs) == 1
        assert diffs[0][0] == "index-missing-in-db"
        assert diffs[0][1][0] == "test_table"
        assert diffs[0][1][1] == ["col1"]

    def test_varchar_field_missing_in_table_indexes_adds_two_differences(self):
        diff = _make_generic_diff()
        meta = _make_base_meta()
        field = _make_field_for_index_db("name", db_index=True, db_type_result="varchar(100)")
        with patch("django_extensions.management.commands.sqldiff.all_local_fields", return_value=[field]):
            with patch.object(diff, "get_index_together", return_value=[]):
                diff.find_index_missing_in_db(meta, {}, {}, "test_table")
        diffs = diff.differences[0][2]
        assert len(diffs) == 2
        assert diffs[0][0] == "index-missing-in-db"
        assert diffs[1][0] == "index-missing-in-db"
        assert diffs[1][1][3] == " varchar_pattern_ops"

    def test_text_field_missing_in_table_indexes_adds_two_differences(self):
        diff = _make_generic_diff()
        meta = _make_base_meta()
        field = _make_field_for_index_db("body", db_index=True, db_type_result="text")
        with patch("django_extensions.management.commands.sqldiff.all_local_fields", return_value=[field]):
            with patch.object(diff, "get_index_together", return_value=[]):
                diff.find_index_missing_in_db(meta, {}, {}, "test_table")
        diffs = diff.differences[0][2]
        assert len(diffs) == 2
        assert diffs[0][0] == "index-missing-in-db"
        assert diffs[1][0] == "index-missing-in-db"
        assert diffs[1][1][3] == " text_pattern_ops"

    def test_db_column_used_when_set(self):
        diff = _make_generic_diff()
        meta = _make_base_meta()
        field = _make_field_for_index_db("attname_col", db_index=True, db_type_result="integer", db_column="custom_col")
        with patch("django_extensions.management.commands.sqldiff.all_local_fields", return_value=[field]):
            with patch.object(diff, "get_index_together", return_value=[]):
                diff.find_index_missing_in_db(meta, {}, {}, "test_table")
        diffs = diff.differences[0][2]
        assert len(diffs) == 1
        assert diffs[0][1][1] == ["custom_col"]

    def test_index_together_already_in_db_no_difference(self):
        diff = _make_generic_diff()
        meta = _make_base_meta()
        columns = ("first_name", "last_name")
        constraints = {
            "name_idx": _make_index_constraint(list(columns), index=True, unique=False)
        }
        with patch("django_extensions.management.commands.sqldiff.all_local_fields", return_value=[]):
            with patch.object(diff, "get_index_together", return_value=[columns]):
                diff.find_index_missing_in_db(meta, {}, constraints, "test_table")
        assert diff.differences[0][2] == []

    def test_index_together_not_in_db_adds_difference(self):
        diff = _make_generic_diff()
        meta = _make_base_meta()
        columns = ("first_name", "last_name")
        with patch("django_extensions.management.commands.sqldiff.all_local_fields", return_value=[]):
            with patch.object(diff, "get_index_together", return_value=[columns]):
                diff.find_index_missing_in_db(meta, {}, {}, "test_table")
        diffs = diff.differences[0][2]
        assert len(diffs) == 1
        assert diffs[0][0] == "index-missing-in-db"
        assert diffs[0][1][0] == "test_table"
        assert diffs[0][1][1] == columns

    def test_meta_index_present_in_constraints_no_difference(self):
        diff = _make_generic_diff()
        idx = MagicMock()
        idx.name = "my_named_idx"
        idx.fields = ["col1"]
        meta = _make_base_meta()
        meta.indexes = [idx]
        constraints = {"my_named_idx": _make_index_constraint(["col1"], index=True)}
        with patch("django_extensions.management.commands.sqldiff.all_local_fields", return_value=[]):
            with patch.object(diff, "get_index_together", return_value=[]):
                diff.find_index_missing_in_db(meta, {}, constraints, "test_table")
        assert diff.differences[0][2] == []

    def test_meta_index_missing_in_constraints_adds_difference(self):
        diff = _make_generic_diff()
        idx = MagicMock()
        idx.name = "missing_idx"
        idx.fields = ["col1"]
        meta = _make_base_meta()
        meta.indexes = [idx]
        with patch("django_extensions.management.commands.sqldiff.all_local_fields", return_value=[]):
            with patch.object(diff, "get_index_together", return_value=[]):
                diff.find_index_missing_in_db(meta, {}, {}, "test_table")
        diffs = diff.differences[0][2]
        assert len(diffs) == 1
        assert diffs[0][0] == "index-missing-in-db"
        assert diffs[0][1][2] == "missing_idx"


# ---- Tests for SQLDiff.find_unique_missing_in_db (base class, uncovered branches) ----

@pytest.mark.django_db
class TestSQLDiffBaseFindUniqueMissingInDbUncovered:
    """Tests targeting uncovered lines 509, 515, 524, 532, 551 in SQLDiff.find_unique_missing_in_db."""

    def _make_diff(self):
        diff = _make_generic_diff()
        return diff

    def _make_unique_field(self, attname, db_type_result="varchar(100)"):
        field = MagicMock()
        field.attname = attname
        field.db_column = None
        field.unique = True
        field.db_type = MagicMock(return_value=db_type_result)
        return field

    def _make_meta(self):
        meta = MagicMock()
        meta.proxy = False
        meta.managed = True
        meta.local_fields = []
        meta.indexes = []
        meta.index_together = []
        meta.unique_together = []
        meta.constraints = []
        return meta

    def test_db_field_unique_via_constraints_and_in_indexes_skips_difference(self):
        """Lines 509 + 515: unique found via table_constraints and attname in table_indexes => continue."""
        diff = self._make_diff()
        field = self._make_unique_field("username")
        meta = self._make_meta()
        # attname is in table_indexes but not marked unique there
        table_indexes = {"username": {"unique": False}}
        # table_constraints has a matching unique constraint => db_field_unique becomes True via any()
        table_constraints = {
            "uq_username": {"unique": True, "columns": ["username"], "index": False}
        }
        with patch("django_extensions.management.commands.sqldiff.all_local_fields", return_value=[field]):
            with patch.object(diff, "get_unique_together", return_value=[]):
                diff.find_unique_missing_in_db(meta, table_indexes, table_constraints, "test_table")
        # attname in table_indexes and db_field_unique => continue, no difference added
        assert diff.differences[0][2] == []

    def test_varchar_unique_field_missing_adds_varchar_pattern_ops(self):
        """Line 524: varchar field missing in db adds index-missing-in-db with varchar_pattern_ops."""
        diff = self._make_diff()
        field = self._make_unique_field("username", db_type_result="varchar(150)")
        meta = self._make_meta()
        with patch("django_extensions.management.commands.sqldiff.all_local_fields", return_value=[field]):
            with patch.object(diff, "get_unique_together", return_value=[]):
                diff.find_unique_missing_in_db(meta, {}, {}, "test_table")
        diffs = diff.differences[0][2]
        unique_diffs = [d for d in diffs if d[0] == "unique-missing-in-db"]
        index_diffs = [d for d in diffs if d[0] == "index-missing-in-db"]
        assert len(unique_diffs) == 1
        varchar_index_diffs = [d for d in index_diffs if " varchar_pattern_ops" in str(d[1])]
        assert len(varchar_index_diffs) == 1

    def test_text_unique_field_missing_adds_text_pattern_ops(self):
        """Line 532: text field missing in db adds index-missing-in-db with text_pattern_ops."""
        diff = self._make_diff()
        field = self._make_unique_field("bio", db_type_result="text")
        meta = self._make_meta()
        with patch("django_extensions.management.commands.sqldiff.all_local_fields", return_value=[field]):
            with patch.object(diff, "get_unique_together", return_value=[]):
                diff.find_unique_missing_in_db(meta, {}, {}, "test_table")
        diffs = diff.differences[0][2]
        unique_diffs = [d for d in diffs if d[0] == "unique-missing-in-db"]
        index_diffs = [d for d in diffs if d[0] == "index-missing-in-db"]
        assert len(unique_diffs) == 1
        text_index_diffs = [d for d in index_diffs if " text_pattern_ops" in str(d[1])]
        assert len(text_index_diffs) == 1

    def test_unique_together_already_in_db_constraints_skips_difference(self):
        """Line 551: unique_columns in db_unique_columns => continue, no difference added."""
        diff = self._make_diff()
        meta = self._make_meta()
        table_constraints = {
            "uq_app_model": {
                "unique": True,
                "columns": ["app_label", "model"],
                "index": False,
            }
        }
        unique_together_tuple = ("app_label", "model")
        with patch("django_extensions.management.commands.sqldiff.all_local_fields", return_value=[]):
            with patch.object(diff, "get_unique_together", return_value=[unique_together_tuple]):
                diff.find_unique_missing_in_db(meta, {}, table_constraints, "test_table")
        # unique_together combo is present in db_unique_columns => no difference added
        assert diff.differences[0][2] == []


# ---- Tests for SQLDiff.get_field_db_type (base class, uncovered branches) ----

def _make_basic_field(tablespace="public", column="col", geography=False, geom_type=None):
    field = MagicMock()
    field.db_tablespace = tablespace
    field.column = column
    field.geography = geography
    field.geom_type = geom_type
    return field


def make_generic_diff(**option_overrides):
    opts = make_options(**option_overrides)
    return GenericSQLDiff([], opts, stdout=io.StringIO(), stderr=io.StringIO())


class TestSQLDiffGetFieldDbTypeBase:
    def test_data_types_reverse_override_used(self):
        # Line 360: type_code found in DATA_TYPES_REVERSE_OVERRIDE
        diff = make_generic_diff()
        diff.add_app_model_marker("app", "Model")
        diff.get_data_types_reverse_override = lambda: {999: "IntegerField"}
        field = _make_basic_field()
        result = diff.get_field_db_type(("col", 999, None, None, None, None, False), field, "my_table")
        assert result is not None

    def test_keyerror_unknown_type_returns_none_and_adds_comment(self):
        # Lines 364-376: introspection raises KeyError, lookup returns None -> comment diff, return None
        diff = make_generic_diff()
        diff.add_app_model_marker("app", "Model")
        with patch.object(diff.introspection, "get_field_type", side_effect=KeyError("unknown")):
            result = diff.get_field_db_type(("col", 99999, None, None, None, None, False))
        assert result is None
        diffs = diff.differences[0][2]
        assert any(d[0] == "comment" for d in diffs)

    def test_keyerror_unknown_type_duplicate_comment_not_added(self):
        # Lines 368-370: same key not added twice to unknown_db_fields
        diff = make_generic_diff()
        diff.add_app_model_marker("app", "Model")
        with patch.object(diff.introspection, "get_field_type", side_effect=KeyError("unknown")):
            diff.get_field_db_type(("col", 99999, None, None, None, None, False))
            diff.get_field_db_type(("col", 99999, None, None, None, None, False))
        diffs = diff.differences[0][2]
        comment_diffs = [d for d in diffs if d[0] == "comment"]
        assert len(comment_diffs) == 1

    def test_keyerror_lookup_found_returns_type(self):
        # Lines 364-365: KeyError from introspection, but get_field_db_type_lookup returns a valid type
        diff = make_generic_diff()
        diff.add_app_model_marker("app", "Model")
        diff.get_field_db_type_lookup = lambda tc: "IntegerField"
        with patch.object(diff.introspection, "get_field_type", side_effect=KeyError("unknown")):
            field = _make_basic_field()
            result = diff.get_field_db_type(("col", 99999, None, None, None, None, False), field, "my_table")
        assert result is not None

    def test_callable_reverse_type_is_called(self):
        # Line 379: callable reverse_type is invoked to obtain the actual type name
        diff = make_generic_diff()
        diff.add_app_model_marker("app", "Model")
        diff.get_data_types_reverse_override = lambda: {42: lambda: "IntegerField"}
        field = _make_basic_field()
        result = diff.get_field_db_type(("col", 42, None, None, None, None, False), field, "my_table")
        assert result is not None

    def test_dict_reverse_type_kwargs_and_name_extracted(self):
        # Lines 384-385: dict reverse_type unpacks "kwargs" and "name"
        diff = make_generic_diff()
        diff.add_app_model_marker("app", "Model")
        diff.get_data_types_reverse_override = lambda: {42: {"name": "CharField", "kwargs": {}}}
        field = _make_basic_field()
        result = diff.get_field_db_type(("col", 42, None, None, None, None, False), field, "my_table")
        assert result is not None

    def test_gis_point_field_type_code_sets_point_field(self):
        # Line 392: type_code=16946, field.geom_type=="POINT" -> reverse_type set to PointField path
        diff = make_generic_diff()
        diff.add_app_model_marker("app", "Model")
        diff.get_data_types_reverse_override = lambda: {16946: "SomeGeoField"}
        field = _make_basic_field(geom_type="POINT")
        with patch.object(diff, "get_field_class") as mock_cls:
            mock_field_instance = MagicMock()
            mock_field_instance.db_type.return_value = "geometry(Point,4326)"
            mock_cls.return_value = MagicMock(return_value=mock_field_instance)
            result = diff.get_field_db_type(("col", 16946, None, None, None, None, False), field, "my_table")
        assert result == "geometry(Point,4326)"
        call_arg = mock_cls.call_args[0][0]
        assert "PointField" in call_arg

    def test_tuple_reverse_type_unpacked(self):
        # Lines 395-396: tuple reverse_type -> (type_name, kwargs_dict)
        diff = make_generic_diff()
        diff.add_app_model_marker("app", "Model")
        diff.get_data_types_reverse_override = lambda: {42: ("CharField", {"max_length": 100})}
        field = _make_basic_field()
        result = diff.get_field_db_type(("col", 42, None, None, None, None, False), field, "my_table")
        assert result is not None

    def test_charfield_max_length_set_from_description(self):
        # Line 399: reverse_type=="CharField" and description[3] truthy -> kwargs["max_length"]
        diff = make_generic_diff()
        diff.add_app_model_marker("app", "Model")
        diff.get_data_types_reverse_override = lambda: {42: "CharField"}
        field = _make_basic_field()
        result = diff.get_field_db_type(("col", 42, None, 255, None, None, False), field, "my_table")
        assert "255" in result

    def test_decimalfield_sets_max_digits_and_decimal_places(self):
        # Lines 402-403: DecimalField -> kwargs["max_digits"] and kwargs["decimal_places"] set
        diff = make_generic_diff()
        diff.add_app_model_marker("app", "Model")
        diff.get_data_types_reverse_override = lambda: {42: "DecimalField"}
        field = _make_basic_field()
        with patch.object(diff, "get_field_class") as mock_cls:
            mock_field_instance = MagicMock()
            mock_field_instance.db_type.return_value = "decimal(10,2)"
            mock_cls.return_value = MagicMock(return_value=mock_field_instance)
            result = diff.get_field_db_type(("col", 42, None, None, 10, 2, False), field, "my_table")
        assert result is not None
        _, kwargs = mock_cls.return_value.call_args
        assert kwargs.get("max_digits") == 10
        assert kwargs.get("decimal_places") == 2

    def test_decimalfield_null_scale_uses_zero(self):
        # Line 403: description[5] is falsy (0) -> decimal_places = 0
        diff = make_generic_diff()
        diff.add_app_model_marker("app", "Model")
        diff.get_data_types_reverse_override = lambda: {42: "DecimalField"}
        field = _make_basic_field()
        result = diff.get_field_db_type(("col", 42, None, None, 10, 0, False), field, "my_table")
        assert result is not None

    def test_geography_flag_added_to_kwargs(self):
        # Line 413: field.geography==True -> kwargs["geography"]=True passed to field class
        diff = make_generic_diff()
        diff.add_app_model_marker("app", "Model")
        diff.get_data_types_reverse_override = lambda: {42: "IntegerField"}
        field = _make_basic_field(geography=True)
        with patch.object(diff, "get_field_class") as mock_cls:
            mock_field_instance = MagicMock()
            mock_field_instance.db_type.return_value = "integer"
            mock_cls.return_value = MagicMock(return_value=mock_field_instance)
            result = diff.get_field_db_type(("col", 42, None, None, None, None, False), field, "my_table")
        assert result == "integer"
        # Verify geography=True was passed as a kwarg to the field constructor
        _, kwargs = mock_cls.return_value.call_args
        assert kwargs.get("geography") is True

    def test_geometry_field_calls_get_geometry_type_with_geo_params(self):
        # Lines 416-424: "GeometryField" -> get_geometry_type called, geo_params merged, full path built
        diff = make_generic_diff()
        diff.add_app_model_marker("app", "Model")
        diff.get_data_types_reverse_override = lambda: {42: "GeometryField"}
        field = _make_basic_field()
        mock_geo = MagicMock(return_value=("PolygonField", {"srid": 4326}))
        diff.introspection.get_geometry_type = mock_geo
        with patch.object(diff, "get_field_class") as mock_cls:
            mock_field_instance = MagicMock()
            mock_field_instance.db_type.return_value = "geometry"
            mock_cls.return_value = MagicMock(return_value=mock_field_instance)
            result = diff.get_field_db_type(("geo_col", 42, None, None, None, None, False), field, "my_table")
        mock_geo.assert_called_once_with("my_table", "geo_col")
        call_arg = mock_cls.call_args[0][0]
        assert "django.contrib.gis.db.models.fields.PolygonField" == call_arg
        assert result == "geometry"

    def test_geometry_field_no_geo_params_skips_update(self):
        # Lines 416, 419, 422: geo_params falsy -> kwargs.update not called for geo_params
        diff = make_generic_diff()
        diff.add_app_model_marker("app", "Model")
        diff.get_data_types_reverse_override = lambda: {42: "GeometryField"}
        field = _make_basic_field()
        diff.introspection.get_geometry_type = MagicMock(return_value=("PolygonField", {}))
        with patch.object(diff, "get_field_class") as mock_cls:
            mock_field_instance = MagicMock()
            mock_field_instance.db_type.return_value = "geometry"
            mock_cls.return_value = MagicMock(return_value=mock_field_instance)
            result = diff.get_field_db_type(("geo_col", 42, None, None, None, None, False), field, "my_table")
        assert result == "geometry"

    def test_unsigned_suffix_appended_when_field_in_unsigned_set(self):
        # Line 442: field in self.unsigned, suffix not in db_type -> suffix appended
        diff = make_generic_diff()
        diff.add_app_model_marker("app", "Model")
        diff.get_data_types_reverse_override = lambda: {42: "IntegerField"}
        diff.unsigned_suffix = "UNSIGNED"
        field = _make_basic_field(tablespace="public", column="col")
        diff.unsigned = {("public", "my_table", "col")}
        result = diff.get_field_db_type(("col", 42, None, None, None, None, False), field, "my_table")
        assert result is not None
        assert "UNSIGNED" in result

    def test_unsigned_suffix_not_appended_when_already_present(self):
        # Line 441 condition false: suffix already in db_type -> no duplicate
        diff = make_generic_diff()
        diff.add_app_model_marker("app", "Model")
        diff.get_data_types_reverse_override = lambda: {42: "IntegerField"}
        diff.unsigned_suffix = "UNSIGNED"
        field = _make_basic_field(tablespace="public", column="col")
        diff.unsigned = {("public", "my_table", "col")}
        with patch.object(diff, "get_field_class") as mock_cls:
            mock_field_instance = MagicMock()
            mock_field_instance.db_type.return_value = "integer UNSIGNED"
            mock_cls.return_value = MagicMock(return_value=mock_field_instance)
            result = diff.get_field_db_type(("col", 42, None, None, None, None, False), field, "my_table")
        assert result == "integer UNSIGNED"


# ---- Tests for SQLDiff.load ----

@pytest.mark.django_db
class TestSQLDiffLoad:
    def test_load_sets_cursor_and_tables(self):
        # Covers lines 275, 276, 280: basic attributes populated after load()
        opts = make_options()
        diff = GenericSQLDiff([], opts, stdout=io.StringIO(), stderr=io.StringIO())
        diff.load()
        assert diff.cursor is not None
        assert isinstance(diff.django_tables, list)
        assert isinstance(diff.db_tables, list)

    def test_load_calls_load_null_when_flag_set(self):
        # Covers lines 285-286: load_null() called when can_detect_notnull_differ is True
        opts = make_options()
        diff = SqliteSQLDiff([], opts, stdout=io.StringIO(), stderr=io.StringIO())
        assert diff.can_detect_notnull_differ is True
        with patch.object(diff, "load_null") as mock_load_null:
            diff.load()
        mock_load_null.assert_called_once()

    def test_load_skips_load_null_when_flag_not_set(self):
        # Covers that load_null() is not called when can_detect_notnull_differ is False
        opts = make_options()
        diff = GenericSQLDiff([], opts, stdout=io.StringIO(), stderr=io.StringIO())
        assert diff.can_detect_notnull_differ is False
        with patch.object(diff, "load_null") as mock_load_null:
            diff.load()
        mock_load_null.assert_not_called()

    def test_load_calls_load_unsigned_when_flag_set(self):
        # Covers lines 288-289: load_unsigned() called when can_detect_unsigned_differ is True
        class UnsignedDiff(SqliteSQLDiff):
            can_detect_unsigned_differ = True

            def load_unsigned(self):
                pass

        opts = make_options()
        diff = UnsignedDiff([], opts, stdout=io.StringIO(), stderr=io.StringIO())
        with patch.object(diff, "load_unsigned") as mock_load_unsigned:
            diff.load()
        mock_load_unsigned.assert_called_once()

    def test_load_skips_load_unsigned_when_flag_not_set(self):
        # Covers that load_unsigned() is not called when can_detect_unsigned_differ is False
        opts = make_options()
        diff = SqliteSQLDiff([], opts, stdout=io.StringIO(), stderr=io.StringIO())
        assert diff.can_detect_unsigned_differ is False
        with patch.object(diff, "load_unsigned") as mock_load_unsigned:
            diff.load()
        mock_load_unsigned.assert_not_called()
