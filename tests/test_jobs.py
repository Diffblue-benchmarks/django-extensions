import os
import tempfile
import pytest
from unittest.mock import MagicMock, patch

from django_extensions.management.jobs import (
    noneimplementation,
    BaseJob,
    JobError,
    my_import,
    find_jobs,
    find_job_module,
    import_job,
    get_jobs,
    get_job,
    print_jobs,
)


def test_noneimplementation_returns_none():
    result = noneimplementation(lambda: "something")
    assert result is None


def test_noneimplementation_with_none():
    result = noneimplementation(None)
    assert result is None


def test_basejob_execute_raises_not_implemented():
    job = BaseJob()
    with pytest.raises(NotImplementedError):
        job.execute()


def test_my_import_simple_module():
    result = my_import("os")
    assert result is os


def test_my_import_dotted_module():
    import os.path
    result = my_import("os.path")
    assert result is os.path


def test_my_import_invalid_raises_job_error():
    with pytest.raises(JobError) as exc_info:
        my_import("nonexistent_module_xyz_abc_123")
    assert "Failed to import" in str(exc_info.value)


def test_find_jobs_empty_dir():
    with tempfile.TemporaryDirectory() as tmpdir:
        result = find_jobs(tmpdir)
        assert result == []


def test_find_jobs_with_py_files():
    with tempfile.TemporaryDirectory() as tmpdir:
        open(os.path.join(tmpdir, "myjob.py"), "w").close()
        open(os.path.join(tmpdir, "anotherjob.py"), "w").close()
        open(os.path.join(tmpdir, "__init__.py"), "w").close()
        result = find_jobs(tmpdir)
        assert result == ["anotherjob", "myjob"]


def test_find_jobs_nonexistent_dir():
    result = find_jobs("/nonexistent/path/xyz/abc_999")
    assert result == []


def test_find_jobs_excludes_underscore_files():
    with tempfile.TemporaryDirectory() as tmpdir:
        open(os.path.join(tmpdir, "_private.py"), "w").close()
        open(os.path.join(tmpdir, "public.py"), "w").close()
        result = find_jobs(tmpdir)
        assert result == ["public"]


def test_find_job_module_no_path_attr():
    class ModuleWithoutPath:
        pass

    mock_module = ModuleWithoutPath()
    with patch("django_extensions.management.jobs.importlib.import_module", return_value=mock_module):
        with pytest.raises(ImportError):
            find_job_module("myapp")


def test_find_job_module_with_path():
    mock_module = MagicMock()
    mock_module.__path__ = ["/fake/path"]
    with patch("django_extensions.management.jobs.importlib.import_module", return_value=mock_module):
        result = find_job_module("myapp")
        assert result == "/fake/path"


def test_find_job_module_with_when():
    mock_module = MagicMock()
    mock_module.__path__ = ["/fake/daily/path"]
    with patch("django_extensions.management.jobs.importlib.import_module", return_value=mock_module) as mock_import:
        result = find_job_module("myapp", "daily")
        mock_import.assert_called_with("myapp.jobs.daily")
        assert result == "/fake/daily/path"


def test_import_job_success():
    class FakeJob:
        when = None

    fake_mod = MagicMock()
    fake_mod.Job = FakeJob
    with patch("django_extensions.management.jobs.my_import", return_value=fake_mod):
        result = import_job("myapp", "myjob")
        assert result is FakeJob


def test_import_job_no_job_class():
    class ModuleWithoutJob:
        pass

    fake_mod = ModuleWithoutJob()
    with patch("django_extensions.management.jobs.my_import", return_value=fake_mod):
        with pytest.raises(JobError) as exc_info:
            import_job("myapp", "myjob")
        assert "does not contain class instance named 'Job'" in str(exc_info.value)


def test_import_job_wrong_when():
    class FakeJob:
        when = "daily"

    fake_mod = MagicMock()
    fake_mod.Job = FakeJob
    with patch("django_extensions.management.jobs.my_import", return_value=fake_mod):
        with pytest.raises(JobError) as exc_info:
            import_job("myapp", "myjob", when="hourly")
        assert "is not a hourly job" in str(exc_info.value)


def test_import_job_with_when_matching():
    class FakeJob:
        when = "daily"

    fake_mod = MagicMock()
    fake_mod.Job = FakeJob
    with patch("django_extensions.management.jobs.my_import", return_value=fake_mod):
        result = import_job("myapp", "myjob", when="daily")
        assert result is FakeJob


@pytest.mark.django_db
def test_get_jobs_returns_dict():
    result = get_jobs()
    assert isinstance(result, dict)


@pytest.mark.django_db
def test_get_jobs_with_when():
    result = get_jobs(when="daily")
    assert isinstance(result, dict)


@pytest.mark.django_db
def test_get_jobs_only_scheduled():
    result = get_jobs(only_scheduled=True)
    assert isinstance(result, dict)


def test_get_jobs_with_mock_app_no_jobs():
    mock_app = MagicMock()
    mock_app.name = "testapp"

    with patch("django_extensions.management.jobs.apps") as mock_apps:
        mock_apps.get_app_configs.return_value = [mock_app]
        with patch("django_extensions.management.jobs.find_job_module", side_effect=ImportError):
            result = get_jobs()
            assert isinstance(result, dict)
            assert len(result) == 0


