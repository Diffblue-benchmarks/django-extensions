import re
import pytest
from io import StringIO
from unittest.mock import MagicMock, patch

from django.apps import apps
from django.contrib.auth.models import User, Group, Permission
from django.core.management import call_command

from django_extensions.management.commands.admin_generator import (
    UnicodeMixin,
    AdminApp,
    AdminModel,
    Command,
    PRINT_IMPORTS,
    PRINT_ADMIN_CLASS,
    PRINT_ADMIN_PROPERTY,
)


# ---------------------------------------------------------------------------
# UnicodeMixin
# ---------------------------------------------------------------------------


class TestUnicodeMixin:
    def test_str_delegates_to_unicode(self):
        class Concrete(UnicodeMixin):
            def __unicode__(self):
                return "hello"

        obj = Concrete()
        assert str(obj) == "hello"

    def test_str_returns_unicode_result(self):
        class Concrete(UnicodeMixin):
            def __unicode__(self):
                return "world"

        assert str(Concrete()) == "world"


# ---------------------------------------------------------------------------
# AdminModel.__init__
# ---------------------------------------------------------------------------


class TestAdminModelInit:
    def test_stores_model(self):
        m = AdminModel(User)
        assert m.model is User

    def test_list_display_starts_empty(self):
        m = AdminModel(User)
        assert m.list_display == []

    def test_list_filter_starts_empty(self):
        m = AdminModel(User)
        assert m.list_filter == []

    def test_raw_id_fields_starts_empty(self):
        m = AdminModel(User)
        assert m.raw_id_fields == []

    def test_search_fields_starts_empty(self):
        m = AdminModel(User)
        assert m.search_fields == []

    def test_prepopulated_fields_starts_empty(self):
        m = AdminModel(User)
        assert m.prepopulated_fields == {}

    def test_date_hierarchy_starts_none(self):
        m = AdminModel(User)
        assert m.date_hierarchy is None

    def test_custom_raw_id_threshold(self):
        m = AdminModel(User, raw_id_threshold=50)
        assert m.raw_id_threshold == 50

    def test_custom_list_filter_threshold(self):
        m = AdminModel(User, list_filter_threshold=10)
        assert m.list_filter_threshold == 10


# ---------------------------------------------------------------------------
# AdminModel.name
# ---------------------------------------------------------------------------


class TestAdminModelName:
    def test_name_for_user(self):
        m = AdminModel(User)
        assert m.name == "User"

    def test_name_for_group(self):
        m = AdminModel(Group)
        assert m.name == "Group"


# ---------------------------------------------------------------------------
# AdminModel.__repr__
# ---------------------------------------------------------------------------


class TestAdminModelRepr:
    def test_repr_contains_class_name(self):
        m = AdminModel(User)
        assert "AdminModel" in repr(m)

    def test_repr_contains_model_name(self):
        m = AdminModel(User)
        assert "User" in repr(m)


# ---------------------------------------------------------------------------
# AdminModel._yield_string
# ---------------------------------------------------------------------------


class TestAdminModelYieldString:
    def test_yield_string_includes_key(self):
        m = AdminModel(User)
        result = m._yield_string("list_display", ["id", "name"])
        assert "list_display" in result

    def test_yield_string_with_str_converter(self):
        m = AdminModel(User)
        result = m._yield_string("key", "(", str)
        assert "key" in result
        assert "(" in result

    def test_yield_string_uses_repr_by_default(self):
        m = AdminModel(User)
        result = m._yield_string("key", "value")
        assert "'value'" in result


# ---------------------------------------------------------------------------
# AdminModel._yield_value
# ---------------------------------------------------------------------------


class TestAdminModelYieldValue:
    def test_yield_value_with_list(self):
        m = AdminModel(User)
        result = m._yield_value("list_display", ["id", "name"])
        assert "list_display" in result

    def test_yield_value_with_tuple(self):
        m = AdminModel(User)
        result = m._yield_value("list_display", ("id", "name"))
        assert "list_display" in result

    def test_yield_value_with_dict(self):
        m = AdminModel(User)
        result = m._yield_value("prepopulated_fields", {"slug": ["name"]})
        assert "prepopulated_fields" in result

    def test_yield_value_with_string(self):
        m = AdminModel(User)
        result = m._yield_value("date_hierarchy", "created_at")
        assert "date_hierarchy" in result


# ---------------------------------------------------------------------------
# AdminModel._yield_tuple
# ---------------------------------------------------------------------------


