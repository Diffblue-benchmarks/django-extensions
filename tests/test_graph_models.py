import json
import os
import tempfile
import pytest
from argparse import ArgumentParser
from collections import OrderedDict
from io import StringIO
from unittest.mock import patch, MagicMock, mock_open

from django.core.management import call_command
from django.core.management.base import CommandError


class TestRetheme:
    def test_retheme_applies_style_to_matching_app(self, tmp_path):
        from django_extensions.management.commands.graph_models import retheme

        style_data = {"myapp": {"color": "red"}}
        style_file = tmp_path / "app-style.json"
        style_file.write_text(json.dumps(style_data))

        graph_data = {
            "graphs": [
                [
                    {
                        "name": "SomeGraph",
                        "app_name": "myapp",
                        "models": [{"name": "MyModel", "style": {}}],
                    }
                ]
            ]
        }

        result = retheme(graph_data, str(style_file))
        assert result["graphs"][0][0]["models"][0]["style"] == {"color": "red"}

    def test_retheme_no_match_leaves_style_unchanged(self, tmp_path):
        from django_extensions.management.commands.graph_models import retheme

        style_data = {"otherapp": {"color": "blue"}}
        style_file = tmp_path / "app-style.json"
        style_file.write_text(json.dumps(style_data))

        graph_data = {
            "graphs": [
                [
                    {
                        "name": "SomeGraph",
                        "app_name": "myapp",
                        "models": [{"name": "MyModel"}],
                    }
                ]
            ]
        }

        result = retheme(graph_data, str(style_file))
        assert "style" not in result["graphs"][0][0]["models"][0]

    def test_retheme_wildcard_pattern_matches(self, tmp_path):
        from django_extensions.management.commands.graph_models import retheme

        style_data = {"my*": {"color": "green"}}
        style_file = tmp_path / "app-style.json"
        style_file.write_text(json.dumps(style_data))

        graph_data = {
            "graphs": [
                [
                    {
                        "name": "SomeGraph",
                        "app_name": "myapp",
                        "models": [{"name": "MyModel"}],
                    }
                ]
            ]
        }

        result = retheme(graph_data, str(style_file))
        assert result["graphs"][0][0]["models"][0]["style"] == {"color": "green"}

    def test_retheme_skips_graph_without_name(self, tmp_path):
        from django_extensions.management.commands.graph_models import retheme

        style_data = {"myapp": {"color": "red"}}
        style_file = tmp_path / "app-style.json"
        style_file.write_text(json.dumps(style_data))

        graph_data = {
            "graphs": [
                [
                    {"app_name": "myapp", "models": [{"name": "NoNameGraph"}]},
                ]
            ]
        }

        result = retheme(graph_data, str(style_file))
        # Should not raise and model should be unchanged
        assert "style" not in result["graphs"][0][0]["models"][0]

    def test_retheme_returns_graph_data(self, tmp_path):
        from django_extensions.management.commands.graph_models import retheme

        style_data = {}
        style_file = tmp_path / "app-style.json"
        style_file.write_text(json.dumps(style_data))

        graph_data = {"graphs": []}
        result = retheme(graph_data, str(style_file))
        assert result is graph_data


class TestCommandInit:
    def test_init_sets_arguments(self):
        from django_extensions.management.commands.graph_models import Command

        cmd = Command()
        assert isinstance(cmd.arguments, dict)
        assert "--app-style" in cmd.arguments
        assert "--pygraphviz" in cmd.arguments
        assert "--pydot" in cmd.arguments

    def test_init_with_graph_models_settings(self, settings):
        settings.GRAPH_MODELS = {"disable_fields": True}

        from django_extensions.management.commands.graph_models import Command

        cmd = Command()
        assert cmd.arguments["--disable-fields -d"]["default"] is True

    def test_init_without_graph_models_settings(self, settings):
        if hasattr(settings, "GRAPH_MODELS"):
            del settings.GRAPH_MODELS

        from django_extensions.management.commands.graph_models import Command

        cmd = Command()
        assert cmd.arguments["--disable-fields -d"]["default"] is False