def test_get_jobs_finds_jobs_with_mock():
    mock_app = MagicMock()
    mock_app.name = "myapp"

    class FakeJob:
        when = None
        help = "A fake job"

    def fake_find_job_module(app_name, subdir=None):
        if subdir is None:
            return "/fake/path"
        raise ImportError

    with patch("django_extensions.management.jobs.apps") as mock_apps:
        mock_apps.get_app_configs.return_value = [mock_app]
        with patch("django_extensions.management.jobs.find_job_module", side_effect=fake_find_job_module):
            with patch("django_extensions.management.jobs.find_jobs", return_value=["myjob"]):
                with patch("django_extensions.management.jobs.import_job", return_value=FakeJob):
                    result = get_jobs()
                    assert ("myapp", "myjob") in result
                    assert result[("myapp", "myjob")] is FakeJob


def test_get_jobs_only_scheduled_skips_unscheduled():
    mock_app = MagicMock()
    mock_app.name = "myapp"

    class FakeJob:
        when = None
        help = "A fake job"

    def fake_find_job_module(app_name, subdir=None):
        if subdir is None:
            return "/fake/path"
        raise ImportError

    with patch("django_extensions.management.jobs.apps") as mock_apps:
        mock_apps.get_app_configs.return_value = [mock_app]
        with patch("django_extensions.management.jobs.find_job_module", side_effect=fake_find_job_module):
            with patch("django_extensions.management.jobs.find_jobs", return_value=["myjob"]):
                with patch("django_extensions.management.jobs.import_job", return_value=FakeJob):
                    result = get_jobs(only_scheduled=True)
                    assert ("myapp", "myjob") not in result


def test_get_jobs_when_filter_skips_wrong_schedule():
    mock_app = MagicMock()
    mock_app.name = "myapp"

    class FakeJob:
        when = None
        help = "A generic job"

    def fake_find_job_module(app_name, subdir=None):
        if subdir in (None, "daily"):
            return "/fake/path"
        raise ImportError

    with patch("django_extensions.management.jobs.apps") as mock_apps:
        mock_apps.get_app_configs.return_value = [mock_app]
        with patch("django_extensions.management.jobs.find_job_module", side_effect=fake_find_job_module):
            with patch("django_extensions.management.jobs.find_jobs", return_value=["myjob"]):
                with patch("django_extensions.management.jobs.import_job", return_value=FakeJob):
                    result = get_jobs(when="daily")
                    assert ("myapp", "myjob") not in result


def test_get_jobs_duplicate_job_raises_error():
    mock_app = MagicMock()
    mock_app.name = "myapp"

    class FakeJob:
        when = None
        help = "A fake job"

    with patch("django_extensions.management.jobs.apps") as mock_apps:
        mock_apps.get_app_configs.return_value = [mock_app]
        with patch("django_extensions.management.jobs.find_job_module", return_value="/fake/path"):
            with patch("django_extensions.management.jobs.find_jobs", return_value=["myjob"]):
                with patch("django_extensions.management.jobs.import_job", return_value=FakeJob):
                    with pytest.raises(JobError) as exc_info:
                        get_jobs()
                    assert "Duplicate job" in str(exc_info.value)


def test_get_job_with_app_name():
    class FakeJob:
        when = None
        help = "A fake job"

    mock_jobs = {("myapp", "myjob"): FakeJob}
    with patch("django_extensions.management.jobs.get_jobs", return_value=mock_jobs):
        result = get_job("myapp", "myjob")
        assert result is FakeJob


def test_get_job_without_app_name():
    class FakeJob:
        when = None
        help = "A fake job"

    mock_jobs = {("myapp", "myjob"): FakeJob}
    with patch("django_extensions.management.jobs.get_jobs", return_value=mock_jobs):
        result = get_job(None, "myjob")
        assert result is FakeJob


def test_get_job_not_found_raises_key_error():
    with patch("django_extensions.management.jobs.get_jobs", return_value={}):
        with pytest.raises(KeyError) as exc_info:
            get_job(None, "nonexistent")
        assert "nonexistent" in str(exc_info.value)


def test_print_jobs_empty(capsys):
    with patch("django_extensions.management.jobs.get_jobs", return_value={}):
        print_jobs()
        captured = capsys.readouterr()
        assert "Job List: 0 jobs" in captured.out


def test_print_jobs_with_jobs(capsys):
    class FakeJob:
        when = "daily"
        help = "A daily test job"

    mock_jobs = {("myapp", "myjob"): FakeJob}
    with patch("django_extensions.management.jobs.get_jobs", return_value=mock_jobs):
        print_jobs()
        captured = capsys.readouterr()
        assert "Job List: 1 jobs" in captured.out
        assert "myjob" in captured.out


def test_print_jobs_show_appname(capsys):
    class FakeJob:
        when = "daily"
        help = "A daily test job"

    mock_jobs = {("myapp", "myjob"): FakeJob}
    with patch("django_extensions.management.jobs.get_jobs", return_value=mock_jobs):
        print_jobs(show_appname=True)
        captured = capsys.readouterr()
        assert "myapp" in captured.out


def test_print_jobs_no_header(capsys):
    class FakeJob:
        when = "daily"
        help = "A daily test job"

    mock_jobs = {("myapp", "myjob"): FakeJob}
    with patch("django_extensions.management.jobs.get_jobs", return_value=mock_jobs):
        print_jobs(show_header=False)
        captured = capsys.readouterr()
        assert "jobname" not in captured.out
        assert "myjob" in captured.out


def test_print_jobs_all_options(capsys):
    class FakeJob:
        when = "hourly"
        help = "An hourly job"

    mock_jobs = {("myapp", "myjob"): FakeJob}
    with patch("django_extensions.management.jobs.get_jobs", return_value=mock_jobs):
        print_jobs(when="hourly", show_when=True, show_appname=True, show_header=True)
        captured = capsys.readouterr()
        assert "myapp" in captured.out
        assert "myjob" in captured.out
        assert "hourly" in captured.out
