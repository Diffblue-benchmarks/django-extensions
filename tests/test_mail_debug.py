import asyncio
import pytest
from unittest.mock import MagicMock, patch, AsyncMock
from django.core.management import call_command
from django.core.management.base import CommandError
from io import StringIO


@pytest.fixture
def command():
    from django_extensions.management.commands.mail_debug import Command
    cmd = Command()
    cmd.stdout = StringIO()
    cmd.stderr = StringIO()
    return cmd


class TestCustomHandlerHandleData:
    def test_handle_DATA_returns_250_ok(self):
        from django_extensions.management.commands.mail_debug import CustomHandler
        handler = CustomHandler()
        server = MagicMock()
        session = MagicMock()
        session.peer = ("127.0.0.1", 12345)
        envelope = MagicMock()
        envelope.content = b"From: test@example.com\r\nTo: dest@example.com\r\n\r\nHello body"

        result = asyncio.run(handler.handle_DATA(server, session, envelope))
        assert result == "250 OK"

    def test_handle_DATA_logs_message_follows(self):
        from django_extensions.management.commands.mail_debug import CustomHandler, logger
        handler = CustomHandler()
        server = MagicMock()
        session = MagicMock()
        session.peer = ("10.0.0.1", 5555)
        envelope = MagicMock()
        envelope.content = b"Subject: Test\r\n\r\nBody text"

        with patch.object(logger, "info") as mock_info:
            asyncio.run(handler.handle_DATA(server, session, envelope))
            calls = [str(c) for c in mock_info.call_args_list]
            assert any("MESSAGE FOLLOWS" in c for c in calls)
            assert any("END MESSAGE" in c for c in calls)

    def test_handle_DATA_logs_peer_header(self):
        from django_extensions.management.commands.mail_debug import CustomHandler, logger
        handler = CustomHandler()
        server = MagicMock()
        session = MagicMock()
        session.peer = ("192.168.1.1", 6000)
        envelope = MagicMock()
        envelope.content = b"Header: value\r\n\r\nBody"

        with patch.object(logger, "info") as mock_info:
            asyncio.run(handler.handle_DATA(server, session, envelope))
            calls = [str(c) for c in mock_info.call_args_list]
            assert any("X-Peer" in c for c in calls)

    def test_handle_DATA_no_body_separator(self):
        from django_extensions.management.commands.mail_debug import CustomHandler
        handler = CustomHandler()
        server = MagicMock()
        session = MagicMock()
        session.peer = ("127.0.0.1", 1025)
        envelope = MagicMock()
        # No blank line separator - all lines treated as headers
        envelope.content = b"Subject: Test\r\nFrom: a@b.com"

        result = asyncio.run(handler.handle_DATA(server, session, envelope))
        assert result == "250 OK"


class TestCommandAddArguments:
    def test_add_arguments_addrport(self, command):
        from django.core.management.base import CommandParser
        parser = command.create_parser("manage.py", "mail_debug")
        # addrport is optional
        args = parser.parse_args([])
        assert args.addrport is None

    def test_add_arguments_addrport_value(self, command):
        parser = command.create_parser("manage.py", "mail_debug")
        args = parser.parse_args(["localhost:2025"])
        assert args.addrport == "localhost:2025"

    def test_add_arguments_output_file(self, command):
        parser = command.create_parser("manage.py", "mail_debug")
        args = parser.parse_args(["--output", "/tmp/mail.log"])
        assert args.output_file == "/tmp/mail.log"

    def test_add_arguments_output_file_default_none(self, command):
        parser = command.create_parser("manage.py", "mail_debug")
        args = parser.parse_args([])
        assert args.output_file is None

    def test_add_arguments_use_settings_default_false(self, command):
        parser = command.create_parser("manage.py", "mail_debug")
        args = parser.parse_args([])
        assert args.use_settings is False

    def test_add_arguments_use_settings_flag(self, command):
        parser = command.create_parser("manage.py", "mail_debug")
        args = parser.parse_args(["--use-settings"])
        assert args.use_settings is True