class TestCommandAddArguments:
    def test_add_arguments_registers_app_label(self):
        from django_extensions.management.commands.graph_models import Command

        cmd = Command()
        parser = ArgumentParser()
        cmd.add_arguments(parser)
        args = parser.parse_args(["auth"])
        assert args.app_label == ["auth"]

    def test_add_arguments_registers_all_applications(self):
        from django_extensions.management.commands.graph_models import Command

        cmd = Command()
        parser = ArgumentParser()
        cmd.add_arguments(parser)
        args = parser.parse_args(["--all-applications"])
        assert args.all_applications is True

    def test_add_arguments_registers_output(self):
        from django_extensions.management.commands.graph_models import Command

        cmd = Command()
        parser = ArgumentParser()
        cmd.add_arguments(parser)
        args = parser.parse_args(["--output", "out.png"])
        assert args.outputfile == "out.png"


class TestCommandHandle:
    def _make_mock_model_graph(self):
        mock_graph_instance = MagicMock()
        mock_graph_instance.get_graph_data.return_value = {"graphs": []}
        return mock_graph_instance

    def test_handle_raises_when_no_args_and_no_all_applications(self, settings):
        if hasattr(settings, "GRAPH_MODELS"):
            del settings.GRAPH_MODELS

        with pytest.raises(CommandError, match="need one or more arguments"):
            call_command("graph_models")

    def test_handle_raises_when_multiple_output_opts(self, settings):
        with pytest.raises(CommandError, match="Only one of"):
            call_command("graph_models", "auth", json=True, dot=True)

    def test_handle_raises_rankdir_unsupported_for_json(self, settings):
        with patch(
            "django_extensions.management.commands.graph_models.ModelGraph"
        ) as mock_mg, patch(
            "django_extensions.management.commands.graph_models.generate_dot"
        ), patch(
            "django_extensions.management.commands.graph_models.loader"
        ):
            mock_mg.return_value = self._make_mock_model_graph()
            with pytest.raises(CommandError, match="--rankdir is not supported"):
                call_command("graph_models", "auth", json=True, rankdir="LR")

    def test_handle_raises_ordering_unsupported_for_json(self, settings):
        with patch(
            "django_extensions.management.commands.graph_models.ModelGraph"
        ) as mock_mg, patch(
            "django_extensions.management.commands.graph_models.generate_dot"
        ), patch(
            "django_extensions.management.commands.graph_models.loader"
        ):
            mock_mg.return_value = self._make_mock_model_graph()
            with pytest.raises(CommandError, match="--ordering is not supported"):
                call_command("graph_models", "auth", json=True, ordering="in")

    def test_handle_raises_pygraphviz_without_outputfile(self, settings):
        with patch(
            "django_extensions.management.commands.graph_models.ModelGraph"
        ) as mock_mg, patch(
            "django_extensions.management.commands.graph_models.generate_dot"
        ), patch(
            "django_extensions.management.commands.graph_models.loader"
        ):
            mock_mg.return_value = self._make_mock_model_graph()
            with pytest.raises(CommandError, match="output file"):
                call_command("graph_models", "auth", pygraphviz=True)

    def test_handle_raises_pydot_without_outputfile(self, settings):
        with patch(
            "django_extensions.management.commands.graph_models.ModelGraph"
        ) as mock_mg, patch(
            "django_extensions.management.commands.graph_models.generate_dot"
        ), patch(
            "django_extensions.management.commands.graph_models.loader"
        ):
            mock_mg.return_value = self._make_mock_model_graph()
            with pytest.raises(CommandError, match="output file"):
                call_command("graph_models", "auth", pydot=True)

    def test_handle_dot_output_to_stdout(self, settings):
        if hasattr(settings, "GRAPH_MODELS"):
            del settings.GRAPH_MODELS
        settings.BASE_DIR = tempfile.mkdtemp()

        with patch(
            "django_extensions.management.commands.graph_models.ModelGraph"
        ) as mock_mg, patch(
            "django_extensions.management.commands.graph_models.generate_dot",
            return_value="digraph {}",
        ), patch(
            "django_extensions.management.commands.graph_models.loader"
        ) as mock_loader:
            mock_mg.return_value = self._make_mock_model_graph()
            mock_loader.get_template.return_value = MagicMock()

            out = StringIO()
            call_command("graph_models", "auth", dot=True, stdout=out)
            assert "digraph" in out.getvalue()

    def test_handle_json_output_to_stdout(self, settings):
        if hasattr(settings, "GRAPH_MODELS"):
            del settings.GRAPH_MODELS

        mock_data = {"graphs": []}
        with patch(
            "django_extensions.management.commands.graph_models.ModelGraph"
        ) as mock_mg:
            mock_graph_instance = MagicMock()
            mock_graph_instance.get_graph_data.return_value = mock_data
            mock_mg.return_value = mock_graph_instance

            out = StringIO()
            call_command("graph_models", "auth", json=True, stdout=out)
            result = json.loads(out.getvalue())
            assert "graphs" in result

    def test_handle_dot_output_to_file(self, settings, tmp_path):
        if hasattr(settings, "GRAPH_MODELS"):
            del settings.GRAPH_MODELS
        settings.BASE_DIR = str(tmp_path)

        output_file = str(tmp_path / "output.dot")
        with patch(
            "django_extensions.management.commands.graph_models.ModelGraph"
        ) as mock_mg, patch(
            "django_extensions.management.commands.graph_models.generate_dot",
            return_value="digraph {}",
        ), patch(
            "django_extensions.management.commands.graph_models.loader"
        ) as mock_loader:
            mock_mg.return_value = self._make_mock_model_graph()
            mock_loader.get_template.return_value = MagicMock()

            call_command("graph_models", "auth", outputfile=output_file)
            assert os.path.exists(output_file)
            with open(output_file) as f:
                assert "digraph" in f.read()

    def test_handle_json_output_to_file(self, settings, tmp_path):
        if hasattr(settings, "GRAPH_MODELS"):
            del settings.GRAPH_MODELS

        output_file = str(tmp_path / "output.json")
        mock_data = {"graphs": []}
        with patch(
            "django_extensions.management.commands.graph_models.ModelGraph"
        ) as mock_mg:
            mock_graph_instance = MagicMock()
            mock_graph_instance.get_graph_data.return_value = mock_data
            mock_mg.return_value = mock_graph_instance

            call_command("graph_models", "auth", outputfile=output_file)
            assert os.path.exists(output_file)
            with open(output_file) as f:
                result = json.load(f)
            assert "graphs" in result

    def test_handle_uses_default_app_labels_from_settings(self, settings):
        settings.GRAPH_MODELS = {"app_labels": ["auth"]}

        mock_data = {"graphs": []}
        with patch(
            "django_extensions.management.commands.graph_models.ModelGraph"
        ) as mock_mg:
            mock_graph_instance = MagicMock()
            mock_graph_instance.get_graph_data.return_value = mock_data
            mock_mg.return_value = mock_graph_instance

            out = StringIO()
            call_command("graph_models", json=True, stdout=out)
            assert mock_mg.called

    def test_handle_app_style_file_not_found_raises_error(self, settings, tmp_path):
        if hasattr(settings, "GRAPH_MODELS"):
            del settings.GRAPH_MODELS
        settings.BASE_DIR = str(tmp_path)

        with patch(
            "django_extensions.management.commands.graph_models.ModelGraph"
        ) as mock_mg, patch(
            "django_extensions.management.commands.graph_models.loader"
        ) as mock_loader:
            mock_mg.return_value = self._make_mock_model_graph()
            mock_loader.get_template.return_value = MagicMock()

            with pytest.raises(CommandError, match="not found"):
                call_command(
                    "graph_models",
                    "auth",
                    dot=True,
                    **{"app-style": "/nonexistent/file.json"},
                )

    def test_handle_applies_app_style_when_file_exists(self, settings, tmp_path):
        if hasattr(settings, "GRAPH_MODELS"):
            del settings.GRAPH_MODELS
        settings.BASE_DIR = str(tmp_path)

        style_file = tmp_path / "app-style.json"
        style_file.write_text(json.dumps({"auth": {"color": "blue"}}))

        with patch(
            "django_extensions.management.commands.graph_models.ModelGraph"
        ) as mock_mg, patch(
            "django_extensions.management.commands.graph_models.generate_dot",
            return_value="digraph {}",
        ), patch(
            "django_extensions.management.commands.graph_models.loader"
        ) as mock_loader, patch(
            "django_extensions.management.commands.graph_models.retheme",
            return_value={"graphs": []},
        ) as mock_retheme:
            mock_mg.return_value = self._make_mock_model_graph()
            mock_loader.get_template.return_value = MagicMock()

            out = StringIO()
            call_command(
                "graph_models",
                "auth",
                dot=True,
                stdout=out,
                **{"app-style": str(style_file)},
            )
            assert mock_retheme.called

    def test_handle_no_library_raises_error_for_image_output(self, settings, tmp_path):
        if hasattr(settings, "GRAPH_MODELS"):
            del settings.GRAPH_MODELS
        settings.BASE_DIR = str(tmp_path)
        output_file = str(tmp_path / "output.png")

        with patch(
            "django_extensions.management.commands.graph_models.ModelGraph"
        ) as mock_mg, patch(
            "django_extensions.management.commands.graph_models.HAS_PYGRAPHVIZ",
            False,
        ), patch(
            "django_extensions.management.commands.graph_models.HAS_PYDOT",
            False,
        ):
            mock_mg.return_value = self._make_mock_model_graph()
            with pytest.raises(CommandError, match="pygraphviz"):
                call_command("graph_models", "auth", outputfile=output_file)


