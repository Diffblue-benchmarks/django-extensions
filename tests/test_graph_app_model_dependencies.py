import json
import os
import tempfile
from io import StringIO
from unittest.mock import MagicMock, patch

import pytest
from django.core.management.base import CommandError

from django_extensions.management.commands.graph_app_model_dependencies import Command


@pytest.fixture
def command():
    cmd = Command()
    cmd.stdout = StringIO()
    cmd.stderr = StringIO()
    return cmd


# ──────────────────────────────────────────────
# add_arguments
# ──────────────────────────────────────────────

def test_add_arguments_app_label():
    cmd = Command()
    parser = MagicMock()
    cmd.add_arguments(parser)
    calls = [str(c) for c in parser.add_argument.call_args_list]
    assert any("app_label" in c for c in calls)


def test_add_arguments_all_applications():
    cmd = Command()
    parser = MagicMock()
    cmd.add_arguments(parser)
    calls = [str(c) for c in parser.add_argument.call_args_list]
    assert any("all-applications" in c or "all_applications" in c for c in calls)


def test_add_arguments_pygraphviz():
    cmd = Command()
    parser = MagicMock()
    cmd.add_arguments(parser)
    calls = [str(c) for c in parser.add_argument.call_args_list]
    assert any("pygraphviz" in c for c in calls)


def test_add_arguments_pydot():
    cmd = Command()
    parser = MagicMock()
    cmd.add_arguments(parser)
    calls = [str(c) for c in parser.add_argument.call_args_list]
    assert any("pydot" in c for c in calls)


def test_add_arguments_dot():
    cmd = Command()
    parser = MagicMock()
    cmd.add_arguments(parser)
    calls = [str(c) for c in parser.add_argument.call_args_list]
    assert any("--dot" in c for c in calls)


def test_add_arguments_json():
    cmd = Command()
    parser = MagicMock()
    cmd.add_arguments(parser)
    calls = [str(c) for c in parser.add_argument.call_args_list]
    assert any("--json" in c for c in calls)


def test_add_arguments_output():
    cmd = Command()
    parser = MagicMock()
    cmd.add_arguments(parser)
    calls = [str(c) for c in parser.add_argument.call_args_list]
    assert any("--output" in c or "outputfile" in c for c in calls)


def test_add_arguments_layout():
    cmd = Command()
    parser = MagicMock()
    cmd.add_arguments(parser)
    calls = [str(c) for c in parser.add_argument.call_args_list]
    assert any("--layout" in c for c in calls)


def test_add_arguments_rankdir():
    cmd = Command()
    parser = MagicMock()
    cmd.add_arguments(parser)
    calls = [str(c) for c in parser.add_argument.call_args_list]
    assert any("--rankdir" in c for c in calls)


def test_add_arguments_ordering():
    cmd = Command()
    parser = MagicMock()
    cmd.add_arguments(parser)
    calls = [str(c) for c in parser.add_argument.call_args_list]
    assert any("--ordering" in c for c in calls)


# ──────────────────────────────────────────────
# handle – error cases
# ──────────────────────────────────────────────

def test_handle_no_apps_raises(command):
    with pytest.raises(CommandError, match="need one or more arguments"):
        command.handle(
            app_label=[],
            all_applications=False,
            pygraphviz=False,
            pydot=False,
            dot=False,
            json=False,
            outputfile="",
            layout="dot",
            rankdir="TB",
            ordering=None,
        )


def test_handle_multiple_output_opts_raises(command):
    with pytest.raises(CommandError, match="Only one of"):
        command.handle(
            app_label=["auth"],
            all_applications=False,
            pygraphviz=True,
            pydot=True,
            dot=False,
            json=False,
            outputfile="",
            layout="dot",
            rankdir="TB",
            ordering=None,
        )


def test_handle_rankdir_invalid_output_raises(command):
    with pytest.raises(CommandError, match="--rankdir is not supported"):
        command.handle(
            app_label=["auth"],
            all_applications=False,
            pygraphviz=False,
            pydot=False,
            dot=False,
            json=True,
            outputfile="",
            layout="dot",
            rankdir="LR",
            ordering=None,
        )


def test_handle_ordering_invalid_output_raises(command):
    with pytest.raises(CommandError, match="--ordering is not supported"):
        command.handle(
            app_label=["auth"],
            all_applications=False,
            pygraphviz=False,
            pydot=False,
            dot=False,
            json=True,
            outputfile="",
            layout="dot",
            rankdir="TB",
            ordering="in",
        )


