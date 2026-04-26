"""
Tests for django_extensions.management.utils module.
"""
import logging
import os
import sys
import tempfile
import pytest
from io import StringIO
from unittest.mock import MagicMock, patch

from django_extensions.management.utils import (
    _make_writeable,
    has_ipdb,
    RedirectHandler,
    setup_logger,
    signalcommand,
)


class TestMakeWriteable:
    def test_makes_readonly_file_writeable(self):
        with tempfile.NamedTemporaryFile(delete=False) as f:
            fname = f.name
        try:
            os.chmod(fname, 0o444)
            _make_writeable(fname)
            assert os.access(fname, os.W_OK)
        finally:
            os.chmod(fname, 0o644)
            os.unlink(fname)

    def test_already_writeable_file_unchanged(self):
        with tempfile.NamedTemporaryFile(delete=False) as f:
            fname = f.name
        try:
            os.chmod(fname, 0o644)
            _make_writeable(fname)
            assert os.access(fname, os.W_OK)
        finally:
            os.unlink(fname)

    def test_jython_platform_returns_early(self):
        with patch.object(sys, "platform", "java1.8"):
            # Should return without error even if file doesn't exist
            _make_writeable("nonexistent_file_that_does_not_exist.txt")


class TestSetupLogger:
    def test_adds_console_handler_when_none_exist(self):
        logger = logging.getLogger("test_setup_logger_no_handlers")
        logger.handlers.clear()
        stream = StringIO()
        setup_logger(logger, stream)
        assert len(logger.handlers) >= 1
        assert any(isinstance(h, logging.StreamHandler) for h in logger.handlers)

    def test_sets_logger_level_debug(self):
        logger = logging.getLogger("test_setup_logger_level")
        logger.handlers.clear()
        stream = StringIO()
        setup_logger(logger, stream)
        assert logger.level == logging.DEBUG

    def test_sets_propagate_false(self):
        logger = logging.getLogger("test_setup_logger_propagate")
        logger.handlers.clear()
        stream = StringIO()
        setup_logger(logger, stream)
        assert logger.propagate is False

    def test_does_not_add_handler_when_already_exists(self):
        logger = logging.getLogger("test_setup_logger_existing")
        logger.handlers.clear()
        existing = logging.StreamHandler(StringIO())
        logger.addHandler(existing)
        setup_logger(logger, StringIO())
        assert len(logger.handlers) == 1

    def test_adds_file_handler_when_filename_provided(self):
        logger = logging.getLogger("test_setup_logger_file")
        logger.handlers.clear()
        stream = StringIO()
        with tempfile.NamedTemporaryFile(delete=False, suffix=".log") as f:
            fname = f.name
        try:
            setup_logger(logger, stream, filename=fname)
            file_handlers = [h for h in logger.handlers if isinstance(h, logging.FileHandler)]
            assert len(file_handlers) == 1
        finally:
            for h in logger.handlers:
                h.close()
            logger.handlers.clear()
            os.unlink(fname)

    def test_file_handler_level_is_info(self):
        logger = logging.getLogger("test_setup_logger_file_level")
        logger.handlers.clear()
        stream = StringIO()
        with tempfile.NamedTemporaryFile(delete=False, suffix=".log") as f:
            fname = f.name
        try:
            setup_logger(logger, stream, filename=fname)
            file_handlers = [h for h in logger.handlers if isinstance(h, logging.FileHandler)]
            assert file_handlers[0].level == logging.INFO
        finally:
            for h in logger.handlers:
                h.close()
            logger.handlers.clear()
            os.unlink(fname)

    def test_fmt_applied_to_console_handler(self):
        logger = logging.getLogger("test_setup_logger_fmt")
        logger.handlers.clear()
        stream = StringIO()
        setup_logger(logger, stream, fmt="%(message)s")
        console_handlers = [h for h in logger.handlers if not isinstance(h, logging.FileHandler)]
        assert console_handlers[0].formatter._fmt == "%(message)s"

    def test_file_handler_default_fmt_includes_asctime(self):
        logger = logging.getLogger("test_setup_logger_file_fmt_default")
        logger.handlers.clear()
        stream = StringIO()
        with tempfile.NamedTemporaryFile(delete=False, suffix=".log") as f:
            fname = f.name
        try:
            setup_logger(logger, stream, filename=fname)
            file_handlers = [h for h in logger.handlers if isinstance(h, logging.FileHandler)]
            assert "%(asctime)s" in file_handlers[0].formatter._fmt
        finally:
            for h in logger.handlers:
                h.close()
            logger.handlers.clear()
            os.unlink(fname)


