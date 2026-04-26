import pytest
from unittest.mock import MagicMock, patch

from django.core.management.base import CommandError
from django_extensions.management.commands.print_user_for_session import Command

MODULE = "django_extensions.management.commands.print_user_for_session"


@pytest.fixture
def command():
    return Command()


def make_engine_mock(exists=True, session_data=None):
    """Build a mock session engine with the given session data."""
    mock_session = MagicMock()
    mock_session.load.return_value = session_data or {}
    mock_store_instance = MagicMock()
    mock_store_instance.exists.return_value = exists
    mock_engine = MagicMock()
    mock_engine.SessionStore.side_effect = lambda key=None: (
        mock_store_instance if key is None else mock_session
    )
    return mock_engine, mock_session


class TestAddArguments:
    def test_add_arguments_adds_session_id(self, command):
        parser = MagicMock()
        command.add_arguments(parser)
        parser.add_argument.assert_called_once_with(
            "session_id", nargs="+", type=str, help="user session id"
        )


@pytest.mark.django_db
class TestHandleMalformedKey:
    def test_handle_raises_on_invalid_key_chars(self, command):
        options = {"session_id": ["invalid key!"]}
        with pytest.raises(CommandError, match="malformed session key"):
            command.handle(**options)


@pytest.mark.django_db
class TestHandleSessionNotFound:
    def test_handle_prints_expired_when_session_not_found(self, command, capsys):
        mock_engine, _ = make_engine_mock(exists=False)

        with patch(f"{MODULE}.importlib") as mock_importlib:
            mock_importlib.import_module.return_value = mock_engine
            command.handle(**{"session_id": ["abc123"]})

        captured = capsys.readouterr()
        assert "Session Key does not exist" in captured.out


@pytest.mark.django_db
class TestHandleSessionNoBackend:
    def test_handle_prints_no_backend_when_backend_path_missing(self, command, capsys):
        mock_engine, _ = make_engine_mock(exists=True, session_data={})

        with patch(f"{MODULE}.importlib") as mock_importlib:
            mock_importlib.import_module.return_value = mock_engine
            command.handle(**{"session_id": ["abc123"]})

        captured = capsys.readouterr()
        assert "No authentication backend associated with session" in captured.out


@pytest.mark.django_db
class TestHandleSessionNoUser:
    def test_handle_prints_no_user_when_uid_missing(self, command, capsys):
        from django.contrib.auth import BACKEND_SESSION_KEY

        session_data = {BACKEND_SESSION_KEY: "django.contrib.auth.backends.ModelBackend"}
        mock_engine, _ = make_engine_mock(exists=True, session_data=session_data)

        with patch(f"{MODULE}.importlib") as mock_importlib:
            mock_importlib.import_module.return_value = mock_engine
            command.handle(**{"session_id": ["abc123"]})

        captured = capsys.readouterr()
        assert "No user associated with session" in captured.out


@pytest.mark.django_db
class TestHandleSessionUserNotFound:
    def test_handle_prints_no_user_for_id_when_backend_returns_none(self, command, capsys):
        from django.contrib.auth import BACKEND_SESSION_KEY, SESSION_KEY

        session_data = {
            BACKEND_SESSION_KEY: "django.contrib.auth.backends.ModelBackend",
            SESSION_KEY: "42",
        }
        mock_engine, _ = make_engine_mock(exists=True, session_data=session_data)
        mock_backend = MagicMock()
        mock_backend.get_user.return_value = None

        with patch(f"{MODULE}.importlib") as mock_importlib, \
             patch(f"{MODULE}.load_backend", return_value=mock_backend):
            mock_importlib.import_module.return_value = mock_engine
            command.handle(**{"session_id": ["abc123"]})

        captured = capsys.readouterr()
        assert "No user associated with that id." in captured.out