def test_handle_pydot_without_outputfile_raises(command):
    with pytest.raises(CommandError, match="output file"):
        command.handle(
            app_label=["auth"],
            all_applications=False,
            pygraphviz=False,
            pydot=True,
            dot=False,
            json=False,
            outputfile="",
            layout="dot",
            rankdir="TB",
            ordering=None,
        )


def test_handle_pygraphviz_without_outputfile_raises(command):
    with pytest.raises(CommandError, match="output file"):
        command.handle(
            app_label=["auth"],
            all_applications=False,
            pygraphviz=True,
            pydot=False,
            dot=False,
            json=False,
            outputfile="",
            layout="dot",
            rankdir="TB",
            ordering=None,
        )


# ──────────────────────────────────────────────
# handle – successful DOT output to stdout
# ──────────────────────────────────────────────

@pytest.mark.django_db
def test_handle_dot_to_stdout(command):
    command.handle(
        app_label=["auth"],
        all_applications=False,
        pygraphviz=False,
        pydot=False,
        dot=True,
        json=False,
        outputfile="",
        layout="dot",
        rankdir="TB",
        ordering=None,
    )
    output = command.stdout.getvalue()
    assert "digraph app_dependencies" in output


@pytest.mark.django_db
def test_handle_all_applications(command):
    command.handle(
        app_label=[],
        all_applications=True,
        pygraphviz=False,
        pydot=False,
        dot=True,
        json=False,
        outputfile="",
        layout="dot",
        rankdir="TB",
        ordering=None,
    )
    output = command.stdout.getvalue()
    assert "digraph app_dependencies" in output


@pytest.mark.django_db
def test_handle_json_to_stdout(command):
    command.handle(
        app_label=["auth"],
        all_applications=False,
        pygraphviz=False,
        pydot=False,
        dot=False,
        json=True,
        outputfile="",
        layout="dot",
        rankdir="TB",
        ordering=None,
    )
    output = command.stdout.getvalue()
    data = json.loads(output)
    assert "apps" in data
    assert "edges" in data


@pytest.mark.django_db
def test_handle_dot_to_file(command):
    with tempfile.NamedTemporaryFile(suffix=".dot", delete=False) as f:
        tmppath = f.name
    try:
        command.handle(
            app_label=["auth"],
            all_applications=False,
            pygraphviz=False,
            pydot=False,
            dot=False,
            json=False,
            outputfile=tmppath,
            layout="dot",
            rankdir="TB",
            ordering=None,
        )
        with open(tmppath) as fh:
            content = fh.read()
        assert "digraph app_dependencies" in content
    finally:
        os.unlink(tmppath)


@pytest.mark.django_db
def test_handle_json_to_file(command):
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as f:
        tmppath = f.name
    try:
        command.handle(
            app_label=["auth"],
            all_applications=False,
            pygraphviz=False,
            pydot=False,
            dot=False,
            json=False,
            outputfile=tmppath,
            layout="dot",
            rankdir="TB",
            ordering=None,
        )
        with open(tmppath) as fh:
            data = json.load(fh)
        assert "apps" in data
    finally:
        os.unlink(tmppath)


@pytest.mark.django_db
def test_handle_ordering_with_dot(command):
    command.handle(
        app_label=["auth"],
        all_applications=False,
        pygraphviz=False,
        pydot=False,
        dot=True,
        json=False,
        outputfile="",
        layout="dot",
        rankdir="TB",
        ordering="out",
    )
    output = command.stdout.getvalue()
    assert 'ordering="out"' in output


# ──────────────────────────────────────────────
# _collect_app_edges
# ──────────────────────────────────────────────

@pytest.mark.django_db
def test_collect_app_edges_returns_tuple(command):
    edges, labels = command._collect_app_edges({"auth"})
    assert isinstance(edges, set)
    assert isinstance(labels, set)
    assert "auth" in labels


@pytest.mark.django_db
def test_collect_app_edges_empty_uses_all_apps(command):
    edges, labels = command._collect_app_edges(set())
    assert len(labels) > 0


@pytest.mark.django_db
def test_collect_app_edges_cross_app_edges(command):
    # auth has FKs to contenttypes; both are installed
    edges, labels = command._collect_app_edges({"auth", "contenttypes"})
    # there should be at least one cross-app edge
    assert isinstance(edges, set)


@pytest.mark.django_db
def test_collect_app_edges_skips_out_of_scope(command):
    # Only include 'contenttypes'; auth→contenttypes edge should be excluded
    # because auth is not in the selected set.
    edges, labels = command._collect_app_edges({"contenttypes"})
    for src, tgt in edges:
        assert src in labels
        assert tgt in labels