class TestRedirectHandler:
    def test_init_sets_name(self):
        handler = RedirectHandler("test_redirect_handler_name")
        assert handler.name == "test_redirect_handler_name"

    def test_init_sets_logger(self):
        handler = RedirectHandler("test_redirect_handler_logger")
        assert handler.logger is logging.getLogger("test_redirect_handler_logger")

    def test_init_default_level(self):
        handler = RedirectHandler("test_redirect_handler_level")
        assert handler.level == logging.DEBUG

    def test_init_custom_level(self):
        handler = RedirectHandler("test_redirect_handler_custom_level", level=logging.WARNING)
        assert handler.level == logging.WARNING

    def test_emit_delegates_to_logger(self):
        handler = RedirectHandler("test_redirect_handler_emit")
        record = logging.LogRecord(
            name="test", level=logging.INFO, pathname="", lineno=0,
            msg="hello", args=(), exc_info=None
        )
        with patch.object(handler.logger, "handle") as mock_handle:
            handler.emit(record)
            mock_handle.assert_called_once_with(record)


class TestSignalcommand:
    def test_decorator_calls_wrapped_function(self):
        class FakeCommand:
            pass

        @signalcommand
        def handle(self, *args, **kwargs):
            return "result"

        cmd = FakeCommand()
        result = handle(cmd)
        assert result == "result"

    def test_sends_pre_command_signal(self):
        from django_extensions.management.signals import pre_command

        received = []

        def handler(sender, **kwargs):
            received.append(kwargs)

        pre_command.connect(handler)
        try:
            class FakeCommand:
                pass

            @signalcommand
            def handle(self, *args, **kwargs):
                return "ok"

            handle(FakeCommand())
            assert len(received) == 1
        finally:
            pre_command.disconnect(handler)

    def test_sends_post_command_signal_on_success(self):
        from django_extensions.management.signals import post_command

        received = []

        def handler(sender, **kwargs):
            received.append(kwargs)

        post_command.connect(handler)
        try:
            class FakeCommand:
                pass

            @signalcommand
            def handle(self, *args, **kwargs):
                return "success"

            handle(FakeCommand())
            assert len(received) == 1
            assert received[0]["outcome"] == "success"
        finally:
            post_command.disconnect(handler)

    def test_sends_post_command_signal_on_exception(self):
        from django_extensions.management.signals import post_command

        received = []

        def handler(sender, **kwargs):
            received.append(kwargs)

        post_command.connect(handler)
        try:
            class FakeCommand:
                pass

            @signalcommand
            def handle(self, *args, **kwargs):
                raise ValueError("boom")

            with pytest.raises(ValueError):
                handle(FakeCommand())

            assert len(received) == 1
            assert isinstance(received[0]["outcome"], ValueError)
        finally:
            post_command.disconnect(handler)

    def test_reraises_exception(self):
        class FakeCommand:
            pass

        @signalcommand
        def handle(self, *args, **kwargs):
            raise RuntimeError("oops")

        with pytest.raises(RuntimeError, match="oops"):
            handle(FakeCommand())

    def test_passes_args_and_kwargs(self):
        captured = {}

        class FakeCommand:
            pass

        @signalcommand
        def handle(self, *args, **kwargs):
            captured["args"] = args
            captured["kwargs"] = kwargs

        handle(FakeCommand(), 1, 2, key="val")
        assert captured["args"] == (1, 2)
        assert captured["kwargs"] == {"key": "val"}


class TestHasIpdb:
    def test_returns_false_when_ipdb_not_available(self):
        import builtins
        real_import = builtins.__import__

        def mock_import(name, *args, **kwargs):
            if name in ("ipdb", "IPython"):
                raise ImportError(f"No module named '{name}'")
            return real_import(name, *args, **kwargs)

        with patch("builtins.__import__", side_effect=mock_import):
            result = has_ipdb()
        assert result is False

    def test_returns_true_when_ipdb_available(self):
        mock_ipdb = MagicMock()
        mock_ipython = MagicMock()
        with patch.dict("sys.modules", {"ipdb": mock_ipdb, "IPython": mock_ipython}):
            result = has_ipdb()
        assert result is True