class TestCommandPrintOutput:
    def test_print_output_to_stdout(self):
        from django_extensions.management.commands.graph_models import Command

        cmd = Command()
        out = StringIO()
        cmd.stdout = out
        cmd.print_output("digraph {}")
        assert out.getvalue() == "digraph {}"

    def test_print_output_bytes_to_stdout(self):
        from django_extensions.management.commands.graph_models import Command

        cmd = Command()
        out = StringIO()
        cmd.stdout = out
        cmd.print_output(b"digraph {}")
        assert out.getvalue() == "digraph {}"

    def test_print_output_to_file(self, tmp_path):
        from django_extensions.management.commands.graph_models import Command

        cmd = Command()
        output_file = str(tmp_path / "out.dot")
        cmd.print_output("digraph {}", output_file)
        with open(output_file) as f:
            assert f.read() == "digraph {}"


class TestCommandRenderOutputJson:
    def test_render_output_json_to_stdout(self):
        from django_extensions.management.commands.graph_models import Command

        cmd = Command()
        out = StringIO()
        cmd.stdout = out
        graph_data = {"graphs": []}
        cmd.render_output_json(graph_data)
        result = json.loads(out.getvalue())
        assert result == graph_data

    def test_render_output_json_to_file(self, tmp_path):
        from django_extensions.management.commands.graph_models import Command

        cmd = Command()
        output_file = str(tmp_path / "out.json")
        graph_data = {"graphs": [], "key": "value"}
        cmd.render_output_json(graph_data, output_file)
        with open(output_file) as f:
            result = json.load(f)
        assert result == graph_data


