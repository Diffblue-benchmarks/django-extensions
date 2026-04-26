"""
Unit tests for django_extensions.management.commands.dumpscript
"""

import io
import sys
import datetime
from unittest.mock import MagicMock, patch, PropertyMock

import pytest
from django.contrib.auth.models import User, Group
from django.db.models import AutoField, BooleanField, FileField, ForeignKey, DateField, DateTimeField
from django.core.exceptions import ObjectDoesNotExist

from django_extensions.management.commands.dumpscript import (
    flatten_blocks,
    make_clean_dict,
    get_models,
    check_dependencies,
    get_attribute_value,
    orm_item_locator,
    Code,
    ModelCode,
    InstanceCode,
    Script,
    StrToCodeChanger,
    SkipValue,
    DoLater,
)


# ---------------------------------------------------------------------------
# StrToCodeChanger
# ---------------------------------------------------------------------------

def test_str_to_code_changer_init():
    obj = StrToCodeChanger("some_code()")
    assert obj.repr == "some_code()"


def test_str_to_code_changer_repr():
    obj = StrToCodeChanger("dateutil.parser.parse('2020-01-01')")
    assert repr(obj) == "dateutil.parser.parse('2020-01-01')"


def test_str_to_code_changer_repr_empty():
    obj = StrToCodeChanger("")
    assert repr(obj) == ""


# ---------------------------------------------------------------------------
# flatten_blocks
# ---------------------------------------------------------------------------

def test_flatten_blocks_empty_list():
    result = flatten_blocks([])
    assert result == ""


def test_flatten_blocks_single_string():
    result = flatten_blocks("hello", num_indents=0)
    assert result == "hello"


def test_flatten_blocks_string_with_indent():
    result = flatten_blocks("hello", num_indents=1)
    assert result == "    hello"


def test_flatten_blocks_nested_list():
    result = flatten_blocks(["line1", "line2"], num_indents=0)
    assert "line1" in result
    assert "line2" in result


def test_flatten_blocks_deeply_nested():
    result = flatten_blocks(["outer", ["inner"]], num_indents=0)
    assert "outer" in result
    assert "inner" in result


def test_flatten_blocks_default_indent():
    result = flatten_blocks(["a", "b"])
    assert "a" in result
    assert "b" in result


def test_flatten_blocks_empty_string():
    result = flatten_blocks("", num_indents=0)
    assert result == ""


# ---------------------------------------------------------------------------
# make_clean_dict
# ---------------------------------------------------------------------------

def test_make_clean_dict_removes_state():
    d = {"_state": object(), "name": "test", "value": 42}
    result = make_clean_dict(d)
    assert "_state" not in result
    assert result["name"] == "test"
    assert result["value"] == 42


def test_make_clean_dict_no_state():
    d = {"name": "test", "value": 42}
    result = make_clean_dict(d)
    assert result is d


def test_make_clean_dict_only_state():
    d = {"_state": object()}
    result = make_clean_dict(d)
    assert "_state" not in result
    assert result == {}


def test_make_clean_dict_does_not_mutate_original():
    original_state = object()
    d = {"_state": original_state, "key": "val"}
    result = make_clean_dict(d)
    assert "_state" in d
    assert d["_state"] is original_state


# ---------------------------------------------------------------------------
# Code
# ---------------------------------------------------------------------------

def test_code_init_defaults():
    code = Code()
    assert code.indent == -1
    assert code.stdout is sys.stdout
    assert code.stderr is sys.stderr


def test_code_init_custom_streams():
    out = io.StringIO()
    err = io.StringIO()
    code = Code(indent=2, stdout=out, stderr=err)
    assert code.indent == 2
    assert code.stdout is out
    assert code.stderr is err


def test_code_init_default_indent():
    code = Code(indent=0)
    assert code.indent == 0


def test_code_get_import_lines_no_imports():
    code = Code()
    code.imports = {}
    result = code.get_import_lines()
    assert result == []


def test_code_get_import_lines_with_imports():
    code = Code()
    code.imports = {"User": "django.contrib.auth.models"}
    result = code.get_import_lines()
    assert any("from django.contrib.auth.models import User" in line for line in result)


def test_code_str_no_imports():
    code = Code(indent=0)
    code.imports = {}
    code.lines_data = ["pass"]

    # Patch lines property
    type(code).lines = property(lambda self: ["pass"])
    result = str(code)
    assert "pass" in result


def test_code_str_with_imports():
    err = io.StringIO()
    code = Code(indent=0, stderr=err)
    code.imports = {"User": "django.contrib.auth.models"}

    type(code).lines = property(lambda self: ["pass"])
    result = str(code)
    assert "from django.contrib.auth.models import User" in result


