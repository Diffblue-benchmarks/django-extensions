import os
import tempfile

import pytest
import django
from django.apps import apps
from django.db.models import CASCADE
from django.template import Context

from django_extensions.management.modelviz import (
    ModelGraph,
    generate_dot,
    generate_graph_data,
    parse_file_or_list,
    use_model,
)


# ---------------------------------------------------------------------------
# parse_file_or_list
# ---------------------------------------------------------------------------

def test_parse_file_or_list_empty_string():
    assert parse_file_or_list("") == []


def test_parse_file_or_list_none():
    assert parse_file_or_list(None) == []


def test_parse_file_or_list_list():
    result = parse_file_or_list(["A", "B"])
    assert result == ["A", "B"]


def test_parse_file_or_list_tuple():
    result = parse_file_or_list(("A", "B"))
    assert result == ("A", "B")


def test_parse_file_or_list_set():
    result = parse_file_or_list({"A"})
    assert "A" in result


def test_parse_file_or_list_comma_string():
    result = parse_file_or_list("A, B, C")
    assert result == ["A", "B", "C"]


def test_parse_file_or_list_file():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
        f.write("ModelA\nModelB\n")
        fname = f.name
    try:
        result = parse_file_or_list(fname)
        assert result == ["ModelA", "ModelB"]
    finally:
        os.unlink(fname)


# ---------------------------------------------------------------------------
# ModelGraph.__init__
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_model_graph_init_defaults():
    mg = ModelGraph(["testapp"])
    assert mg.disable_fields is False
    assert mg.verbose_names is False
    assert mg.inheritance is True
    assert mg.sort_fields is True
    assert mg.graphs == []
    assert mg.app_labels == ["testapp"]


@pytest.mark.django_db
def test_model_graph_init_all_applications():
    mg = ModelGraph([], all_applications=True)
    assert "testapp" in mg.app_labels


@pytest.mark.django_db
def test_model_graph_init_include_models():
    mg = ModelGraph(["testapp"], include_models="Author,Book")
    assert "Author" in mg.include_models


@pytest.mark.django_db
def test_model_graph_init_exclude_models():
    mg = ModelGraph(["testapp"], exclude_models="Author")
    assert "Author" in mg.exclude_models


@pytest.mark.django_db
def test_model_graph_init_language():
    mg = ModelGraph(["testapp"], language="en")
    assert mg.language == "en"


# ---------------------------------------------------------------------------
# generate_graph_data / get_graph_data
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_generate_graph_data_runs():
    mg = ModelGraph(["testapp"])
    mg.generate_graph_data()
    assert isinstance(mg.graphs, list)


@pytest.mark.django_db
def test_get_graph_data_returns_dict():
    mg = ModelGraph(["testapp"])
    mg.generate_graph_data()
    data = mg.get_graph_data()
    assert "created_at" in data
    assert "graphs" in data


@pytest.mark.django_db
def test_get_graph_data_as_json():
    mg = ModelGraph(["testapp"])
    mg.generate_graph_data()
    data = mg.get_graph_data(as_json=True)
    for graph in data["graphs"]:
        for model_data in graph["models"]:
            assert "model" not in model_data


# ---------------------------------------------------------------------------
# use_model / skip_field
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_use_model_no_filter():
    mg = ModelGraph(["testapp"])
    assert mg.use_model("Author") is True


@pytest.mark.django_db
def test_use_model_include_match():
    mg = ModelGraph(["testapp"], include_models="Author")
    assert mg.use_model("Author") is True


@pytest.mark.django_db
def test_use_model_include_no_match():
    mg = ModelGraph(["testapp"], include_models="Book")
    assert mg.use_model("Author") is False


@pytest.mark.django_db
def test_use_model_include_wildcard():
    mg = ModelGraph(["testapp"], include_models="Auth*")
    assert mg.use_model("Author") is True


@pytest.mark.django_db
def test_use_model_exclude_match():
    mg = ModelGraph(["testapp"], exclude_models="Author")
    assert mg.use_model("Author") is False


@pytest.mark.django_db
def test_use_model_exclude_no_match():
    mg = ModelGraph(["testapp"], exclude_models="Book")
    assert mg.use_model("Author") is True


@pytest.mark.django_db
def test_use_model_top_level():
    assert use_model("Author", "Author", "") is True
    assert use_model("Author", "", "Author") is False


@pytest.mark.django_db
def test_skip_field_no_exclusions():
    mg = ModelGraph(["testapp"])
    app = apps.get_app_config("testapp")
    author_model = apps.get_model("testapp", "Author")
    field = author_model._meta.get_field("name")
    assert mg.skip_field(field) is False


@pytest.mark.django_db
def test_skip_field_by_name():
    mg = ModelGraph(["testapp"], exclude_columns="name")
    author_model = apps.get_model("testapp", "Author")
    field = author_model._meta.get_field("name")
    assert mg.skip_field(field) is True


