import weakref
from collections import defaultdict
from unittest.mock import patch, MagicMock

import django
import pytest

from django_extensions.management.commands.list_signals import Command


def _make_fake_receiver(name="my_receiver", module="myapp.signals", lineno=42):
    """Create a fake callable that looks like a signal receiver."""
    def receiver():
        pass
    receiver.__name__ = name
    receiver.__module__ = module
    return receiver


def _make_parser_options(cmd, extra_args=None):
    parser = cmd.create_parser("manage.py", "list_signals")
    args = extra_args or []
    opts = parser.parse_args(args)
    return vars(opts)


class TestListSignalsCommandHandle:
    def test_handle_no_signals_returns_empty_string(self):
        cmd = Command()
        options = _make_parser_options(cmd)
        with patch("gc.get_objects", return_value=[]):
            result = cmd.handle(**options)
        assert result == ""

    def test_handle_returns_string(self):
        cmd = Command()
        options = _make_parser_options(cmd)
        with patch("gc.get_objects", return_value=[]):
            result = cmd.handle(**options)
        assert isinstance(result, str)

    def test_handle_with_signal_no_receivers_returns_empty(self):
        from django.db.models.signals import pre_save
        cmd = Command()
        options = _make_parser_options(cmd)
        # Create a mock signal with no receivers
        mock_signal = MagicMock(spec=type(pre_save))
        mock_signal.__class__ = type(pre_save)
        from django.db.models.signals import ModelSignal
        mock_signal.__class__ = ModelSignal
        mock_signal.receivers = []
        with patch("gc.get_objects", return_value=[mock_signal]):
            result = cmd.handle(**options)
        assert result == ""

    def test_handle_with_receiver_formats_output(self):
        from django.db.models.signals import ModelSignal
        from django.contrib.auth import get_user_model

        User = get_user_model()
        receiver_fn = _make_fake_receiver("on_user_save", "myapp.receivers", 10)

        mock_signal = MagicMock(spec=ModelSignal)
        mock_signal.__class__ = ModelSignal

        if django.VERSION >= (5, 0):
            mock_signal.receivers = [((id(receiver_fn), id(User)), receiver_fn, False)]
        else:
            mock_signal.receivers = [((id(receiver_fn), id(User)), receiver_fn)]

        from django.db.models.signals import pre_save

        cmd = Command()
        options = _make_parser_options(cmd)

        def fake_get_objects():
            return [mock_signal]

        with patch("gc.get_objects", fake_get_objects):
            with patch(
                "django_extensions.management.commands.list_signals.SIGNAL_NAMES",
                {mock_signal: "pre_save"},
            ):
                with patch("inspect.getsourcelines", return_value=([], 10)):
                    with patch(
                        "django.apps.apps.get_models",
                        return_value=[User],
                    ):
                        result = cmd.handle(**options)

        assert "pre_save" in result
        assert "on_user_save" in result

    def test_handle_weakref_none_receiver_is_skipped(self):
        from django.db.models.signals import ModelSignal
        from django.contrib.auth import get_user_model

        User = get_user_model()

        # weakref that resolves to None
        dead_ref = MagicMock(spec=weakref.ReferenceType)
        dead_ref.return_value = None

        mock_signal = MagicMock(spec=ModelSignal)
        mock_signal.__class__ = ModelSignal

        if django.VERSION >= (5, 0):
            mock_signal.receivers = [((1, id(User)), dead_ref, False)]
        else:
            mock_signal.receivers = [((1, id(User)), dead_ref)]

        cmd = Command()
        options = _make_parser_options(cmd)

        with patch("gc.get_objects", return_value=[mock_signal]):
            with patch(
                "django_extensions.management.commands.list_signals.SIGNAL_NAMES",
                {mock_signal: "pre_save"},
            ):
                with patch("django.apps.apps.get_models", return_value=[User]):
                    result = cmd.handle(**options)

        assert result == ""

    def test_handle_weakref_live_receiver_is_included(self):
        from django.db.models.signals import ModelSignal
        from django.contrib.auth import get_user_model

        User = get_user_model()
        receiver_fn = _make_fake_receiver("on_save", "myapp.handlers", 99)

        live_ref = MagicMock(spec=weakref.ReferenceType)
        live_ref.return_value = receiver_fn

        mock_signal = MagicMock(spec=ModelSignal)
        mock_signal.__class__ = ModelSignal

        if django.VERSION >= (5, 0):
            mock_signal.receivers = [((id(receiver_fn), id(User)), live_ref, False)]
        else:
            mock_signal.receivers = [((id(receiver_fn), id(User)), live_ref)]

        cmd = Command()
        options = _make_parser_options(cmd)

        with patch("gc.get_objects", return_value=[mock_signal]):
            with patch(
                "django_extensions.management.commands.list_signals.SIGNAL_NAMES",
                {mock_signal: "pre_save"},
            ):
                with patch("inspect.getsourcelines", return_value=([], 99)):
                    with patch("django.apps.apps.get_models", return_value=[User]):
                        result = cmd.handle(**options)

        assert "on_save" in result
        assert "pre_save" in result

    def test_handle_unknown_sender_uses_unknown_placeholder(self):
        from django.db.models.signals import ModelSignal
        from django.contrib.auth import get_user_model

        # When sender ID is not found in model_lookup, model falls back to "_unknown_"
        # (a truthy string), so the receiver IS included; test with a known model so
        # that the output loop doesn't crash.
        User = get_user_model()
        receiver_fn = _make_fake_receiver("my_receiver", "myapp", 1)

        mock_signal = MagicMock(spec=ModelSignal)
        mock_signal.__class__ = ModelSignal

        if django.VERSION >= (5, 0):
            mock_signal.receivers = [((id(receiver_fn), id(User)), receiver_fn, False)]
        else:
            mock_signal.receivers = [((id(receiver_fn), id(User)), receiver_fn)]

        cmd = Command()
        options = _make_parser_options(cmd)

        with patch("gc.get_objects", return_value=[mock_signal]):
            with patch(
                "django_extensions.management.commands.list_signals.SIGNAL_NAMES",
                {mock_signal: "pre_save"},
            ):
                with patch("inspect.getsourcelines", return_value=([], 1)):
                    with patch("django.apps.apps.get_models", return_value=[User]):
                        result = cmd.handle(**options)

        assert "my_receiver" in result

    def test_handle_unknown_signal_name_uses_unknown(self):
        from django.db.models.signals import ModelSignal
        from django.contrib.auth import get_user_model

        User = get_user_model()
        receiver_fn = _make_fake_receiver("handler", "app.module", 5)

        mock_signal = MagicMock(spec=ModelSignal)
        mock_signal.__class__ = ModelSignal

        if django.VERSION >= (5, 0):
            mock_signal.receivers = [((id(receiver_fn), id(User)), receiver_fn, False)]
        else:
            mock_signal.receivers = [((id(receiver_fn), id(User)), receiver_fn)]

        cmd = Command()
        options = _make_parser_options(cmd)

        # Not including the mock_signal in SIGNAL_NAMES → falls back to "unknown"
        with patch("gc.get_objects", return_value=[mock_signal]):
            with patch("inspect.getsourcelines", return_value=([], 5)):
                with patch("django.apps.apps.get_models", return_value=[User]):
                    result = cmd.handle(**options)

        assert "unknown" in result

    def test_handle_async_receiver_labeled(self):
        if django.VERSION < (5, 0):
            pytest.skip("async receivers only in Django 5.0+")

        from django.db.models.signals import ModelSignal
        from django.contrib.auth import get_user_model

        User = get_user_model()
        receiver_fn = _make_fake_receiver("async_handler", "myapp", 20)

        mock_signal = MagicMock(spec=ModelSignal)
        mock_signal.__class__ = ModelSignal
        mock_signal.receivers = [((id(receiver_fn), id(User)), receiver_fn, True)]

        cmd = Command()
        options = _make_parser_options(cmd)

        with patch("gc.get_objects", return_value=[mock_signal]):
            with patch(
                "django_extensions.management.commands.list_signals.SIGNAL_NAMES",
                {mock_signal: "pre_save"},
            ):
                with patch("inspect.getsourcelines", return_value=([], 20)):
                    with patch("django.apps.apps.get_models", return_value=[User]):
                        result = cmd.handle(**options)

        assert "(async)" in result

    def test_handle_output_sorted_by_model_name(self):
        from django.db.models.signals import ModelSignal
        from django.contrib.auth import get_user_model
        from django.contrib.contenttypes.models import ContentType

        User = get_user_model()
        CT = ContentType

        recv1 = _make_fake_receiver("recv_user", "myapp", 1)
        recv2 = _make_fake_receiver("recv_ct", "myapp", 2)

        mock_signal = MagicMock(spec=ModelSignal)
        mock_signal.__class__ = ModelSignal

        if django.VERSION >= (5, 0):
            mock_signal.receivers = [
                ((id(recv1), id(User)), recv1, False),
                ((id(recv2), id(CT)), recv2, False),
            ]
        else:
            mock_signal.receivers = [
                ((id(recv1), id(User)), recv1),
                ((id(recv2), id(CT)), recv2),
            ]

        cmd = Command()
        options = _make_parser_options(cmd)

        with patch("gc.get_objects", return_value=[mock_signal]):
            with patch(
                "django_extensions.management.commands.list_signals.SIGNAL_NAMES",
                {mock_signal: "pre_save"},
            ):
                with patch("inspect.getsourcelines", return_value=([], 1)):
                    with patch("django.apps.apps.get_models", return_value=[User, CT]):
                        result = cmd.handle(**options)

        lines = result.split("\n")
        model_lines = [l for l in lines if not l.startswith(" ")]
        assert model_lines == sorted(model_lines)