class TestCommandRenderOutputPygraphviz:
    def test_render_output_pygraphviz_raises_when_not_installed(self):
        from django_extensions.management.commands.graph_models import Command

        cmd = Command()
        with patch(
            "django_extensions.management.commands.graph_models.HAS_PYGRAPHVIZ",
            False,
        ):
            with pytest.raises(CommandError, match="pygraphviz"):
                cmd.render_output_pygraphviz("digraph {}", layout="dot", outputfile="out.png")

    def test_render_output_pygraphviz_calls_draw(self, tmp_path):
        from django_extensions.management.commands.graph_models import Command

        cmd = Command()
        output_file = str(tmp_path / "out.png")
        mock_pygraphviz = MagicMock()
        mock_pygraphviz.__version__ = "1.0"
        mock_agraph = MagicMock()
        mock_pygraphviz.AGraph.return_value = mock_agraph

        with patch(
            "django_extensions.management.commands.graph_models.HAS_PYGRAPHVIZ",
            True,
        ), patch(
            "django_extensions.management.commands.graph_models.pygraphviz",
            mock_pygraphviz,
            create=True,
        ):
            cmd.render_output_pygraphviz(
                "digraph {}", layout="dot", outputfile=output_file
            )
            mock_agraph.layout.assert_called_once_with(prog="dot")
            mock_agraph.draw.assert_called_once_with(output_file)

    def test_render_output_pygraphviz_old_version_uses_tmpfile(self, tmp_path):
        from django_extensions.management.commands.graph_models import Command

        cmd = Command()
        output_file = str(tmp_path / "out.png")
        mock_pygraphviz = MagicMock()
        mock_pygraphviz.__version__ = "0.35"
        mock_agraph = MagicMock()
        mock_pygraphviz.AGraph.return_value = mock_agraph

        mock_tmpfile = MagicMock()
        mock_tmpfile.name = "/tmp/fakefile"

        with patch(
            "django_extensions.management.commands.graph_models.HAS_PYGRAPHVIZ",
            True,
        ), patch(
            "django_extensions.management.commands.graph_models.pygraphviz",
            mock_pygraphviz,
            create=True,
        ), patch(
            "django_extensions.management.commands.graph_models.tempfile.NamedTemporaryFile",
            return_value=mock_tmpfile,
        ):
            cmd.render_output_pygraphviz(
                b"digraph {}", layout="dot", outputfile=output_file
            )
            mock_tmpfile.write.assert_called_once_with(b"digraph {}")
            mock_tmpfile.seek.assert_called_once_with(0)
            mock_pygraphviz.AGraph.assert_called_once_with("/tmp/fakefile")
            mock_agraph.layout.assert_called_once_with(prog="dot")
            mock_agraph.draw.assert_called_once_with(output_file)

    def test_render_output_pygraphviz_invalid_version_string_passes(self, tmp_path):
        from django_extensions.management.commands.graph_models import Command

        cmd = Command()
        output_file = str(tmp_path / "out.png")
        mock_pygraphviz = MagicMock()
        mock_pygraphviz.__version__ = "1.x.y"
        mock_agraph = MagicMock()
        mock_pygraphviz.AGraph.return_value = mock_agraph

        with patch(
            "django_extensions.management.commands.graph_models.HAS_PYGRAPHVIZ",
            True,
        ), patch(
            "django_extensions.management.commands.graph_models.pygraphviz",
            mock_pygraphviz,
            create=True,
        ):
            cmd.render_output_pygraphviz(
                "digraph {}", layout="dot", outputfile=output_file
            )
            mock_pygraphviz.AGraph.assert_called_once_with("digraph {}")
            mock_agraph.layout.assert_called_once_with(prog="dot")
            mock_agraph.draw.assert_called_once_with(output_file)