# ---------------------------------------------------------------------------
# check_dependencies
# ---------------------------------------------------------------------------

def _make_mock_model(name, fk_models=None, m2m_models=None):
    """Helper to create a mock model for check_dependencies."""
    model = MagicMock()
    model.__name__ = name

    fields = []
    if fk_models:
        for fk_name in fk_models:
            field = MagicMock()
            field.remote_field = MagicMock()
            field.remote_field.model = MagicMock()
            field.remote_field.model.__name__ = fk_name
            fields.append(field)
    model._meta.fields = fields

    m2m_fields = []
    if m2m_models:
        for m2m_name in m2m_models:
            field = MagicMock()
            field.remote_field = MagicMock()
            field.remote_field.model = MagicMock()
            field.remote_field.model.__name__ = m2m_name
            m2m_fields.append(field)
    model._meta.many_to_many = m2m_fields

    return model


def _make_mock_model_code(name):
    mc = MagicMock()
    mc.model = MagicMock()
    mc.model.__name__ = name
    return mc


def test_check_dependencies_no_fields():
    model = _make_mock_model("MyModel")
    result = check_dependencies(model, [], set())
    assert result is True


def test_check_dependencies_fk_in_queue():
    model = _make_mock_model("Child", fk_models=["Parent"])
    queue = [_make_mock_model_code("Parent")]
    result = check_dependencies(model, queue, set())
    assert result is True


def test_check_dependencies_fk_not_in_queue_not_available():
    model = _make_mock_model("Child", fk_models=["Parent"])
    result = check_dependencies(model, [], set())
    # Parent not in available_models, so dependency is skipped => True
    assert result is True


def test_check_dependencies_fk_not_in_queue_but_available():
    parent_model = MagicMock()
    parent_model.__name__ = "Parent"

    child = _make_mock_model("Child")
    field = MagicMock()
    field.remote_field = MagicMock()
    field.remote_field.model = parent_model
    child._meta.fields = [field]
    child._meta.many_to_many = []

    available = {parent_model}
    result = check_dependencies(child, [], available)
    assert result is False


def test_check_dependencies_m2m_not_in_queue():
    model = _make_mock_model("MyModel", m2m_models=["Related"])
    result = check_dependencies(model, [], set())
    assert result is False


def test_check_dependencies_m2m_in_queue():
    model = _make_mock_model("MyModel", m2m_models=["Related"])
    queue = [_make_mock_model_code("Related")]
    result = check_dependencies(model, queue, set())
    assert result is True


def test_check_dependencies_self_reference():
    model = _make_mock_model("MyModel", fk_models=["MyModel"])
    result = check_dependencies(model, [], set())
    assert result is True


def test_check_dependencies_content_type():
    model = _make_mock_model("MyModel", fk_models=["ContentType"])
    result = check_dependencies(model, [], set())
    assert result is True


def test_check_dependencies_no_remote_field():
    model = MagicMock()
    model.__name__ = "MyModel"
    field = MagicMock()
    field.remote_field = None
    model._meta.fields = [field]
    model._meta.many_to_many = []
    result = check_dependencies(model, [], set())
    assert result is True


# ---------------------------------------------------------------------------
# get_models
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_get_models_empty_returns_all():
    models = get_models([])
    assert isinstance(models, list)
    assert len(models) > 0


@pytest.mark.django_db
def test_get_models_specific_app():
    models = get_models(["auth"])
    assert isinstance(models, list)
    model_names = [m.__name__ for m in models]
    assert "User" in model_names


@pytest.mark.django_db
def test_get_models_specific_model():
    models = get_models(["auth.User"])
    assert len(models) == 1
    assert models[0].__name__ == "User"


@pytest.mark.django_db
def test_get_models_excludes_content_type():
    models = get_models(["contenttypes"])
    model_names = [m.__name__ for m in models]
    assert "ContentType" not in model_names


@pytest.mark.django_db
def test_get_models_multiple_apps():
    models = get_models(["auth", "contenttypes"])
    assert isinstance(models, list)


# ---------------------------------------------------------------------------
# get_attribute_value
# ---------------------------------------------------------------------------

def test_get_attribute_value_skip_autofield():
    item = MagicMock()
    field = MagicMock(spec=AutoField)
    field.name = "id"
    item.id = 1
    context = {"__available_models": set()}
    with pytest.raises(SkipValue):
        get_attribute_value(item, field, context, skip_autofield=True)


