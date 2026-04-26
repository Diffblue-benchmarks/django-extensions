import gzip
import io
import os
import tempfile

import pytest

from django_extensions.utils.dia2django import (
    addparentstofks,
    dia2django,
    find_index,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_dia_file(xml_content: str) -> str:
    """Write a gzip-compressed dia XML file to a temp path and return the path."""
    fd, path = tempfile.mkstemp(suffix=".dia")
    os.close(fd)
    with open(path, "wb") as f:
        buf = io.BytesIO()
        with gzip.GzipFile(fileobj=buf, mode="wb") as gz:
            gz.write(xml_content.encode("utf-8"))
        f.write(buf.getvalue())
    return path


def _simple_dia_xml(classes=None, generalizations=None, packages=None):
    """Build a minimal dia XML string."""
    objects = ""
    obj_id = 0

    classes = classes or []
    generalizations = generalizations or []
    packages = packages or []

    for cls in classes:
        name = cls["name"]
        attrs = cls.get("attrs", [])
        attr_xml = ""
        if attrs:
            composite_xml = ""
            for a in attrs:
                visibility_val = a.get("visibility", "0")
                composite_xml += """
          <dia:composite type="umlattribute">
            <dia:attribute name="name">
              <dia:string>#{name}#</dia:string>
            </dia:attribute>
            <dia:attribute name="type">
              <dia:string>#{type}#</dia:string>
            </dia:attribute>
            <dia:attribute name="value">
              <dia:string>#{value}#</dia:string>
            </dia:attribute>
            <dia:attribute name="visibility">
              <dia:enum val="{vis}"/>
            </dia:attribute>
          </dia:composite>""".format(
                    name=a["name"],
                    type=a["type"],
                    value=a.get("value", "#"),
                    vis=visibility_val,
                )
            attr_xml = '<dia:attribute name="attributes">' + composite_xml + "</dia:attribute>"
        objects += """
    <dia:object type="UML - Class" id="O{id}">
      <dia:attribute name="name">
        <dia:string>#{cls_name}#</dia:string>
      </dia:attribute>
      {attr_xml}
    </dia:object>""".format(
            id=obj_id, cls_name=name, attr_xml=attr_xml
        )
        cls["_id"] = "O%d" % obj_id
        obj_id += 1

    for gen in generalizations:
        parent_id = gen["parent_id"]
        child_id = gen["child_id"]
        objects += """
    <dia:object type="UML - Generalization" id="O{id}">
      <dia:connection handle="0" to="{child_id}" connection="8"/>
      <dia:connection handle="1" to="{parent_id}" connection="6"/>
    </dia:object>""".format(
            id=obj_id, child_id=child_id, parent_id=parent_id
        )
        obj_id += 1

    for pkg in packages:
        objects += """
    <dia:object type="UML - SmallPackage" id="O{id}">
      <dia:string>#{pkg_name}#</dia:string>
    </dia:object>""".format(
            id=obj_id, pkg_name=pkg
        )
        obj_id += 1

    return """<?xml version="1.0" encoding="UTF-8"?>
<dia:diagram xmlns:dia="http://www.lysator.liu.se/~alla/dia/">
  <dia:layer name="Background" visible="true" active="true">
    {objects}
  </dia:layer>
</dia:diagram>""".format(
        objects=objects
    )


# ---------------------------------------------------------------------------
# Tests for find_index
# ---------------------------------------------------------------------------


def test_find_index_returns_key_when_found():
    fks = {
        "ClassA": [[], "id1", "class ClassA", 0],
        "ClassB": [[], "id2", "class ClassB", 0],
    }
    result = find_index(fks, "id2")
    assert result == "ClassB"


def test_find_index_returns_none_when_not_found():
    fks = {
        "ClassA": [[], "id1", "class ClassA", 0],
    }
    result = find_index(fks, "id_missing")
    assert result is None


def test_find_index_empty_dict_returns_none():
    result = find_index({}, "any_id")
    assert result is None


def test_find_index_first_matching_key():
    fks = {
        "ClassA": [[], "id1", "class ClassA", 0],
        "ClassB": [[], "id1", "class ClassB", 0],
    }
    result = find_index(fks, "id1")
    assert result in ("ClassA", "ClassB")


# ---------------------------------------------------------------------------
# Tests for addparentstofks
# ---------------------------------------------------------------------------


def test_addparentstofks_replaces_base_class():
    fks = {
        "Animal": [[], "parent_id", "\nclass Animal(models.Model) :\n", 0],
        "Dog": [[], "son_id", "\nclass Dog(models.Model) :\n", 0],
    }
    rels = [("parent_id", "son_id")]
    addparentstofks(rels, fks)
    assert "Animal" in fks["Dog"][2]
    assert "models.Model" not in fks["Dog"][2]


def test_addparentstofks_adds_parent_to_deps():
    fks = {
        "Animal": [[], "parent_id", "\nclass Animal(models.Model) :\n", 0],
        "Dog": [[], "son_id", "\nclass Dog(models.Model) :\n", 0],
    }
    rels = [("parent_id", "son_id")]
    addparentstofks(rels, fks)
    assert "Animal" in fks["Dog"][0]


def test_addparentstofks_does_not_duplicate_parent():
    fks = {
        "Animal": [[], "parent_id", "\nclass Animal(models.Model) :\n", 0],
        "Dog": [["Animal"], "son_id", "\nclass Dog(models.Model) :\n", 0],
    }
    rels = [("parent_id", "son_id")]
    addparentstofks(rels, fks)
    assert fks["Dog"][0].count("Animal") == 1


def test_addparentstofks_empty_rels():
    fks = {
        "Animal": [[], "parent_id", "\nclass Animal(models.Model) :\n", 0],
    }
    addparentstofks([], fks)
    assert fks["Animal"][0] == []


# ---------------------------------------------------------------------------
# Tests for dia2django
# ---------------------------------------------------------------------------


def test_dia2django_simple_model_returns_string():
    xml = _simple_dia_xml(
        classes=[
            {
                "name": "MyModel",
                "attrs": [
                    {"name": "title", "type": "text", "value": "#"},
                ],
            }
        ]
    )
    path = _make_dia_file(xml)
    try:
        result = dia2django(path)
        assert isinstance(result, str)
    finally:
        os.unlink(path)


def test_dia2django_contains_class_name():
    xml = _simple_dia_xml(
        classes=[
            {
                "name": "Article",
                "attrs": [
                    {"name": "title", "type": "text", "value": "#"},
                ],
            }
        ]
    )
    path = _make_dia_file(xml)
    try:
        result = dia2django(path)
        assert "Article" in result
    finally:
        os.unlink(path)


def test_dia2django_text_field_mapping():
    xml = _simple_dia_xml(
        classes=[
            {
                "name": "Post",
                "attrs": [
                    {"name": "body", "type": "text", "value": "#"},
                ],
            }
        ]
    )
    path = _make_dia_file(xml)
    try:
        result = dia2django(path)
        assert "TextField" in result
    finally:
        os.unlink(path)


def test_dia2django_varchar_becomes_charfield():
    xml = _simple_dia_xml(
        classes=[
            {
                "name": "Person",
                "attrs": [
                    {"name": "name", "type": "varchar(100)", "value": "#"},
                ],
            }
        ]
    )
    path = _make_dia_file(xml)
    try:
        result = dia2django(path)
        assert "CharField" in result
        assert "max_length=100" in result
    finally:
        os.unlink(path)


def test_dia2django_int_field_mapping():
    xml = _simple_dia_xml(
        classes=[
            {
                "name": "Counter",
                "attrs": [
                    {"name": "count", "type": "int", "value": "#"},
                ],
            }
        ]
    )
    path = _make_dia_file(xml)
    try:
        result = dia2django(path)
        assert "IntegerField" in result
    finally:
        os.unlink(path)


def test_dia2django_empty_diagram_returns_empty():
    xml = _simple_dia_xml()
    path = _make_dia_file(xml)
    try:
        result = dia2django(path)
        assert result == ""
    finally:
        os.unlink(path)


def test_dia2django_multiple_classes():
    xml = _simple_dia_xml(
        classes=[
            {
                "name": "Author",
                "attrs": [{"name": "name", "type": "text", "value": "#"}],
            },
            {
                "name": "Book",
                "attrs": [{"name": "title", "type": "text", "value": "#"}],
            },
        ]
    )
    path = _make_dia_file(xml)
    try:
        result = dia2django(path)
        assert "Author" in result
        assert "Book" in result
    finally:
        os.unlink(path)


def test_dia2django_str_method_added():
    xml = _simple_dia_xml(
        classes=[
            {
                "name": "Widget",
                "attrs": [{"name": "label", "type": "text", "value": "#"}],
            }
        ]
    )
    path = _make_dia_file(xml)
    try:
        result = dia2django(path)
        assert "__str__" in result
    finally:
        os.unlink(path)


def test_dia2django_date_field_mapping():
    xml = _simple_dia_xml(
        classes=[
            {
                "name": "Event",
                "attrs": [{"name": "when", "type": "date", "value": "#"}],
            }
        ]
    )
    path = _make_dia_file(xml)
    try:
        result = dia2django(path)
        assert "DateField" in result
    finally:
        os.unlink(path)


def test_dia2django_boolean_field_mapping():
    xml = _simple_dia_xml(
        classes=[
            {
                "name": "Flag",
                "attrs": [{"name": "active", "type": "boolean", "value": "#"}],
            }
        ]
    )
    path = _make_dia_file(xml)
    try:
        result = dia2django(path)
        assert "BooleanField" in result
    finally:
        os.unlink(path)


def test_dia2django_with_generalization(capsys):
    classes = [
        {
            "name": "Animal",
            "attrs": [{"name": "name", "type": "text", "value": "#"}],
            "_id": "O0",
        },
        {
            "name": "Dog",
            "attrs": [{"name": "breed", "type": "text", "value": "#"}],
            "_id": "O1",
        },
    ]
    xml = _simple_dia_xml(
        classes=classes,
        generalizations=[{"parent_id": "O0", "child_id": "O1"}],
    )
    path = _make_dia_file(xml)
    try:
        result = dia2django(path)
        assert "Animal" in result
        assert "Dog" in result
    finally:
        os.unlink(path)


def test_dia2django_field_with_value():
    xml = _simple_dia_xml(
        classes=[
            {
                "name": "Config",
                "attrs": [
                    {"name": "max_val", "type": "IntegerField", "value": "default=0"},
                ],
            }
        ]
    )
    path = _make_dia_file(xml)
    try:
        result = dia2django(path)
        assert "IntegerField" in result
    finally:
        os.unlink(path)