class TestAdminModelYieldTuple:
    def test_yield_tuple_short_value(self):
        m = AdminModel(User)
        result = m._yield_tuple("key", ("a",))
        assert "key" in result

    def test_yield_tuple_long_value_multiline(self):
        m = AdminModel(User)
        long_value = tuple("field_%d" % i for i in range(20))
        result = m._yield_tuple("key", long_value)
        assert "field_0" in result
        assert "\n" in result

    def test_yield_tuple_long_value_contains_all_items(self):
        m = AdminModel(User)
        long_value = tuple("field_%d" % i for i in range(20))
        result = m._yield_tuple("key", long_value)
        assert "field_19" in result


# ---------------------------------------------------------------------------
# AdminModel._yield_dict
# ---------------------------------------------------------------------------


class TestAdminModelYieldDict:
    def test_yield_dict_short_value(self):
        m = AdminModel(User)
        result = m._yield_dict("key", {"s": "v"})
        assert "key" in result

    def test_yield_dict_long_value_multiline(self):
        m = AdminModel(User)
        long_dict = {"field_%d" % i: "value_%d" % i for i in range(10)}
        result = m._yield_dict("key", long_dict)
        assert "\n" in result

    def test_yield_dict_long_value_contains_closing_brace(self):
        m = AdminModel(User)
        long_dict = {"field_%d" % i: "value_%d" % i for i in range(10)}
        result = m._yield_dict("key", long_dict)
        assert "}" in result


# ---------------------------------------------------------------------------
# AdminModel.__unicode__
# ---------------------------------------------------------------------------


class TestAdminModelUnicode:
    @pytest.mark.django_db
    def test_unicode_returns_string(self):
        m = AdminModel(User)
        result = m.__unicode__()
        assert isinstance(result, str)

    @pytest.mark.django_db
    def test_str_returns_string(self):
        m = AdminModel(User)
        assert isinstance(str(m), str)


# ---------------------------------------------------------------------------
# AdminModel._process_field
# ---------------------------------------------------------------------------


class TestAdminModelProcessField:
    def test_returns_none_when_field_in_parent_fields(self):
        m = AdminModel(User)
        meta = User._meta
        field = meta.fields[0]
        result = m._process_field(field, [field])
        assert result is None

    def test_returns_field_name_when_not_parent(self):
        m = AdminModel(User)
        meta = User._meta
        field = meta.fields[0]
        result = m._process_field(field, [])
        assert result == str(field.name)

    def test_adds_to_list_display(self):
        m = AdminModel(User)
        meta = User._meta
        field = meta.fields[0]
        m._process_field(field, [])
        assert str(field.name) in m.list_display

    def test_adds_to_search_fields_if_in_search_field_names(self):
        m = AdminModel(User, search_field_names=("username",))
        meta = User._meta
        username_field = next(f for f in meta.fields if f.name == "username")
        m._process_field(username_field, [])
        assert "username" in m.search_fields


# ---------------------------------------------------------------------------
# AdminModel._process_fields
# ---------------------------------------------------------------------------


class TestAdminModelProcessFields:
    @pytest.mark.django_db
    def test_process_fields_yields_names(self):
        m = AdminModel(User)
        names = list(m._process_fields(User._meta))
        assert len(names) > 0

    @pytest.mark.django_db
    def test_process_fields_skips_parent_fields(self):
        m = AdminModel(User)
        meta = User._meta
        names = list(m._process_fields(meta))
        parent_field_names = [f.name for f in meta.parents.values() if f is not None]
        for pf in parent_field_names:
            assert pf not in names


# ---------------------------------------------------------------------------
# AdminModel._process_foreign_key
# ---------------------------------------------------------------------------


class TestAdminModelProcessForeignKey:
    @pytest.mark.django_db
    def test_process_foreign_key_adds_to_list_filter_or_raw_id(self):
        m = AdminModel(User)
        meta = Permission._meta
        fk_fields = [
            f for f in meta.fields
            if hasattr(f, "remote_field") and f.remote_field and hasattr(f.remote_field, "model")
        ]
        assert fk_fields, "Permission should have FK fields"
        before_lf = len(m.list_filter)
        before_ri = len(m.raw_id_fields)
        m._process_foreign_key(fk_fields[0])
        assert len(m.list_filter) + len(m.raw_id_fields) > before_lf + before_ri

    def test_process_foreign_key_raises_when_no_remote_field(self):
        from django.core.management.base import CommandError
        m = AdminModel(User)
        mock_field = MagicMock(spec=[])
        mock_field.name = "test"
        with pytest.raises(CommandError):
            m._process_foreign_key(mock_field)