def test_get_attribute_value_autofield_not_skipped():
    item = MagicMock()
    field = MagicMock(spec=AutoField)
    field.name = "id"
    item.id = 42
    context = {"__available_models": set()}
    result = get_attribute_value(item, field, context, skip_autofield=False)
    assert result == repr(42)


def test_get_attribute_value_boolean_field_true():
    item = MagicMock()
    field = MagicMock(spec=BooleanField)
    field.name = "active"
    item.active = 1  # stored as int by some DBs
    context = {"__available_models": set()}
    result = get_attribute_value(item, field, context, skip_autofield=False)
    assert result == "True"


def test_get_attribute_value_boolean_field_false():
    item = MagicMock()
    field = MagicMock(spec=BooleanField)
    field.name = "active"
    item.active = 0
    context = {"__available_models": set()}
    result = get_attribute_value(item, field, context, skip_autofield=False)
    assert result == "False"


def test_get_attribute_value_boolean_field_none():
    item = MagicMock()
    field = MagicMock(spec=BooleanField)
    field.name = "flag"
    item.flag = None
    context = {"__available_models": set()}
    result = get_attribute_value(item, field, context, skip_autofield=False)
    assert result == "None"


def test_get_attribute_value_file_field():
    item = MagicMock()
    field = MagicMock(spec=FileField)
    field.name = "photo"
    item.photo = "path/to/file.jpg"
    context = {"__available_models": set()}
    result = get_attribute_value(item, field, context, skip_autofield=False)
    assert "path/to/file.jpg" in result


def test_get_attribute_value_none_value():
    item = MagicMock()
    field = MagicMock()
    # Not an AutoField, BooleanField, FileField, ForeignKey, DateField, DateTimeField
    field.name = "description"
    field.__class__ = object  # plain field
    item.description = None
    context = {"__available_models": set()}
    result = get_attribute_value(item, field, context, skip_autofield=False)
    assert result == "None"


def test_get_attribute_value_plain_string():
    item = MagicMock()
    field = MagicMock()
    field.name = "username"
    field.__class__ = object
    item.username = "testuser"
    context = {"__available_models": set()}
    result = get_attribute_value(item, field, context, skip_autofield=False)
    assert result == repr("testuser")


def test_get_attribute_value_object_does_not_exist():
    field = MagicMock()
    field.name = "related"

    class FakeItem:
        @property
        def related(self):
            raise ObjectDoesNotExist("not found")
        class __class__:
            __name__ = "FakeItem"

    item_obj = FakeItem()
    context = {"__available_models": set()}
    with pytest.raises(SkipValue):
        get_attribute_value(item_obj, field, context, skip_autofield=False)


def test_get_attribute_value_date_field():
    item = MagicMock()
    field = MagicMock(spec=DateField)
    field.name = "birth_date"
    item.birth_date = datetime.date(2020, 6, 15)
    context = {"__available_models": set()}
    result = get_attribute_value(item, field, context, skip_autofield=False)
    assert "2020-06-15" in result
    assert "dateutil.parser.parse" in result


def test_get_attribute_value_datetime_field():
    item = MagicMock()
    field = MagicMock(spec=DateTimeField)
    field.name = "created_at"
    item.created_at = datetime.datetime(2020, 6, 15, 12, 0, 0)
    context = {"__available_models": set()}
    result = get_attribute_value(item, field, context, skip_autofield=False)
    assert "dateutil.parser.parse" in result


def test_get_attribute_value_fk_in_context():
    item = MagicMock()
    fk_value = MagicMock()
    fk_value.__class__.__name__ = "Group"
    fk_value._meta.pk.name = "id"
    fk_value.id = 5

    field = MagicMock(spec=ForeignKey)
    field.name = "group"
    field.remote_field = MagicMock()
    from django.contrib.contenttypes.models import ContentType
    field.remote_field.model = Group  # Not ContentType
    item.group = fk_value

    context = {
        "__available_models": set(),
        "Group_5": "group_5",
    }
    result = get_attribute_value(item, field, context, skip_autofield=False)
    assert result == "group_5"


def test_get_attribute_value_fk_none():
    item = MagicMock()
    field = MagicMock(spec=ForeignKey)
    field.name = "parent"
    item.parent = None
    context = {"__available_models": set()}
    result = get_attribute_value(item, field, context, skip_autofield=False)
    assert result == "None"