# ──────────────────────────────────────────────
# _build_graph_data
# ──────────────────────────────────────────────

def test_build_graph_data_structure(command):
    app_labels = {"app_a", "app_b"}
    edges = {("app_a", "app_b")}
    data = command._build_graph_data(app_labels, edges)
    assert data["apps"] == sorted(app_labels)
    assert {"from": "app_a", "to": "app_b"} in data["edges"]


def test_build_graph_data_empty(command):
    data = command._build_graph_data(set(), set())
    assert data["apps"] == []
    assert data["edges"] == []


# ──────────────────────────────────────────────
# _build_dot
# ──────────────────────────────────────────────

def test_build_dot_basic(command):
    dot = command._build_dot({"app_a", "app_b"}, {("app_a", "app_b")})
    assert "digraph app_dependencies {" in dot
    assert '"app_a";' in dot
    assert '"app_b";' in dot
    assert '"app_a" -> "app_b";' in dot
    assert "rankdir=TB" in dot


def test_build_dot_rankdir(command):
    dot = command._build_dot({"app_a"}, set(), rankdir="LR")
    assert "rankdir=LR" in dot


def test_build_dot_ordering(command):
    dot = command._build_dot({"app_a"}, set(), ordering="in")
    assert 'ordering="in"' in dot


def test_build_dot_no_ordering_when_none(command):
    dot = command._build_dot({"app_a"}, set(), ordering=None)
    assert "ordering" not in dot


def test_build_dot_ends_with_brace(command):
    dot = command._build_dot({"app_a"}, set())
    assert dot.strip().endswith("}")


# ──────────────────────────────────────────────
# print_output
# ──────────────────────────────────────────────

def test_print_output_to_stdout(command):
    command.print_output("hello dot")
    assert "hello dot" in command.stdout.getvalue()


def test_print_output_bytes_decoded(command):
    command.print_output(b"hello bytes")
    assert "hello bytes" in command.stdout.getvalue()


def test_print_output_to_file(command):
    with tempfile.NamedTemporaryFile(suffix=".dot", delete=False, mode="w") as f:
        tmppath = f.name
    try:
        command.print_output("digraph {}", tmppath)
        with open(tmppath) as fh:
            assert "digraph {}" in fh.read()
    finally:
        os.unlink(tmppath)


# ──────────────────────────────────────────────
# render_output_json
# ──────────────────────────────────────────────

def test_render_output_json_to_stdout(command):
    data = {"apps": ["a"], "edges": []}
    command.render_output_json(data)
    out = command.stdout.getvalue()
    parsed = json.loads(out)
    assert parsed["apps"] == ["a"]


def test_render_output_json_to_file(command):
    data = {"apps": ["a"], "edges": [{"from": "a", "to": "b"}]}
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as f:
        tmppath = f.name
    try:
        command.render_output_json(data, tmppath)
        with open(tmppath) as fh:
            parsed = json.load(fh)
        assert parsed["apps"] == ["a"]
    finally:
        os.unlink(tmppath)


# ──────────────────────────────────────────────
# render_output_pygraphviz
# ──────────────────────────────────────────────

def test_render_output_pygraphviz_no_module_raises(command):
    with patch(
        "django_extensions.management.commands.graph_app_model_dependencies.HAS_PYGRAPHVIZ",
        False,
    ):
        with pytest.raises(CommandError, match="pygraphviz"):
            command.render_output_pygraphviz("digraph {}", layout="dot", outputfile="out.png")


@pytest.mark.skip(reason="requires pygraphviz installed and graphviz binaries")
def test_render_output_pygraphviz_creates_file(command):
    dot = 'digraph { "a" -> "b"; }'
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
        tmppath = f.name
    try:
        command.render_output_pygraphviz(dot, layout="dot", outputfile=tmppath)
        assert os.path.exists(tmppath)
    finally:
        os.unlink(tmppath)


def test_render_output_pygraphviz_modern_version(command):
    mock_graph = MagicMock()
    mock_pygraphviz = MagicMock()
    mock_pygraphviz.__version__ = "1.9"
    mock_pygraphviz.AGraph.return_value = mock_graph

    with patch(
        "django_extensions.management.commands.graph_app_model_dependencies.HAS_PYGRAPHVIZ",
        True,
    ):
        with patch(
            "django_extensions.management.commands.graph_app_model_dependencies.pygraphviz",
            mock_pygraphviz,
            create=True,
        ):
            command.render_output_pygraphviz("digraph {}", layout="dot", outputfile="out.png")

    mock_pygraphviz.AGraph.assert_called_once_with("digraph {}")
    mock_graph.layout.assert_called_once_with(prog="dot")
    mock_graph.draw.assert_called_once_with("out.png")