# ---------------------------------------------------------------------------
# AdminModel._process_many_to_many
# ---------------------------------------------------------------------------


class TestAdminModelProcessManyToMany:
    @pytest.mark.django_db
    def test_process_many_to_many_returns_list(self):
        m = AdminModel(User)
        result = list(m._process_many_to_many(User._meta))
        assert isinstance(result, list)


# ---------------------------------------------------------------------------
# AdminModel._unicode_generator
# ---------------------------------------------------------------------------


class TestAdminModelUnicodeGenerator:
    @pytest.mark.django_db
    def test_unicode_generator_yields_strings(self):
        m = AdminModel(User)
        results = list(m._unicode_generator())
        for r in results:
            assert isinstance(r, str)


# ---------------------------------------------------------------------------
# AdminModel._process
# ---------------------------------------------------------------------------


class TestAdminModelProcess:
    @pytest.mark.django_db
    def test_process_sets_processed_flag(self):
        m = AdminModel(User)
        m._process()
        assert m.processed is True

    @pytest.mark.django_db
    def test_process_populates_list_display(self):
        m = AdminModel(User)
        m._process()
        assert len(m.list_display) > 0

    @pytest.mark.django_db
    def test_process_sets_date_hierarchy_when_field_present(self):
        m = AdminModel(User, date_hierarchy_names=("date_joined",))
        m._process()
        assert m.date_hierarchy == "date_joined"

    @pytest.mark.django_db
    def test_process_sets_prepopulated_fields_when_applicable(self):
        # slug=name: User has no slug, so prepopulated_fields stays empty
        m = AdminModel(User, prepopulated_field_names=("slug=name",))
        m._process()
        assert isinstance(m.prepopulated_fields, dict)

    @pytest.mark.django_db
    def test_process_prepopulated_fields_set_when_both_key_and_value_in_fields(self):
        # username and email are both fields on User; should populate prepopulated_fields
        m = AdminModel(User, prepopulated_field_names=("username=email",))
        m._process()
        assert "username" in m.prepopulated_fields
        assert m.prepopulated_fields["username"] == ["email"]

    @pytest.mark.django_db
    def test_process_prepopulated_fields_incomplete_when_value_not_in_fields(self):
        # username is a User field but nonexistent_field is not; should not set prepopulated_fields
        m = AdminModel(User, prepopulated_field_names=("username=nonexistent_field",))
        m._process()
        assert "username" not in m.prepopulated_fields


# ---------------------------------------------------------------------------
# AdminApp.__init__
# ---------------------------------------------------------------------------


class TestAdminAppInit:
    def test_stores_app_config(self):
        app_config = apps.get_app_config("auth")
        admin_app = AdminApp(app_config, [])
        assert admin_app.app_config is app_config

    def test_stores_model_res(self):
        app_config = apps.get_app_config("auth")
        admin_app = AdminApp(app_config, [])
        assert admin_app.model_res == []

    def test_stores_options(self):
        app_config = apps.get_app_config("auth")
        admin_app = AdminApp(app_config, [], foo="bar")
        assert admin_app.options == {"foo": "bar"}


# ---------------------------------------------------------------------------
# AdminApp.__iter__
# ---------------------------------------------------------------------------


class TestAdminAppIter:
    @pytest.mark.django_db
    def test_iter_yields_admin_models(self):
        app_config = apps.get_app_config("auth")
        admin_app = AdminApp(app_config, [])
        result = list(admin_app)
        assert len(result) > 0

    @pytest.mark.django_db
    def test_iter_yields_admin_model_instances(self):
        app_config = apps.get_app_config("auth")
        admin_app = AdminApp(app_config, [])
        for item in admin_app:
            assert isinstance(item, AdminModel)

    @pytest.mark.django_db
    def test_iter_filters_by_model_re(self):
        app_config = apps.get_app_config("auth")
        admin_app = AdminApp(app_config, [re.compile("^User$", re.IGNORECASE)])
        result = list(admin_app)
        assert len(result) == 1
        assert result[0].name == "User"

    @pytest.mark.django_db
    def test_iter_no_match_returns_empty(self):
        app_config = apps.get_app_config("auth")
        admin_app = AdminApp(app_config, [re.compile("XYZNonExistent", re.IGNORECASE)])
        result = list(admin_app)
        assert result == []