def test_get_attribute_value_fk_do_later():
    # Create a real class so that fk_value.__class__ can be put in available_models
    class SomeModel:
        __name__ = "SomeModel"
        __module__ = "myapp.models"
        _meta = MagicMock()

    fk_value = SomeModel()
    fk_value._meta.pk.name = "id"
    fk_value.id = 99
    fk_value.__class__.__name__ = "SomeModel"

    field = MagicMock(spec=ForeignKey)
    field.name = "related"
    field.remote_field = MagicMock()
    field.remote_field.model = SomeModel  # not ContentType

    item = MagicMock()
    item.related = fk_value

    context = {
        "__available_models": {SomeModel},
        "__extra_imports": {},
    }
    with pytest.raises(DoLater):
        get_attribute_value(item, field, context, skip_autofield=False, force=False)


def test_get_attribute_value_fk_variable_name_none_raises_skip_value():
    # Line 784: key in context but variable_name is None → SkipValue
    fk_value = MagicMock()
    fk_value.__class__.__name__ = "Group"
    fk_value._meta.pk.name = "id"
    fk_value.id = 7

    field = MagicMock(spec=ForeignKey)
    field.name = "group"
    field.remote_field = MagicMock()
    field.remote_field.model = Group  # Not ContentType

    item = MagicMock()
    item.group = fk_value

    context = {
        "__available_models": set(),
        "Group_7": None,  # variable_name is None → should raise SkipValue
    }
    with pytest.raises(SkipValue):
        get_attribute_value(item, field, context, skip_autofield=False)


def test_get_attribute_value_fk_not_in_available_models_returns_locator():
    # Lines 788-790: key not in context, class not in available_models → orm_item_locator
    fk_value = MagicMock()
    fk_value.__class__.__name__ = "Group"
    fk_value._meta.pk.name = "id"
    fk_value.id = 8
    fk_value._meta.object_name = "Group"
    fk_value.__module__ = "django.contrib.auth.models"

    field = MagicMock(spec=ForeignKey)
    field.name = "group"
    field.remote_field = MagicMock()
    field.remote_field.model = Group  # Not ContentType

    item = MagicMock()
    item.group = fk_value

    context = {
        "__available_models": set(),  # fk_value.__class__ not in here
        "__extra_imports": {},
    }
    with patch("django_extensions.management.commands.dumpscript.orm_item_locator", return_value="mocked_locator"):
        result = get_attribute_value(item, field, context, skip_autofield=False)

    assert result == "mocked_locator"
    assert context["__extra_imports"].get("Group") == "django.contrib.auth.models"


# ---------------------------------------------------------------------------
# orm_item_locator
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_orm_item_locator_basic(django_db_setup):
    user = User(username="testlocator", id=1)
    result = orm_item_locator(user)
    assert "locate_object" in result
    assert "User" in result


@pytest.mark.django_db
def test_orm_item_locator_contains_pk_name(django_db_setup):
    user = User(username="pktest", id=42)
    result = orm_item_locator(user)
    assert "id" in result


def test_orm_item_locator_nested_pk():
    # Lines 72-74: pk_value itself has _meta → while loop body executes
    pk_mock = MagicMock()
    pk_mock._meta.object_name = "OtherModel"
    pk_mock._meta.pk.name = "id"
    pk_mock.id = 5  # plain int: hasattr(5, "_meta") is False → loop stops

    # Patch make_clean_dict so orm_obj.__dict__ is not accessed (avoids MagicMock internals)
    with patch("django_extensions.management.commands.dumpscript.make_clean_dict", return_value={}):
        orm_obj = MagicMock()
        orm_obj._meta.object_name = "MyModel"
        orm_obj._meta.pk.name = "fk_field"
        orm_obj.fk_field = pk_mock

        result = orm_item_locator(orm_obj)

    assert "locate_object" in result
    assert "OtherModel" in result
    assert "MyModel" in result


@pytest.mark.django_db
def test_orm_item_locator_naive_datetime(django_db_setup):
    # Line 83: naive datetime value → make_aware is called
    naive_dt = datetime.datetime(2020, 6, 15, 10, 30, 0)
    user = User(username="dttest", id=99, date_joined=naive_dt)
    result = orm_item_locator(user)
    assert "dateutil.parser.parse" in result


@pytest.mark.django_db
def test_orm_item_locator_non_standard_value(django_db_setup):
    # Line 88: value is not None and not str/int/float → converted via str()
    from decimal import Decimal
    user = User(username="dectest", id=77)
    user.__dict__["custom_field"] = Decimal("9.99")
    result = orm_item_locator(user)
    assert "9.99" in result


# ---------------------------------------------------------------------------
# ModelCode
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_model_code_init():
    stdout = io.StringIO()
    stderr = io.StringIO()
    mc = ModelCode(model=User, context={}, stdout=stdout, stderr=stderr, options={"skip_autofield": True})
    assert mc.model is User
    assert mc.context == {}
    assert mc.instances == []


