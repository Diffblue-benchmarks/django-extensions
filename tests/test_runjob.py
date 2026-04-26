import logging
from io import StringIO
from unittest.mock import MagicMock, patch

import pytest
from django.core.management import CommandParser

from django_extensions.management.commands.runjob import Command


@pytest.fixture
def command():
    cmd = Command()
    cmd.stdout = StringIO()
    cmd.stderr = StringIO()
    cmd.style = MagicMock()
    return cmd


# Tests for add_arguments

@pytest.mark.django_db
def test_add_arguments_app_name():
    cmd = Command()
    parser = CommandParser()
    cmd.add_arguments(parser)
    args = parser.parse_args(["myapp", "myjob"])
    assert args.app_name == "myapp"


@pytest.mark.django_db
def test_add_arguments_job_name():
    cmd = Command()
    parser = CommandParser()
    cmd.add_arguments(parser)
    args = parser.parse_args(["myapp", "myjob"])
    assert args.job_name == "myjob"


@pytest.mark.django_db
def test_add_arguments_list_jobs_default_false():
    cmd = Command()
    parser = CommandParser()
    cmd.add_arguments(parser)
    args = parser.parse_args([])
    assert args.list_jobs is False


@pytest.mark.django_db
def test_add_arguments_list_jobs_flag():
    cmd = Command()
    parser = CommandParser()
    cmd.add_arguments(parser)
    args = parser.parse_args(["--list"])
    assert args.list_jobs is True


@pytest.mark.django_db
def test_add_arguments_list_jobs_short_flag():
    cmd = Command()
    parser = CommandParser()
    cmd.add_arguments(parser)
    args = parser.parse_args(["-l"])
    assert args.list_jobs is True


# Tests for runjob method

@pytest.mark.django_db
def test_runjob_executes_job(command):
    mock_job_instance = MagicMock()
    mock_job_class = MagicMock(return_value=mock_job_instance)
    with patch("django_extensions.management.commands.runjob.get_job", return_value=mock_job_class):
        command.runjob("myapp", "myjob", {"verbosity": 1})
    mock_job_instance.execute.assert_called_once()


@pytest.mark.django_db
def test_runjob_logs_info_when_verbosity_gt_1(command):
    mock_job_instance = MagicMock()
    mock_job_class = MagicMock(return_value=mock_job_instance)
    with patch("django_extensions.management.commands.runjob.get_job", return_value=mock_job_class):
        with patch("django_extensions.management.commands.runjob.logger") as mock_logger:
            command.runjob("myapp", "myjob", {"verbosity": 2})
    mock_logger.info.assert_any_call("Executing job: %s (app: %s)", "myjob", "myapp")


@pytest.mark.django_db
def test_runjob_no_info_log_when_verbosity_1(command):
    mock_job_instance = MagicMock()
    mock_job_class = MagicMock(return_value=mock_job_instance)
    with patch("django_extensions.management.commands.runjob.get_job", return_value=mock_job_class):
        with patch("django_extensions.management.commands.runjob.logger") as mock_logger:
            command.runjob("myapp", "myjob", {"verbosity": 1})
    for call in mock_logger.info.call_args_list:
        assert "Executing job" not in str(call)


@pytest.mark.django_db
def test_runjob_key_error_with_app_name(command):
    with patch("django_extensions.management.commands.runjob.get_job", side_effect=KeyError("not found")):
        with patch("django_extensions.management.commands.runjob.logger") as mock_logger:
            command.runjob("myapp", "myjob", {"verbosity": 1})
    mock_logger.error.assert_any_call(
        "Error: Job %s for applabel %s not found", "myjob", "myapp"
    )
    mock_logger.info.assert_any_call("Use -l option to view all the available jobs")


@pytest.mark.django_db
def test_runjob_key_error_without_app_name(command):
    with patch("django_extensions.management.commands.runjob.get_job", side_effect=KeyError("not found")):
        with patch("django_extensions.management.commands.runjob.logger") as mock_logger:
            command.runjob(None, "myjob", {"verbosity": 1})
    mock_logger.error.assert_any_call("Error: Job %s not found", "myjob")


@pytest.mark.django_db
def test_runjob_exception_in_execute(command):
    mock_job_instance = MagicMock()
    mock_job_instance.execute.side_effect = Exception("boom")
    mock_job_class = MagicMock(return_value=mock_job_instance)
    with patch("django_extensions.management.commands.runjob.get_job", return_value=mock_job_class):
        with patch("django_extensions.management.commands.runjob.logger") as mock_logger:
            command.runjob("myapp", "myjob", {"verbosity": 1})
    mock_logger.exception.assert_called_once_with(
        "ERROR OCCURED IN JOB: %s (APP: %s)", "myjob", "myapp"
    )


# Tests for handle method

@pytest.mark.django_db
def test_handle_calls_print_jobs_when_list_jobs(command):
    with patch("django_extensions.management.commands.runjob.setup_logger"):
        with patch("django_extensions.management.commands.runjob.print_jobs") as mock_print_jobs:
            command.handle(app_name=None, job_name=None, list_jobs=True, verbosity=1)
    mock_print_jobs.assert_called_once_with(only_scheduled=False, show_when=True, show_appname=True)


@pytest.mark.django_db
def test_handle_calls_runjob_when_not_list_jobs(command):
    with patch("django_extensions.management.commands.runjob.setup_logger"):
        with patch.object(command, "runjob") as mock_runjob:
            command.handle(app_name="myapp", job_name="myjob", list_jobs=False, verbosity=1)
    mock_runjob.assert_called_once()


@pytest.mark.django_db
def test_handle_swaps_app_job_when_only_app_name(command):
    with patch("django_extensions.management.commands.runjob.setup_logger"):
        with patch.object(command, "runjob") as mock_runjob:
            command.handle(app_name="myjob", job_name=None, list_jobs=False, verbosity=1)
    args, kwargs = mock_runjob.call_args
    assert args[0] is None
    assert args[1] == "myjob"


@pytest.mark.django_db
def test_handle_calls_setup_logger(command):
    with patch("django_extensions.management.commands.runjob.setup_logger") as mock_setup:
        with patch.object(command, "runjob"):
            command.handle(app_name="myapp", job_name="myjob", list_jobs=False, verbosity=1)
    mock_setup.assert_called_once()