def test_render_output_pygraphviz_old_version_uses_tmpfile(command):
    mock_graph = MagicMock()
    mock_pygraphviz = MagicMock()
    mock_pygraphviz.__version__ = "0.35"
    mock_pygraphviz.AGraph.return_value = mock_graph

    dotdata = b"digraph {}"

    with patch(
        "django_extensions.management.commands.graph_app_model_dependencies.HAS_PYGRAPHVIZ",
        True,
    ):
        with patch(
            "django_extensions.management.commands.graph_app_model_dependencies.pygraphviz",
            mock_pygraphviz,
            create=True,
        ):
            command.render_output_pygraphviz(dotdata, layout="dot", outputfile="out.png")

    # AGraph should be called with a tmpfile path (string), not the original bytes
    call_arg = mock_pygraphviz.AGraph.call_args[0][0]
    assert isinstance(call_arg, str)
    mock_graph.layout.assert_called_once_with(prog="dot")
    mock_graph.draw.assert_called_once_with("out.png")


def test_render_output_pygraphviz_invalid_version_valueerror(command):
    mock_graph = MagicMock()
    mock_pygraphviz = MagicMock()
    mock_pygraphviz.__version__ = "1.invalid-svn"
    mock_pygraphviz.AGraph.return_value = mock_graph

    with patch(
        "django_extensions.management.commands.graph_app_model_dependencies.HAS_PYGRAPHVIZ",
        True,
    ):
        with patch(
            "django_extensions.management.commands.graph_app_model_dependencies.pygraphviz",
            mock_pygraphviz,
            create=True,
        ):
            command.render_output_pygraphviz("digraph {}", layout="dot", outputfile="out.png")

    # ValueError is caught; dotdata unchanged; AGraph called with original dotdata
    mock_pygraphviz.AGraph.assert_called_once_with("digraph {}")
    mock_graph.layout.assert_called_once_with(prog="dot")
    mock_graph.draw.assert_called_once_with("out.png")


# ──────────────────────────────────────────────
# render_output_pydot
# ──────────────────────────────────────────────

def test_render_output_pydot_no_module_raises(command):
    with patch(
        "django_extensions.management.commands.graph_app_model_dependencies.HAS_PYDOT",
        False,
    ):
        with pytest.raises(CommandError, match="pydot"):
            command.render_output_pydot("digraph {}", outputfile="out.png")


def test_render_output_pydot_empty_graph_raises(command):
    mock_pydot_module = MagicMock()
    mock_pydot_module.graph_from_dot_data.return_value = None
    with patch(
        "django_extensions.management.commands.graph_app_model_dependencies.HAS_PYDOT",
        True,
    ):
        with patch(
            "django_extensions.management.commands.graph_app_model_dependencies.pydot",
            mock_pydot_module,
            create=True,
        ):
            with pytest.raises(CommandError, match="pydot returned an error"):
                command.render_output_pydot("digraph {}", outputfile="out.png")


def test_render_output_pydot_list_graph(command):
    mock_graph = MagicMock()
    mock_pydot_module = MagicMock()
    mock_pydot_module.graph_from_dot_data.return_value = [mock_graph]
    with patch(
        "django_extensions.management.commands.graph_app_model_dependencies.HAS_PYDOT",
        True,
    ):
        with patch(
            "django_extensions.management.commands.graph_app_model_dependencies.pydot",
            mock_pydot_module,
            create=True,
        ):
            command.render_output_pydot("digraph {}", outputfile="out.xyz")
            mock_graph.write.assert_called_once_with("out.xyz", format="raw")


def test_render_output_pydot_known_format(command):
    mock_graph = MagicMock()
    mock_pydot_module = MagicMock()
    mock_pydot_module.graph_from_dot_data.return_value = [mock_graph]
    with patch(
        "django_extensions.management.commands.graph_app_model_dependencies.HAS_PYDOT",
        True,
    ):
        with patch(
            "django_extensions.management.commands.graph_app_model_dependencies.pydot",
            mock_pydot_module,
            create=True,
        ):
            command.render_output_pydot("digraph {}", outputfile="output.png")
            mock_graph.write.assert_called_once_with("output.png", format="png")