@pytest.mark.django_db
def test_model_code_get_imports():
    mc = ModelCode(model=User, context={})
    imports = mc.get_imports()
    assert "User" in imports
    assert "auth" in imports["User"] or "django" in imports["User"]


@pytest.mark.django_db
def test_model_code_imports_property():
    mc = ModelCode(model=User, context={})
    imports = mc.imports
    assert "User" in imports


@pytest.mark.django_db
def test_model_code_get_lines_empty_db():
    stdout = io.StringIO()
    stderr = io.StringIO()
    mc = ModelCode(
        model=User,
        context={"__available_models": set(), "__extra_imports": {}},
        stdout=stdout,
        stderr=stderr,
        options={"skip_autofield": True},
    )
    lines = mc.get_lines()
    assert isinstance(lines, list)


# ---------------------------------------------------------------------------
# Script.__init__
# ---------------------------------------------------------------------------

def test_script_init_defaults():
    stdout = io.StringIO()
    stderr = io.StringIO()
    script = Script(models=[], stdout=stdout, stderr=stderr, options={"skip_autofield": True})
    assert script.models == []
    assert "__available_models" in script.context
    assert "__extra_imports" in script.context


def test_script_init_with_context():
    stdout = io.StringIO()
    stderr = io.StringIO()
    ctx = {}
    script = Script(models=[], context=ctx, stdout=stdout, stderr=stderr, options={"skip_autofield": True})
    assert script.context is ctx
    assert "__available_models" in ctx


def test_script_init_no_models():
    stdout = io.StringIO()
    stderr = io.StringIO()
    script = Script(models=[], stdout=stdout, stderr=stderr, options={"skip_autofield": True})
    assert len(script.models) == 0


# ---------------------------------------------------------------------------
# Script._queue_models
# ---------------------------------------------------------------------------

def test_script_queue_models_empty():
    stdout = io.StringIO()
    stderr = io.StringIO()
    script = Script(models=[], stdout=stdout, stderr=stderr, options={"skip_autofield": True})
    queue = script._queue_models([], context=script.context)
    assert queue == []


@pytest.mark.django_db
def test_script_queue_models_with_models():
    stdout = io.StringIO()
    stderr = io.StringIO()
    models = [User]
    ctx = {
        "__available_models": set(models),
        "__extra_imports": {},
    }
    script = Script(models=list(models), stdout=stdout, stderr=stderr, options={"skip_autofield": True})
    queue = script._queue_models(list(models), context=ctx)
    assert len(queue) >= 1


# ---------------------------------------------------------------------------
# Script.get_lines
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_script_get_lines_empty():
    stdout = io.StringIO()
    stderr = io.StringIO()
    script = Script(models=[], stdout=stdout, stderr=stderr, options={"skip_autofield": True})
    lines = script.get_lines()
    assert isinstance(lines, list)
    assert len(lines) > 0


@pytest.mark.django_db
def test_script_str_empty():
    stdout = io.StringIO()
    stderr = io.StringIO()
    script = Script(models=[], stdout=stdout, stderr=stderr, options={"skip_autofield": True})
    result = str(script)
    assert isinstance(result, str)
    assert "def import_data" in result or "#!/usr/bin/env python" in result


# ---------------------------------------------------------------------------
# Command.add_arguments
# ---------------------------------------------------------------------------

def test_command_add_arguments():
    from django_extensions.management.commands.dumpscript import Command
    from argparse import ArgumentParser
    cmd = Command()
    parser = ArgumentParser()
    cmd.add_arguments(parser)
    args = parser.parse_args(["auth"])
    assert args.appname == ["auth"]
    assert args.skip_autofield is True


def test_command_add_arguments_autofield_flag():
    from django_extensions.management.commands.dumpscript import Command
    from argparse import ArgumentParser
    cmd = Command()
    parser = ArgumentParser()
    cmd.add_arguments(parser)
    args = parser.parse_args(["auth", "--autofield"])
    assert args.skip_autofield is False


# ---------------------------------------------------------------------------
# Command.handle
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_command_handle_basic():
    from django.test import override_settings
    from django_extensions.management.commands.dumpscript import Command
    stdout = io.StringIO()
    stderr = io.StringIO()
    cmd = Command(stdout=stdout, stderr=stderr)
    cmd.handle(appname=["auth"], skip_autofield=True)
    output = stdout.getvalue()
    assert isinstance(output, str)