@pytest.mark.django_db
def test_skip_field_verbose_name():
    mg = ModelGraph(["testapp"], verbose_names=True, exclude_columns="name")
    author_model = apps.get_model("testapp", "Author")
    field = author_model._meta.get_field("name")
    # verbose_name of 'name' field is 'name'
    assert mg.skip_field(field) is True


@pytest.mark.django_db
def test_skip_field_relation_fields_only():
    mg = ModelGraph(["testapp"], relation_fields_only=True)
    author_model = apps.get_model("testapp", "Author")
    field = author_model._meta.get_field("name")
    assert mg.skip_field(field) is True


# ---------------------------------------------------------------------------
# get_abstract_models
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_get_abstract_models_no_abstracts():
    mg = ModelGraph(["testapp"])
    author_model = apps.get_model("testapp", "Author")
    result = mg.get_abstract_models([author_model])
    assert isinstance(result, list)


# ---------------------------------------------------------------------------
# get_app_context
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_get_app_context():
    mg = ModelGraph(["testapp"])
    app = apps.get_app_config("testapp")
    ctx = mg.get_app_context(app)
    assert isinstance(ctx, Context)
    assert ctx["models"] == []


# ---------------------------------------------------------------------------
# get_appmodel_attributes
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_get_appmodel_attributes_relations_as_fields():
    mg = ModelGraph(["testapp"], relations_as_fields=True)
    book_model = apps.get_model("testapp", "Book")
    attrs = mg.get_appmodel_attributes(book_model)
    assert any(f.name == "author" for f in attrs)


@pytest.mark.django_db
def test_get_appmodel_attributes_no_relations():
    mg = ModelGraph(["testapp"], relations_as_fields=False)
    book_model = apps.get_model("testapp", "Book")
    attrs = mg.get_appmodel_attributes(book_model)
    # author is a ForeignKey (RelatedField), should be excluded
    assert not any(f.name == "author" for f in attrs)


# ---------------------------------------------------------------------------
# get_appmodel_abstracts
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_get_appmodel_abstracts():
    mg = ModelGraph(["testapp"])
    author_model = apps.get_model("testapp", "Author")
    result = mg.get_appmodel_abstracts(author_model)
    assert isinstance(result, list)


# ---------------------------------------------------------------------------
# get_appmodel_context
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_get_appmodel_context_basic():
    mg = ModelGraph(["testapp"])
    author_model = apps.get_model("testapp", "Author")
    ctx = mg.get_appmodel_context(author_model, [])
    assert ctx["name"] == "Author"
    assert ctx["fields"] == []
    assert ctx["relations"] == []


@pytest.mark.django_db
def test_get_appmodel_context_verbose_names():
    mg = ModelGraph(["testapp"], verbose_names=True)
    author_model = apps.get_model("testapp", "Author")
    ctx = mg.get_appmodel_context(author_model, [])
    assert "label" in ctx


# ---------------------------------------------------------------------------
# get_bases_abstract_fields
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_get_bases_abstract_fields():
    mg = ModelGraph(["testapp"])
    author_model = apps.get_model("testapp", "Author")
    result = mg.get_bases_abstract_fields(author_model)
    assert isinstance(result, list)


# ---------------------------------------------------------------------------
# get_inheritance_context
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_get_inheritance_context_multi_table():
    mg = ModelGraph(["testapp"])
    author_model = apps.get_model("testapp", "Author")
    book_model = apps.get_model("testapp", "Book")
    ctx = mg.get_inheritance_context(book_model, author_model)
    assert ctx["type"] == "inheritance"
    assert "inheritance" in ctx["label"]


@pytest.mark.django_db
def test_get_inheritance_context_hide_edge_labels():
    mg = ModelGraph(["testapp"], hide_edge_labels=True)
    author_model = apps.get_model("testapp", "Author")
    book_model = apps.get_model("testapp", "Book")
    ctx = mg.get_inheritance_context(book_model, author_model)
    assert ctx["label"] == ""


# ---------------------------------------------------------------------------
# get_models
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_get_models():
    mg = ModelGraph(["testapp"])
    app = apps.get_app_config("testapp")
    models = mg.get_models(app)
    model_names = [m.__name__ for m in models]
    assert "Author" in model_names
    assert "Book" in model_names


# ---------------------------------------------------------------------------
# get_relation_context
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_get_relation_context():
    mg = ModelGraph(["testapp"])
    book_model = apps.get_model("testapp", "Book")
    author_model = apps.get_model("testapp", "Author")
    field = book_model._meta.get_field("author")
    ctx = mg.get_relation_context(author_model, field, "label", "[arrowhead=none]")
    assert ctx["target"] == "Author"
    assert ctx["type"] == "ForeignKey"