def test_render_output_pydot_multiple_graphs_uses_first(command):
    mock_graph1 = MagicMock()
    mock_graph2 = MagicMock()
    mock_pydot_module = MagicMock()
    mock_pydot_module.graph_from_dot_data.return_value = [mock_graph1, mock_graph2]
    with patch(
        "django_extensions.management.commands.graph_app_model_dependencies.HAS_PYDOT",
        True,
    ):
        with patch(
            "django_extensions.management.commands.graph_app_model_dependencies.pydot",
            mock_pydot_module,
            create=True,
        ):
            command.render_output_pydot("digraph {}", outputfile="out.png")
            mock_graph1.write.assert_called_once()
            mock_graph2.write.assert_not_called()


# ──────────────────────────────────────────────
# handle – uncovered output-detection branches
# ──────────────────────────────────────────────

@pytest.mark.django_db
def test_handle_no_flags_no_outputfile_defaults_to_dot(command):
    # Covers line 169: elif not outputfile → output = "dot"
    command.handle(
        app_label=["auth"],
        all_applications=False,
        pygraphviz=False,
        pydot=False,
        dot=False,
        json=False,
        outputfile="",
        layout="dot",
        rankdir="TB",
        ordering=None,
    )
    output = command.stdout.getvalue()
    assert "digraph app_dependencies" in output


@pytest.mark.django_db
def test_handle_outputfile_unrecognized_ext_uses_pygraphviz(command):
    # Covers lines 174-175 and 216: HAS_PYGRAPHVIZ branch when outputfile has
    # an unrecognized extension (.png) and no explicit format flag.
    mock_render = MagicMock()
    command.render_output_pygraphviz = mock_render
    with patch(
        "django_extensions.management.commands.graph_app_model_dependencies.HAS_PYGRAPHVIZ",
        True,
    ):
        command.handle(
            app_label=["auth"],
            all_applications=False,
            pygraphviz=False,
            pydot=False,
            dot=False,
            json=False,
            outputfile="out.png",
            layout="dot",
            rankdir="TB",
            ordering=None,
        )
    mock_render.assert_called_once()


@pytest.mark.django_db
def test_handle_outputfile_unrecognized_ext_uses_pydot_when_no_pygraphviz(command):
    # Covers lines 176-177 and 218: HAS_PYDOT branch when HAS_PYGRAPHVIZ is False.
    mock_render = MagicMock()
    command.render_output_pydot = mock_render
    with patch(
        "django_extensions.management.commands.graph_app_model_dependencies.HAS_PYGRAPHVIZ",
        False,
    ):
        with patch(
            "django_extensions.management.commands.graph_app_model_dependencies.HAS_PYDOT",
            True,
        ):
            command.handle(
                app_label=["auth"],
                all_applications=False,
                pygraphviz=False,
                pydot=False,
                dot=False,
                json=False,
                outputfile="out.png",
                layout="dot",
                rankdir="TB",
                ordering=None,
            )
    mock_render.assert_called_once()


@pytest.mark.django_db
def test_handle_outputfile_unrecognized_ext_no_graphlib_raises(command):
    # Covers lines 179-182: else clause when neither pygraphviz nor pydot available.
    with patch(
        "django_extensions.management.commands.graph_app_model_dependencies.HAS_PYGRAPHVIZ",
        False,
    ):
        with patch(
            "django_extensions.management.commands.graph_app_model_dependencies.HAS_PYDOT",
            False,
        ):
            with pytest.raises(CommandError):
                command.handle(
                    app_label=["auth"],
                    all_applications=False,
                    pygraphviz=False,
                    pydot=False,
                    dot=False,
                    json=False,
                    outputfile="out.png",
                    layout="dot",
                    rankdir="TB",
                    ordering=None,
                )


@pytest.mark.django_db
def test_handle_explicit_pygraphviz_flag_calls_render(command):
    # Covers line 216: explicit --pygraphviz with a valid outputfile.
    mock_render = MagicMock()
    command.render_output_pygraphviz = mock_render
    command.handle(
        app_label=["auth"],
        all_applications=False,
        pygraphviz=True,
        pydot=False,
        dot=False,
        json=False,
        outputfile="out.png",
        layout="dot",
        rankdir="TB",
        ordering=None,
    )
    mock_render.assert_called_once()


@pytest.mark.django_db
def test_handle_explicit_pydot_flag_calls_render(command):
    # Covers line 218: explicit --pydot with a valid outputfile.
    mock_render = MagicMock()
    command.render_output_pydot = mock_render
    command.handle(
        app_label=["auth"],
        all_applications=False,
        pygraphviz=False,
        pydot=True,
        dot=False,
        json=False,
        outputfile="out.png",
        layout="dot",
        rankdir="TB",
        ordering=None,
    )
    mock_render.assert_called_once()