# ---------------------------------------------------------------------------
# InstanceCode.__init__
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_instance_code_init(db):
    user = User(username="ic_test", id=1)
    stdout = io.StringIO()
    stderr = io.StringIO()
    ic = InstanceCode(
        instance=user,
        id=1,
        context={"__available_models": set(), "__extra_imports": {}},
        stdout=stdout,
        stderr=stderr,
        options={"skip_autofield": True},
    )
    assert ic.instance is user
    assert ic.model is User
    assert ic.instantiated is False
    assert ic.skip_me is None
    assert isinstance(ic.waiting_list, list)
    assert isinstance(ic.many_to_many_waiting_list, dict)


@pytest.mark.django_db
def test_instance_code_variable_name(db):
    user = User(username="varname_test", id=7)
    ic = InstanceCode(
        instance=user,
        id=3,
        context={"__available_models": set(), "__extra_imports": {}},
        options={"skip_autofield": True},
    )
    assert "_3" in ic.variable_name
    assert "auth_user" in ic.variable_name


# ---------------------------------------------------------------------------
# InstanceCode.instantiate
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_instance_code_instantiate(db):
    user = User(username="inst_test", id=10)
    ic = InstanceCode(
        instance=user,
        id=10,
        context={"__available_models": set(), "__extra_imports": {}},
        options={"skip_autofield": True},
    )
    lines = ic.instantiate()
    assert len(lines) == 1
    assert "User()" in lines[0]
    assert ic.instantiated is True


@pytest.mark.django_db
def test_instance_code_instantiate_twice(db):
    user = User(username="double_inst", id=11)
    ic = InstanceCode(
        instance=user,
        id=11,
        context={"__available_models": set(), "__extra_imports": {}},
        options={"skip_autofield": True},
    )
    lines1 = ic.instantiate()
    lines2 = ic.instantiate()
    assert len(lines1) == 1
    assert len(lines2) == 0


# ---------------------------------------------------------------------------
# InstanceCode.get_lines with a real saved user
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_instance_code_get_lines_saved_user(db):
    user = User.objects.create_user(username="getlines_test", password="pass123")
    ic = InstanceCode(
        instance=user,
        id=1,
        context={"__available_models": set(), "__extra_imports": {}},
        options={"skip_autofield": True},
    )
    lines = ic.get_lines()
    assert isinstance(lines, list)


@pytest.mark.django_db
def test_instance_code_get_lines_force(db):
    user = User.objects.create_user(username="force_test", password="pass123")
    ic = InstanceCode(
        instance=user,
        id=1,
        context={"__available_models": set(), "__extra_imports": {}},
        options={"skip_autofield": True},
    )
    lines = ic.get_lines(force=True)
    assert isinstance(lines, list)


# ---------------------------------------------------------------------------
# InstanceCode.skip
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_instance_code_skip_normal_model(db):
    user = User.objects.create_user(username="skip_test", password="pass")
    ic = InstanceCode(
        instance=user,
        id=1,
        context={"__available_models": set(), "__extra_imports": {}},
        options={"skip_autofield": True},
    )
    result = ic.skip()
    assert isinstance(result, bool)


@pytest.mark.django_db
def test_instance_code_skip_caches_result(db):
    user = User.objects.create_user(username="cache_skip", password="pass")
    ic = InstanceCode(
        instance=user,
        id=1,
        context={"__available_models": set(), "__extra_imports": {}},
        options={"skip_autofield": True},
    )
    ic.skip_me = True
    assert ic.skip() is True


@pytest.mark.django_db
def test_instance_code_skip_sets_context_none_when_subclass_parent(db):
    """Cover lines 371-374: when model is parent of exactly one sub-object,
    skip() sets context[key]=None and skip_me=True."""
    user = User.objects.create_user(username="subclass_skip", password="pass")

    # Build a mock sub-object whose _meta.parents contains User
    sub_obj = MagicMock()
    sub_obj._meta.parents = {User: None}

    mock_collector = MagicMock()
    mock_collector.data = {"some_model": [sub_obj]}

    context = {"__available_models": set(), "__extra_imports": {}}
    ic = InstanceCode(
        instance=user,
        id=1,
        context=context,
        options={"skip_autofield": True},
    )

    with patch(
        "django_extensions.management.commands.dumpscript.Collector",
        return_value=mock_collector,
    ):
        result = ic.skip()

    assert result is True
    assert ic.skip_me is True
    pk_name = user._meta.pk.name
    key = "%s_%s" % (User.__name__, getattr(user, pk_name))
    assert key in context
    assert context[key] is None