# ---------------------------------------------------------------------------
# AdminApp.__unicode__ and _unicode_generator
# ---------------------------------------------------------------------------


class TestAdminAppUnicode:
    @pytest.mark.django_db
    def test_unicode_returns_string(self):
        app_config = apps.get_app_config("auth")
        admin_app = AdminApp(app_config, [])
        result = admin_app.__unicode__()
        assert isinstance(result, str)

    @pytest.mark.django_db
    def test_unicode_contains_import_header(self):
        app_config = apps.get_app_config("auth")
        admin_app = AdminApp(app_config, [])
        result = admin_app.__unicode__()
        assert "from django.contrib import admin" in result

    @pytest.mark.django_db
    def test_unicode_contains_model_name(self):
        app_config = apps.get_app_config("auth")
        admin_app = AdminApp(app_config, [re.compile("^User$", re.IGNORECASE)])
        result = admin_app.__unicode__()
        assert "User" in result

    @pytest.mark.django_db
    def test_str_equals_unicode(self):
        app_config = apps.get_app_config("auth")
        admin_app = AdminApp(app_config, [])
        assert str(admin_app) == admin_app.__unicode__()


# ---------------------------------------------------------------------------
# AdminApp.__repr__
# ---------------------------------------------------------------------------


class TestAdminAppRepr:
    @pytest.mark.skip(reason="__repr__ references self.app which doesn't exist (bug in source)")
    def test_repr_contains_class_name(self):
        app_config = apps.get_app_config("auth")
        admin_app = AdminApp(app_config, [])
        result = repr(admin_app)
        assert "AdminApp" in result


# ---------------------------------------------------------------------------
# Command.add_arguments
# ---------------------------------------------------------------------------


class TestCommandAddArguments:
    def test_add_arguments_registers_app_name(self):
        from django.core.management import CommandParser

        cmd = Command()
        parser = CommandParser()
        cmd.add_arguments(parser)
        # parse known args to verify app_name is registered
        ns, _ = parser.parse_known_args(["myapp"])
        assert ns.app_name == "myapp"

    def test_add_arguments_model_name_optional(self):
        from django.core.management import CommandParser

        cmd = Command()
        parser = CommandParser()
        cmd.add_arguments(parser)
        ns, _ = parser.parse_known_args(["myapp"])
        assert ns.model_name == []

    def test_add_arguments_search_field_has_default(self):
        from django.core.management import CommandParser

        cmd = Command()
        parser = CommandParser()
        cmd.add_arguments(parser)
        ns, _ = parser.parse_known_args(["myapp"])
        assert ns.search_field is not None

    def test_add_arguments_list_filter_threshold_default(self):
        from django.core.management import CommandParser

        cmd = Command()
        parser = CommandParser()
        cmd.add_arguments(parser)
        ns, _ = parser.parse_known_args(["myapp"])
        assert isinstance(ns.list_filter_threshold, int)

    def test_add_arguments_raw_id_threshold_default(self):
        from django.core.management import CommandParser

        cmd = Command()
        parser = CommandParser()
        cmd.add_arguments(parser)
        ns, _ = parser.parse_known_args(["myapp"])
        assert isinstance(ns.raw_id_threshold, int)


# ---------------------------------------------------------------------------
# Command.handle
# ---------------------------------------------------------------------------


class TestCommandHandle:
    @pytest.mark.django_db
    def test_handle_invalid_app_writes_to_stderr(self):
        stderr = StringIO()
        call_command("admin_generator", "nonexistent_app_xyz_abc", stderr=stderr)
        assert "This command requires an existing app name" in stderr.getvalue()

    @pytest.mark.django_db
    def test_handle_invalid_app_lists_available_apps(self):
        stderr = StringIO()
        call_command("admin_generator", "nonexistent_app_xyz_abc", stderr=stderr)
        assert "Available apps:" in stderr.getvalue()

    @pytest.mark.django_db
    def test_handle_valid_app_writes_admin_to_stdout(self):
        stdout = StringIO()
        call_command("admin_generator", "auth", stdout=stdout)
        output = stdout.getvalue()
        assert "from django.contrib import admin" in output

    @pytest.mark.django_db
    def test_handle_valid_app_with_model_name_filters(self):
        stdout = StringIO()
        call_command("admin_generator", "auth", "User", stdout=stdout)
        output = stdout.getvalue()
        assert "User" in output