class TestCommandHandle:
    def _run_handle(self, command, addrport="", **options):
        defaults = {"output_file": None, "use_settings": False}
        defaults.update(options)
        with patch("django_extensions.management.commands.mail_debug.setup_logger"):
            with patch.object(command, "_inner_run_stub", create=True):
                # Patch inner_run via the handle method internals
                with patch("asyncio.get_event_loop") as mock_loop:
                    mock_loop_inst = MagicMock()
                    mock_loop.return_value = mock_loop_inst
                    with patch("django_extensions.management.commands.mail_debug.Controller") as mock_ctrl:
                        mock_ctrl_inst = MagicMock()
                        mock_ctrl.return_value = mock_ctrl_inst
                        # Make loop.run_forever raise KeyboardInterrupt to exit
                        mock_loop_inst.run_forever.side_effect = KeyboardInterrupt
                        command.handle(addrport=addrport, **defaults)

    def test_handle_default_addr_and_port(self, command):
        with patch("django_extensions.management.commands.mail_debug.setup_logger"):
            with patch("django_extensions.management.commands.mail_debug.Controller") as mock_ctrl:
                mock_ctrl_inst = MagicMock()
                mock_ctrl.return_value = mock_ctrl_inst
                with patch("asyncio.get_event_loop") as mock_loop:
                    mock_loop.return_value.run_forever.side_effect = KeyboardInterrupt
                    command.handle(addrport="", output_file=None, use_settings=False)
                mock_ctrl.assert_called_once()
                call_kwargs = mock_ctrl.call_args
                assert call_kwargs[1]["hostname"] == "127.0.0.1"
                assert call_kwargs[1]["port"] == 1025

    def test_handle_addrport_colon_separated(self, command):
        with patch("django_extensions.management.commands.mail_debug.setup_logger"):
            with patch("django_extensions.management.commands.mail_debug.Controller") as mock_ctrl:
                mock_ctrl.return_value = MagicMock()
                with patch("asyncio.get_event_loop") as mock_loop:
                    mock_loop.return_value.run_forever.side_effect = KeyboardInterrupt
                    command.handle(addrport="0.0.0.0:2025", output_file=None, use_settings=False)
                call_kwargs = mock_ctrl.call_args
                assert call_kwargs[1]["hostname"] == "0.0.0.0"
                assert call_kwargs[1]["port"] == 2025

    def test_handle_addrport_port_only(self, command):
        with patch("django_extensions.management.commands.mail_debug.setup_logger"):
            with patch("django_extensions.management.commands.mail_debug.Controller") as mock_ctrl:
                mock_ctrl.return_value = MagicMock()
                with patch("asyncio.get_event_loop") as mock_loop:
                    mock_loop.return_value.run_forever.side_effect = KeyboardInterrupt
                    command.handle(addrport="2025", output_file=None, use_settings=False)
                call_kwargs = mock_ctrl.call_args
                assert call_kwargs[1]["hostname"] == "127.0.0.1"
                assert call_kwargs[1]["port"] == 2025

    def test_handle_invalid_port_raises_command_error(self, command):
        with patch("django_extensions.management.commands.mail_debug.setup_logger"):
            with pytest.raises(CommandError):
                command.handle(addrport="notaport", output_file=None, use_settings=False)

    def test_handle_use_settings(self, command):
        with patch("django_extensions.management.commands.mail_debug.setup_logger"):
            with patch("django_extensions.management.commands.mail_debug.Controller") as mock_ctrl:
                mock_ctrl.return_value = MagicMock()
                with patch("asyncio.get_event_loop") as mock_loop:
                    mock_loop.return_value.run_forever.side_effect = KeyboardInterrupt
                    with patch("django.conf.settings") as mock_settings:
                        mock_settings.EMAIL_HOST = "mail.example.com"
                        mock_settings.EMAIL_PORT = "587"
                        command.handle(addrport="", output_file=None, use_settings=True)
                    call_kwargs = mock_ctrl.call_args
                    assert call_kwargs[1]["hostname"] == "mail.example.com"
                    assert call_kwargs[1]["port"] == 587

    def test_handle_keyboard_interrupt_exits_gracefully(self, command):
        with patch("django_extensions.management.commands.mail_debug.setup_logger"):
            with patch("django_extensions.management.commands.mail_debug.Controller") as mock_ctrl:
                mock_ctrl.return_value = MagicMock()
                with patch("asyncio.get_event_loop") as mock_loop:
                    mock_loop.return_value.run_forever.side_effect = KeyboardInterrupt
                    # Should not raise
                    command.handle(addrport="", output_file=None, use_settings=False)

    def test_inner_run_prints_message(self, command, capsys):
        with patch("django_extensions.management.commands.mail_debug.setup_logger"):
            with patch("django_extensions.management.commands.mail_debug.Controller") as mock_ctrl:
                mock_ctrl.return_value = MagicMock()
                with patch("asyncio.get_event_loop") as mock_loop:
                    mock_loop.return_value.run_forever.side_effect = KeyboardInterrupt
                    command.handle(addrport="127.0.0.1:1025", output_file=None, use_settings=False)
        captured = capsys.readouterr()
        assert "Now accepting mail" in captured.out