# ---------------------------------------------------------------------------
# InstanceCode.get_many_to_many_lines
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_instance_code_m2m_lines_empty(db):
    user = User.objects.create_user(username="m2m_test", password="pass")
    ic = InstanceCode(
        instance=user,
        id=1,
        context={"__available_models": set(), "__extra_imports": {}},
        options={"skip_autofield": True},
    )
    # Empty m2m waiting list
    ic.many_to_many_waiting_list = {}
    lines = ic.get_many_to_many_lines()
    assert lines == []


def _make_m2m_instance_code(username="m2m_user", user_id=1):
    """Helper: create an InstanceCode for a User with a mocked many_to_many_waiting_list."""
    user = MagicMock()
    user._meta.db_table = "auth_user"
    user._meta.pk.name = "id"
    user._meta.many_to_many = []
    user.__class__.__name__ = "User"
    user.id = user_id

    ic = InstanceCode.__new__(InstanceCode)
    ic.instance = user
    ic.model = MagicMock()
    ic.context = {"__available_models": set(), "__extra_imports": {}}
    ic.variable_name = "auth_user_1"
    ic.skip_me = None
    ic.instantiated = False
    ic.waiting_list = []
    ic.many_to_many_waiting_list = {}
    ic.imports = {}
    ic.options = {"skip_autofield": True}
    import sys
    ic.stdout = sys.stdout
    ic.stderr = sys.stderr
    ic.indent = 0
    return ic


def _make_field_mock(field_name="groups"):
    field = MagicMock()
    field.name = field_name
    return field


def _make_rel_item_mock(class_name="Group", pk_name="id", pk_value=5):
    rel_item = MagicMock()
    rel_item.__class__.__name__ = class_name
    rel_item._meta.pk.name = pk_name
    rel_item._meta.object_name = class_name
    rel_item.__module__ = "django.contrib.auth.models"
    setattr(rel_item, pk_name, pk_value)
    return rel_item


def test_instance_code_m2m_lines_key_in_context():
    """Lines 434-443: rel_item key IS in context → add line generated."""
    ic = _make_m2m_instance_code()
    field = _make_field_mock("groups")
    rel_item = _make_rel_item_mock("Group", "id", 5)

    ic.context["Group_5"] = "group_var_5"
    ic.many_to_many_waiting_list = {field: [rel_item]}

    lines = ic.get_many_to_many_lines()

    assert any("auth_user_1.groups.add(group_var_5)" in line for line in lines)
    # trailing empty string appended when lines is non-empty (line 458)
    assert lines[-1] == ""
    # rel_item removed from waiting list (line 444)
    assert rel_item not in ic.many_to_many_waiting_list[field]


def test_instance_code_m2m_lines_key_in_context_appends_empty_string():
    """Line 457-458: when lines is non-empty, an empty string is appended."""
    ic = _make_m2m_instance_code()
    field = _make_field_mock("groups")
    rel_item = _make_rel_item_mock("Group", "id", 7)

    ic.context["Group_7"] = "group_var_7"
    ic.many_to_many_waiting_list = {field: [rel_item]}

    lines = ic.get_many_to_many_lines()

    assert len(lines) == 2
    assert lines[1] == ""


def test_instance_code_m2m_lines_keyerror_force_false():
    """Lines 445-446: KeyError raised and force=False → item kept, no line added."""
    ic = _make_m2m_instance_code()
    field = _make_field_mock("groups")
    rel_item = _make_rel_item_mock("Group", "id", 99)
    # Key NOT in context → KeyError
    ic.many_to_many_waiting_list = {field: [rel_item]}

    lines = ic.get_many_to_many_lines(force=False)

    assert lines == []
    # Item NOT removed from waiting list
    assert rel_item in ic.many_to_many_waiting_list[field]


def test_instance_code_m2m_lines_keyerror_force_true():
    """Lines 446-455: KeyError + force=True → orm_item_locator used, line added, item removed."""
    ic = _make_m2m_instance_code()
    field = _make_field_mock("groups")
    rel_item = _make_rel_item_mock("Group", "id", 10)
    rel_item.__module__ = "django.contrib.auth.models"
    # Key NOT in context
    ic.many_to_many_waiting_list = {field: [rel_item]}

    with patch(
        "django_extensions.management.commands.dumpscript.orm_item_locator",
        return_value="mocked_locator()",
    ):
        lines = ic.get_many_to_many_lines(force=True)

    assert any("auth_user_1.groups.add( mocked_locator() )" in line for line in lines)
    # trailing empty string (line 458)
    assert lines[-1] == ""
    # rel_item removed from waiting list (line 455)
    assert rel_item not in ic.many_to_many_waiting_list[field]
    # extra import recorded (lines 448-450)
    assert ic.context["__extra_imports"].get("Group") == "django.contrib.auth.models"