class TestCommandRenderOutputPydot:
    def test_render_output_pydot_raises_when_not_installed(self):
        from django_extensions.management.commands.graph_models import Command

        cmd = Command()
        with patch(
            "django_extensions.management.commands.graph_models.HAS_PYDOT",
            False,
        ):
            with pytest.raises(CommandError, match="pydot"):
                cmd.render_output_pydot("digraph {}", outputfile="out.png")

    def test_render_output_pydot_raises_when_graph_from_dot_returns_empty(self, tmp_path):
        from django_extensions.management.commands.graph_models import Command

        cmd = Command()
        output_file = str(tmp_path / "out.png")
        mock_pydot = MagicMock()
        mock_pydot.graph_from_dot_data.return_value = None

        with patch(
            "django_extensions.management.commands.graph_models.HAS_PYDOT",
            True,
        ), patch(
            "django_extensions.management.commands.graph_models.pydot",
            mock_pydot,
            create=True,
        ):
            with pytest.raises(CommandError, match="pydot returned an error"):
                cmd.render_output_pydot("digraph {}", outputfile=output_file)

    def test_render_output_pydot_calls_write(self, tmp_path):
        from django_extensions.management.commands.graph_models import Command

        cmd = Command()
        output_file = str(tmp_path / "out.png")
        mock_pydot = MagicMock()
        mock_graph = MagicMock()
        mock_pydot.graph_from_dot_data.return_value = [mock_graph]

        with patch(
            "django_extensions.management.commands.graph_models.HAS_PYDOT",
            True,
        ), patch(
            "django_extensions.management.commands.graph_models.pydot",
            mock_pydot,
            create=True,
        ):
            cmd.render_output_pydot("digraph {}", outputfile=output_file)
            mock_graph.write.assert_called_once_with(output_file, format="png")

    def test_render_output_pydot_multiple_graphs_uses_first(self, tmp_path):
        from django_extensions.management.commands.graph_models import Command

        cmd = Command()
        output_file = str(tmp_path / "out.png")
        mock_pydot = MagicMock()
        mock_graph1 = MagicMock()
        mock_graph2 = MagicMock()
        mock_pydot.graph_from_dot_data.return_value = [mock_graph1, mock_graph2]

        with patch(
            "django_extensions.management.commands.graph_models.HAS_PYDOT",
            True,
        ), patch(
            "django_extensions.management.commands.graph_models.pydot",
            mock_pydot,
            create=True,
        ):
            cmd.render_output_pydot("digraph {}", outputfile=output_file)
            mock_graph1.write.assert_called_once()
            mock_graph2.write.assert_not_called()

    def test_render_output_pydot_unknown_ext_uses_raw_format(self, tmp_path):
        from django_extensions.management.commands.graph_models import Command

        cmd = Command()
        output_file = str(tmp_path / "out.xyz")
        mock_pydot = MagicMock()
        mock_graph = MagicMock()
        mock_pydot.graph_from_dot_data.return_value = [mock_graph]

        with patch(
            "django_extensions.management.commands.graph_models.HAS_PYDOT",
            True,
        ), patch(
            "django_extensions.management.commands.graph_models.pydot",
            mock_pydot,
            create=True,
        ):
            cmd.render_output_pydot("digraph {}", outputfile=output_file)
            mock_graph.write.assert_called_once_with(output_file, format="raw")