# ---------------------------------------------------------------------------
# add_attributes
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_add_attributes_basic():
    mg = ModelGraph(["testapp"])
    author_model = apps.get_model("testapp", "Author")
    field = author_model._meta.get_field("name")
    result = mg.add_attributes(field, [])
    assert result["name"] == "name"
    assert result["abstract"] is False


@pytest.mark.django_db
def test_add_attributes_verbose_names():
    mg = ModelGraph(["testapp"], verbose_names=True)
    author_model = apps.get_model("testapp", "Author")
    field = author_model._meta.get_field("name")
    result = mg.add_attributes(field, [])
    assert "label" in result


@pytest.mark.django_db
def test_add_attributes_foreign_key():
    mg = ModelGraph(["testapp"])
    book_model = apps.get_model("testapp", "Book")
    field = book_model._meta.get_field("author")
    result = mg.add_attributes(field, [])
    assert "ForeignKey" in result["type"]


# ---------------------------------------------------------------------------
# process_attributes
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_process_attributes_adds_field():
    mg = ModelGraph(["testapp"])
    author_model = apps.get_model("testapp", "Author")
    field = author_model._meta.get_field("name")
    model = {"fields": [], "relations": []}
    result = mg.process_attributes(field, model, None, [])
    assert len(result["fields"]) == 1


@pytest.mark.django_db
def test_process_attributes_skips_pk():
    mg = ModelGraph(["testapp"])
    author_model = apps.get_model("testapp", "Author")
    pk = author_model._meta.pk
    model = {"fields": [], "relations": []}
    result = mg.process_attributes(pk, model, pk, [])
    assert len(result["fields"]) == 0


# ---------------------------------------------------------------------------
# sort_model_fields
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_sort_model_fields():
    mg = ModelGraph(["testapp"])
    model = {
        "fields": [
            {"primary_key": False, "relation": False, "label": "name"},
            {"primary_key": True, "relation": False, "label": "id"},
        ],
        "relations": [],
    }
    result = mg.sort_model_fields(model)
    assert result["fields"][0]["primary_key"] is True


# ---------------------------------------------------------------------------
# process_local_fields
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_process_local_fields_fk():
    mg = ModelGraph(["testapp"], arrow_shape="crow")
    book_model = apps.get_model("testapp", "Book")
    field = book_model._meta.get_field("author")
    model = {"fields": [], "relations": []}
    result = mg.process_local_fields(field, model, [])
    assert len(result["relations"]) == 1


@pytest.mark.django_db
def test_process_local_fields_non_relation():
    mg = ModelGraph(["testapp"])
    author_model = apps.get_model("testapp", "Author")
    field = author_model._meta.get_field("name")
    model = {"fields": [], "relations": []}
    result = mg.process_local_fields(field, model, [])
    assert len(result["relations"]) == 0


# ---------------------------------------------------------------------------
# process_parent
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_process_parent_with_meta():
    mg = ModelGraph(["testapp"])
    from django.db.models import Model
    author_model = apps.get_model("testapp", "Author")
    model = {"fields": [], "relations": []}
    # Model base has _meta
    result = mg.process_parent(Model, author_model, model)
    assert isinstance(result, dict)


# ---------------------------------------------------------------------------
# process_apps
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_process_apps_populates_graphs():
    mg = ModelGraph(["testapp"])
    mg.process_apps()
    assert len(mg.graphs) > 0
    all_model_names = [m["name"] for g in mg.graphs for m in g["models"]]
    assert "Author" in all_model_names


@pytest.mark.django_db
def test_process_apps_with_include_models():
    mg = ModelGraph(["testapp"], include_models="Author")
    mg.process_apps()
    all_model_names = [m["name"] for g in mg.graphs for m in g["models"]]
    assert "Author" in all_model_names
    assert "Book" not in all_model_names


# ---------------------------------------------------------------------------
# generate_dot
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_generate_dot_returns_string():
    from unittest.mock import MagicMock, patch
    from django.template import Template, Context

    mg = ModelGraph(["testapp"])
    mg.generate_graph_data()
    data = mg.get_graph_data()

    mock_template = MagicMock(spec=Template)
    mock_template.render.return_value = "digraph {}"
    # Ensure the spec check passes: template is a Template instance via spec
    with patch(
        "django_extensions.management.modelviz.loader.get_template",
        return_value=mock_template,
    ):
        result = generate_dot(data, template="some/template.dot")
    assert result == "digraph {}"


@pytest.mark.django_db
def test_generate_dot_invalid_template():
    mg = ModelGraph(["testapp"])
    mg.generate_graph_data()
    data = mg.get_graph_data()
    # Pass a non-string, non-Template object to trigger the exception
    bad_template = object()
    with pytest.raises(Exception, match="Default Django template loader"):
        generate_dot(data, template=bad_template)


# ---------------------------------------------------------------------------
# top-level generate_graph_data
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_top_level_generate_graph_data():
    data = generate_graph_data(["testapp"])
    assert "graphs" in data
    assert "created_at" in data