def test_instance_code_m2m_lines_multiple_fields():
    """Multiple fields with mixed context hits."""
    ic = _make_m2m_instance_code()
    field1 = _make_field_mock("groups")
    field2 = _make_field_mock("permissions")
    rel1 = _make_rel_item_mock("Group", "id", 1)
    rel2 = _make_rel_item_mock("Permission", "id", 2)

    ic.context["Group_1"] = "grp_1"
    # Permission_2 NOT in context → KeyError when force=False

    ic.many_to_many_waiting_list = {field1: [rel1], field2: [rel2]}

    lines = ic.get_many_to_many_lines(force=False)

    assert any("auth_user_1.groups.add(grp_1)" in line for line in lines)
    assert not any("permissions" in line for line in lines)


# ---------------------------------------------------------------------------
# ModelCode.get_lines with saved instances
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_model_code_get_lines_with_user(db):
    User.objects.create_user(username="mc_lines_user", password="pass")
    stdout = io.StringIO()
    stderr = io.StringIO()
    mc = ModelCode(
        model=User,
        context={"__available_models": {User}, "__extra_imports": {}},
        stdout=stdout,
        stderr=stderr,
        options={"skip_autofield": True},
    )
    lines = mc.get_lines()
    assert isinstance(lines, list)


# ---------------------------------------------------------------------------
# Script.get_lines with real model
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_script_get_lines_with_user(db):
    User.objects.create_user(username="script_user", password="pass")
    stdout = io.StringIO()
    stderr = io.StringIO()
    script = Script(
        models=[User],
        stdout=stdout,
        stderr=stderr,
        options={"skip_autofield": True},
    )
    lines = script.get_lines()
    assert isinstance(lines, list)
    assert len(lines) > 0


# ---------------------------------------------------------------------------
# InstanceCode.get_waiting_list
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_instance_code_get_waiting_list(db):
    user = User.objects.create_user(username="waiting_list_user", password="pass")
    ic = InstanceCode(
        instance=user,
        id=1,
        context={"__available_models": set(), "__extra_imports": {}},
        options={"skip_autofield": True},
    )
    lines = ic.get_waiting_list()
    assert isinstance(lines, list)


# ---------------------------------------------------------------------------
# InstanceCode.__init__ – uncovered lines 289, 301-303
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_instance_code_init_context_none_creates_empty_dict(db):
    """Line 289: when context=None is passed, it is replaced with {}."""
    user = User(username="ctx_none_test", id=99)
    ic = InstanceCode(
        instance=user,
        id=99,
        context=None,
        options={"skip_autofield": True},
    )
    assert isinstance(ic.context, dict)
    assert ic.context == {}


@pytest.mark.django_db
def test_instance_code_init_m2m_non_auto_created_skipped(db):
    """Line 301: M2M field with auto_created=False triggers continue, so it is
    not added to many_to_many_waiting_list."""
    user = User(username="m2m_skip_test", id=42)

    mock_through = MagicMock()
    mock_through._meta.auto_created = False  # not auto_created → continue

    mock_field = MagicMock()
    mock_field.remote_field.through = mock_through
    mock_field.name = "groups"

    with patch.object(type(user._meta), "many_to_many", new_callable=lambda: property(lambda self: [mock_field])):
        ic = InstanceCode(
            instance=user,
            id=1,
            context={},
            options={"skip_autofield": True},
        )

    assert mock_field not in ic.many_to_many_waiting_list


def test_instance_code_init_m2m_attribute_error_handled():
    """Lines 302-303: AttributeError on through._meta.auto_created is caught and
    the field is still added to many_to_many_waiting_list."""
    mock_through = MagicMock()
    # Make accessing auto_created raise AttributeError
    type(mock_through._meta).auto_created = property(
        lambda self: (_ for _ in ()).throw(AttributeError("no auto_created"))
    )

    mock_field = MagicMock()
    mock_field.remote_field.through = mock_through
    mock_field.name = "fake_m2m"

    mock_model_meta = MagicMock()
    mock_model_meta.fields = []
    mock_model_meta.many_to_many = [mock_field]
    mock_model_meta.db_table = "fake_table"

    class FakeModel:
        _meta = mock_model_meta

    mock_instance = MagicMock()
    mock_instance._meta = mock_model_meta
    mock_instance.__class__ = FakeModel
    # Make getattr(instance, field.name).all() return []
    getattr(mock_instance, "fake_m2m").all.return_value = []

    ic = InstanceCode(
        instance=mock_instance,
        id=1,
        context={},
        options={"skip_autofield": True},
    )

    assert mock_field in ic.many_to_many_waiting_list