@pytest.mark.django_db
class TestHandleSessionUserFound:
    def test_handle_prints_user_details_with_email(self, command, capsys):
        from django.contrib.auth import BACKEND_SESSION_KEY, SESSION_KEY

        session_data = {
            BACKEND_SESSION_KEY: "django.contrib.auth.backends.ModelBackend",
            SESSION_KEY: "42",
        }
        mock_engine, _ = make_engine_mock(exists=True, session_data=session_data)
        mock_user = MagicMock()
        mock_user.get_full_name.return_value = "Jane Doe"
        mock_user.get_short_name.return_value = "Jane"
        mock_user.get_username.return_value = "janedoe"
        mock_user.email = "jane@example.com"
        mock_backend = MagicMock()
        mock_backend.get_user.return_value = mock_user

        with patch(f"{MODULE}.importlib") as mock_importlib, \
             patch(f"{MODULE}.load_backend", return_value=mock_backend):
            mock_importlib.import_module.return_value = mock_engine
            command.handle(**{"session_id": ["abc123"]})

        captured = capsys.readouterr()
        assert "full name: Jane Doe" in captured.out
        assert "short name: Jane" in captured.out
        assert "username: janedoe" in captured.out
        assert "email: jane@example.com" in captured.out

    def test_handle_prints_user_details_without_email(self, command, capsys):
        from django.contrib.auth import BACKEND_SESSION_KEY, SESSION_KEY

        session_data = {
            BACKEND_SESSION_KEY: "django.contrib.auth.backends.ModelBackend",
            SESSION_KEY: "42",
        }
        mock_engine, _ = make_engine_mock(exists=True, session_data=session_data)
        mock_user = MagicMock(spec=["get_full_name", "get_short_name", "get_username"])
        mock_user.get_full_name.return_value = "John Smith"
        mock_user.get_short_name.return_value = "John"
        mock_user.get_username.return_value = "johnsmith"
        mock_backend = MagicMock()
        mock_backend.get_user.return_value = mock_user

        with patch(f"{MODULE}.importlib") as mock_importlib, \
             patch(f"{MODULE}.load_backend", return_value=mock_backend):
            mock_importlib.import_module.return_value = mock_engine
            command.handle(**{"session_id": ["abc123"]})

        captured = capsys.readouterr()
        assert "full name: John Smith" in captured.out
        assert "email" not in captured.out

    def test_handle_prints_session_expiry_and_raw_data(self, command, capsys):
        from django.contrib.auth import BACKEND_SESSION_KEY, SESSION_KEY

        session_data = {
            BACKEND_SESSION_KEY: "django.contrib.auth.backends.ModelBackend",
            SESSION_KEY: "42",
        }
        mock_engine, mock_session = make_engine_mock(exists=True, session_data=session_data)
        mock_session.get_expiry_date.return_value = "2099-01-01"
        mock_user = MagicMock()
        mock_user.get_full_name.return_value = "Test User"
        mock_user.get_short_name.return_value = "Test"
        mock_user.get_username.return_value = "testuser"
        mock_backend = MagicMock()
        mock_backend.get_user.return_value = mock_user

        with patch(f"{MODULE}.importlib") as mock_importlib, \
             patch(f"{MODULE}.load_backend", return_value=mock_backend):
            mock_importlib.import_module.return_value = mock_engine
            command.handle(**{"session_id": ["abc123"]})

        captured = capsys.readouterr()
        assert "Session to Expire: 2099-01-01" in captured.out
        assert "Raw Data:" in captured.out
        assert "User id: 42" in captured.out

    def test_handle_prints_uid(self, command, capsys):
        from django.contrib.auth import BACKEND_SESSION_KEY, SESSION_KEY

        session_data = {
            BACKEND_SESSION_KEY: "django.contrib.auth.backends.ModelBackend",
            SESSION_KEY: "99",
        }
        mock_engine, _ = make_engine_mock(exists=True, session_data=session_data)
        mock_user = MagicMock()
        mock_user.get_full_name.return_value = ""
        mock_user.get_short_name.return_value = ""
        mock_user.get_username.return_value = "user99"
        mock_backend = MagicMock()
        mock_backend.get_user.return_value = mock_user

        with patch(f"{MODULE}.importlib") as mock_importlib, \
             patch(f"{MODULE}.load_backend", return_value=mock_backend):
            mock_importlib.import_module.return_value = mock_engine
            command.handle(**{"session_id": ["abc123"]})

        captured = capsys.readouterr()
        assert "User id: 99" in captured.out