class TestCommandHandleUncoveredBranches:
    """Tests targeting uncovered lines in Command.handle."""

    def _make_mock_model_graph(self):
        mock_graph_instance = MagicMock()
        mock_graph_instance.get_graph_data.return_value = {"graphs": []}
        return mock_graph_instance

    def test_handle_default_dot_output_no_outputfile_no_format(self, settings):
        """Line 317: default to dot when no outputfile and no explicit format option."""
        if hasattr(settings, "GRAPH_MODELS"):
            del settings.GRAPH_MODELS
        settings.BASE_DIR = tempfile.mkdtemp()

        with patch(
            "django_extensions.management.commands.graph_models.ModelGraph"
        ) as mock_mg, patch(
            "django_extensions.management.commands.graph_models.generate_dot",
            return_value="digraph {}",
        ), patch(
            "django_extensions.management.commands.graph_models.loader"
        ) as mock_loader:
            mock_mg.return_value = self._make_mock_model_graph()
            mock_loader.get_template.return_value = MagicMock()

            out = StringIO()
            call_command("graph_models", "auth", stdout=out)
            assert "digraph" in out.getvalue()

    def test_handle_pygraphviz_selected_for_image_outputfile(self, settings, tmp_path):
        """Line 323: output set to pygraphviz when outputfile has image ext and HAS_PYGRAPHVIZ."""
        if hasattr(settings, "GRAPH_MODELS"):
            del settings.GRAPH_MODELS
        settings.BASE_DIR = str(tmp_path)
        output_file = str(tmp_path / "out.png")

        with patch(
            "django_extensions.management.commands.graph_models.ModelGraph"
        ) as mock_mg, patch(
            "django_extensions.management.commands.graph_models.generate_dot",
            return_value="digraph {}",
        ), patch(
            "django_extensions.management.commands.graph_models.loader"
        ) as mock_loader, patch(
            "django_extensions.management.commands.graph_models.HAS_PYGRAPHVIZ",
            True,
        ), patch(
            "django_extensions.management.commands.graph_models.Command.render_output_pygraphviz",
            return_value=None,
        ) as mock_render:
            mock_mg.return_value = self._make_mock_model_graph()
            mock_loader.get_template.return_value = MagicMock()

            call_command("graph_models", "auth", outputfile=output_file)
            assert mock_render.called

    def test_handle_pydot_selected_when_no_pygraphviz(self, settings, tmp_path):
        """Line 325: output set to pydot when outputfile has image ext, no pygraphviz, but pydot."""
        if hasattr(settings, "GRAPH_MODELS"):
            del settings.GRAPH_MODELS
        settings.BASE_DIR = str(tmp_path)
        output_file = str(tmp_path / "out.png")

        with patch(
            "django_extensions.management.commands.graph_models.ModelGraph"
        ) as mock_mg, patch(
            "django_extensions.management.commands.graph_models.generate_dot",
            return_value="digraph {}",
        ), patch(
            "django_extensions.management.commands.graph_models.loader"
        ) as mock_loader, patch(
            "django_extensions.management.commands.graph_models.HAS_PYGRAPHVIZ",
            False,
        ), patch(
            "django_extensions.management.commands.graph_models.HAS_PYDOT",
            True,
        ), patch(
            "django_extensions.management.commands.graph_models.Command.render_output_pydot",
            return_value=None,
        ) as mock_render:
            mock_mg.return_value = self._make_mock_model_graph()
            mock_loader.get_template.return_value = MagicMock()

            call_command("graph_models", "auth", outputfile=output_file)
            assert mock_render.called

    def test_handle_default_app_style_applied_when_file_exists(self, settings, tmp_path):
        """Line 381: default .app-style.json from BASE_DIR is applied when it exists."""
        if hasattr(settings, "GRAPH_MODELS"):
            del settings.GRAPH_MODELS
        settings.BASE_DIR = str(tmp_path)

        default_style = tmp_path / ".app-style.json"
        default_style.write_text(json.dumps({"auth": {"color": "green"}}))

        with patch(
            "django_extensions.management.commands.graph_models.ModelGraph"
        ) as mock_mg, patch(
            "django_extensions.management.commands.graph_models.generate_dot",
            return_value="digraph {}",
        ), patch(
            "django_extensions.management.commands.graph_models.loader"
        ) as mock_loader, patch(
            "django_extensions.management.commands.graph_models.retheme",
            return_value={"graphs": []},
        ) as mock_retheme:
            mock_mg.return_value = self._make_mock_model_graph()
            mock_loader.get_template.return_value = MagicMock()

            out = StringIO()
            call_command("graph_models", "auth", dot=True, stdout=out)
            assert mock_retheme.called
            call_args = mock_retheme.call_args
            assert str(default_style) in str(call_args)

    def test_handle_calls_render_output_pygraphviz(self, settings, tmp_path):
        """Line 389: render_output_pygraphviz is called when output == 'pygraphviz'."""
        if hasattr(settings, "GRAPH_MODELS"):
            del settings.GRAPH_MODELS
        settings.BASE_DIR = str(tmp_path)
        output_file = str(tmp_path / "out.png")

        with patch(
            "django_extensions.management.commands.graph_models.ModelGraph"
        ) as mock_mg, patch(
            "django_extensions.management.commands.graph_models.generate_dot",
            return_value="digraph {}",
        ), patch(
            "django_extensions.management.commands.graph_models.loader"
        ) as mock_loader, patch(
            "django_extensions.management.commands.graph_models.Command.render_output_pygraphviz",
            return_value=None,
        ) as mock_render:
            mock_mg.return_value = self._make_mock_model_graph()
            mock_loader.get_template.return_value = MagicMock()

            call_command("graph_models", "auth", pygraphviz=True, outputfile=output_file)
            assert mock_render.called

    def test_handle_calls_render_output_pydot(self, settings, tmp_path):
        """Line 391: render_output_pydot is called when output == 'pydot'."""
        if hasattr(settings, "GRAPH_MODELS"):
            del settings.GRAPH_MODELS
        settings.BASE_DIR = str(tmp_path)
        output_file = str(tmp_path / "out.png")

        with patch(
            "django_extensions.management.commands.graph_models.ModelGraph"
        ) as mock_mg, patch(
            "django_extensions.management.commands.graph_models.generate_dot",
            return_value="digraph {}",
        ), patch(
            "django_extensions.management.commands.graph_models.loader"
        ) as mock_loader, patch(
            "django_extensions.management.commands.graph_models.Command.render_output_pydot",
            return_value=None,
        ) as mock_render:
            mock_mg.return_value = self._make_mock_model_graph()
            mock_loader.get_template.return_value = MagicMock()

            call_command("graph_models", "auth", pydot=True, outputfile=output_file)
            assert mock_render.called
