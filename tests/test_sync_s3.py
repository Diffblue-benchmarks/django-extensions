import os
import tempfile
import pytest
from argparse import ArgumentParser
from unittest.mock import MagicMock, patch

from django.core.management.base import CommandError
from django.test import override_settings

from django_extensions.management.commands.sync_s3 import Command


BASE_OPTIONS = {
    "verbosity": 0,
    "prefix": "",
    "gzip": False,
    "renamegzip": False,
    "expires": False,
    "force": False,
    "invalidate": False,
    "dir": None,
    "filter_list": "",
    "media_only": False,
    "static_only": False,
    "s3host": "",
    "acl": "public-read",
}


class TestCommandAddArguments:
    def _make_parser(self):
        command = Command()
        parser = ArgumentParser()
        command.add_arguments(parser)
        return parser

    def test_add_arguments_prefix(self):
        parser = self._make_parser()
        args = parser.parse_args(["--prefix", "myprefix"])
        assert args.prefix == "myprefix"

    def test_add_arguments_dir(self):
        parser = self._make_parser()
        args = parser.parse_args(["-d", "/mydir"])
        assert args.dir == "/mydir"

    def test_add_arguments_s3host(self):
        parser = self._make_parser()
        args = parser.parse_args(["--s3host", "myhost"])
        assert args.s3host == "myhost"

    def test_add_arguments_acl(self):
        parser = self._make_parser()
        args = parser.parse_args(["--acl", "private"])
        assert args.acl == "private"

    def test_add_arguments_gzip_flag(self):
        parser = self._make_parser()
        args = parser.parse_args(["--gzip"])
        assert args.gzip is True

    def test_add_arguments_renamegzip_flag(self):
        parser = self._make_parser()
        args = parser.parse_args(["--renamegzip"])
        assert args.renamegzip is True

    def test_add_arguments_expires_flag(self):
        parser = self._make_parser()
        args = parser.parse_args(["--expires"])
        assert args.expires is True

    def test_add_arguments_force_flag(self):
        parser = self._make_parser()
        args = parser.parse_args(["--force"])
        assert args.force is True

    def test_add_arguments_filter_list(self):
        parser = self._make_parser()
        args = parser.parse_args(["--filter-list", "foo,bar"])
        assert args.filter_list == "foo,bar"

    def test_add_arguments_invalidate_flag(self):
        parser = self._make_parser()
        args = parser.parse_args(["--invalidate"])
        assert args.invalidate is True

    def test_add_arguments_media_only_flag(self):
        parser = self._make_parser()
        args = parser.parse_args(["--media-only"])
        assert args.media_only is True

    def test_add_arguments_static_only_flag(self):
        parser = self._make_parser()
        args = parser.parse_args(["--static-only"])
        assert args.static_only is True

    def test_add_arguments_defaults(self):
        parser = self._make_parser()
        args = parser.parse_args([])
        assert args.gzip is False
        assert args.expires is False
        assert args.force is False
        assert args.renamegzip is False
        assert args.invalidate is False
        assert args.filter_list == ""


class TestCommandHandleErrors:
    @patch("django_extensions.management.commands.sync_s3.HAS_BOTO", False)
    def test_handle_raises_if_no_boto(self):
        command = Command()
        with pytest.raises(CommandError, match="boto"):
            command.handle(**BASE_OPTIONS)

    @patch("django_extensions.management.commands.sync_s3.HAS_BOTO", True)
    def test_handle_raises_if_no_aws_access_key(self):
        command = Command()
        # default test settings have no AWS_ACCESS_KEY_ID
        with pytest.raises(CommandError, match="Missing AWS keys"):
            command.handle(**BASE_OPTIONS)

    @override_settings(AWS_ACCESS_KEY_ID="key", AWS_SECRET_ACCESS_KEY="secret")
    @patch("django_extensions.management.commands.sync_s3.HAS_BOTO", True)
    def test_handle_raises_if_no_bucket_name(self):
        command = Command()
        with pytest.raises(CommandError, match="Missing bucket name"):
            command.handle(**BASE_OPTIONS)

    @override_settings(
        AWS_ACCESS_KEY_ID="key", AWS_SECRET_ACCESS_KEY="secret", AWS_BUCKET_NAME=""
    )
    @patch("django_extensions.management.commands.sync_s3.HAS_BOTO", True)
    def test_handle_raises_if_empty_bucket_name(self):
        command = Command()
        with pytest.raises(CommandError, match="AWS_BUCKET_NAME cannot be empty"):
            command.handle(**BASE_OPTIONS)

    @override_settings(
        AWS_ACCESS_KEY_ID="key",
        AWS_SECRET_ACCESS_KEY="secret",
        AWS_BUCKET_NAME="bucket",
        MEDIA_ROOT="",
    )
    @patch("django_extensions.management.commands.sync_s3.HAS_BOTO", True)
    def test_handle_raises_if_empty_media_root(self):
        command = Command()
        with pytest.raises(CommandError, match="MEDIA_ROOT must be set"):
            command.handle(**BASE_OPTIONS)

    @override_settings(
        AWS_ACCESS_KEY_ID="key",
        AWS_SECRET_ACCESS_KEY="secret",
        AWS_BUCKET_NAME="bucket",
        MEDIA_ROOT="/tmp/media",
        STATIC_ROOT="/tmp/static",
    )
    @patch("django_extensions.management.commands.sync_s3.HAS_BOTO", True)
    def test_handle_raises_if_media_and_static_only(self):
        command = Command()
        options = dict(BASE_OPTIONS, media_only=True, static_only=True)
        with pytest.raises(CommandError, match="Can't use --media-only and --static-only"):
            command.handle(**options)


class TestCommandHandleFlow:
    @override_settings(
        AWS_ACCESS_KEY_ID="key",
        AWS_SECRET_ACCESS_KEY="secret",
        AWS_BUCKET_NAME="bucket",
        MEDIA_ROOT="/tmp/media",
        STATIC_ROOT="/tmp/static",
    )
    @patch("django_extensions.management.commands.sync_s3.HAS_BOTO", True)
    def test_handle_sets_filter_list_from_option(self):
        command = Command()
        options = dict(BASE_OPTIONS, filter_list="foo,bar,baz")
        with patch.object(command, "sync_s3"):
            command.handle(**options)
        assert command.FILTER_LIST == ["foo", "bar", "baz"]

    @override_settings(
        AWS_ACCESS_KEY_ID="key",
        AWS_SECRET_ACCESS_KEY="secret",
        AWS_BUCKET_NAME="bucket",
        MEDIA_ROOT="/tmp/media",
        STATIC_ROOT="/tmp/static",
    )
    @patch("django_extensions.management.commands.sync_s3.HAS_BOTO", True)
    def test_handle_media_only_sets_directories(self):
        command = Command()
        options = dict(BASE_OPTIONS, media_only=True)
        with patch.object(command, "sync_s3"):
            command.handle(**options)
        assert command.DIRECTORIES == ["/tmp/media"]

    @override_settings(
        AWS_ACCESS_KEY_ID="key",
        AWS_SECRET_ACCESS_KEY="secret",
        AWS_BUCKET_NAME="bucket",
        MEDIA_ROOT="/tmp/media",
        STATIC_ROOT="/tmp/static",
    )
    @patch("django_extensions.management.commands.sync_s3.HAS_BOTO", True)
    def test_handle_static_only_sets_directories(self):
        command = Command()
        options = dict(BASE_OPTIONS, static_only=True)
        with patch.object(command, "sync_s3"):
            command.handle(**options)
        assert command.DIRECTORIES == ["/tmp/static"]

    @override_settings(
        AWS_ACCESS_KEY_ID="key",
        AWS_SECRET_ACCESS_KEY="secret",
        AWS_BUCKET_NAME="bucket",
        MEDIA_ROOT="/tmp/media",
        STATIC_ROOT="/tmp/static",
    )
    @patch("django_extensions.management.commands.sync_s3.HAS_BOTO", True)
    def test_handle_default_directories(self):
        command = Command()
        with patch.object(command, "sync_s3"):
            command.handle(**BASE_OPTIONS)
        assert command.DIRECTORIES == ["/tmp/media", "/tmp/static"]

    @override_settings(
        AWS_ACCESS_KEY_ID="key",
        AWS_SECRET_ACCESS_KEY="secret",
        AWS_BUCKET_NAME="bucket",
        MEDIA_ROOT="/tmp/media",
        STATIC_ROOT="/tmp/static",
    )
    @patch("django_extensions.management.commands.sync_s3.HAS_BOTO", True)
    def test_handle_custom_dir(self):
        command = Command()
        options = dict(BASE_OPTIONS, dir="/tmp/custom")
        with patch.object(command, "sync_s3"):
            command.handle(**options)
        assert command.DIRECTORIES == ["/tmp/custom"]

    @override_settings(
        AWS_ACCESS_KEY_ID="key",
        AWS_SECRET_ACCESS_KEY="secret",
        AWS_BUCKET_NAME="bucket",
        MEDIA_ROOT="/tmp/media",
        STATIC_ROOT="/tmp/static",
    )
    @patch("django_extensions.management.commands.sync_s3.HAS_BOTO", True)
    def test_handle_calls_invalidate_if_requested(self):
        command = Command()
        options = dict(BASE_OPTIONS, invalidate=True)
        with patch.object(command, "sync_s3"), patch.object(
            command, "invalidate_objects_cf"
        ) as mock_invalidate:
            command.handle(**options)
        mock_invalidate.assert_called_once()

    @override_settings(
        AWS_ACCESS_KEY_ID="key",
        AWS_SECRET_ACCESS_KEY="secret",
        AWS_BUCKET_NAME="bucket",
        MEDIA_ROOT="/tmp/media",
        STATIC_ROOT="/tmp/static",
    )
    @patch("django_extensions.management.commands.sync_s3.HAS_BOTO", True)
    def test_handle_sets_aws_attributes(self):
        command = Command()
        with patch.object(command, "sync_s3"):
            command.handle(**BASE_OPTIONS)
        assert command.AWS_ACCESS_KEY_ID == "key"
        assert command.AWS_SECRET_ACCESS_KEY == "secret"
        assert command.AWS_BUCKET_NAME == "bucket"


class TestCommandGetS3ConnectionKwargs:
    def test_get_s3connection_kwargs_empty_when_no_host(self):
        command = Command()
        command.s3host = ""
        result = command.get_s3connection_kwargs()
        assert result == {}

    def test_get_s3connection_kwargs_includes_host(self):
        command = Command()
        command.s3host = "custom.host.com"
        result = command.get_s3connection_kwargs()
        assert result == {"host": "custom.host.com"}


class TestCommandOpenCf:
    def test_open_cf_calls_boto_connect_cloudfront(self):
        command = Command()
        command.AWS_ACCESS_KEY_ID = "key"
        command.AWS_SECRET_ACCESS_KEY = "secret"
        mock_boto = MagicMock()
        with patch("django_extensions.management.commands.sync_s3.boto", mock_boto, create=True):
            command.open_cf()
        mock_boto.connect_cloudfront.assert_called_once_with("key", "secret")


class TestCommandInvalidateObjectsCf:
    def test_invalidate_objects_cf_raises_if_no_distribution(self):
        command = Command()
        command.AWS_CLOUDFRONT_DISTRIBUTION = ""
        with pytest.raises(CommandError, match="AWS_CLOUDFRONT_DISTRIBUTION"):
            command.invalidate_objects_cf()

    def test_invalidate_objects_cf_creates_invalidation_request(self):
        command = Command()
        command.AWS_CLOUDFRONT_DISTRIBUTION = "DIST123"
        command.AWS_ACCESS_KEY_ID = "key"
        command.AWS_SECRET_ACCESS_KEY = "secret"
        command.uploaded_files = ["file1.css", "file2.js"]
        mock_conn = MagicMock()
        with patch.object(command, "open_cf", return_value=mock_conn):
            command.invalidate_objects_cf()
        mock_conn.create_invalidation_request.assert_called_once_with(
            "DIST123", ["file1.css", "file2.js"]
        )

    def test_invalidate_objects_cf_chunks_large_file_lists(self):
        command = Command()
        command.AWS_CLOUDFRONT_DISTRIBUTION = "DIST123"
        command.uploaded_files = ["file%d" % i for i in range(1500)]
        mock_conn = MagicMock()
        with patch.object(command, "open_cf", return_value=mock_conn):
            command.invalidate_objects_cf()
        assert mock_conn.create_invalidation_request.call_count == 2


class TestCommandSyncS3:
    def test_sync_s3_opens_s3_and_calls_upload_for_each_dir(self):
        command = Command()
        command.AWS_BUCKET_NAME = "test-bucket"
        command.DIRECTORIES = ["/tmp/dir1", "/tmp/dir2"]
        mock_bucket = MagicMock()
        mock_key = MagicMock()
        upload_calls = []

        def fake_walk(directory):
            yield directory, [], ["file.txt"]

        with patch.object(command, "open_s3", return_value=(mock_bucket, mock_key)), \
             patch("os.walk", side_effect=fake_walk), \
             patch.object(command, "upload_s3", side_effect=lambda *a, **kw: upload_calls.append(a)):
            command.sync_s3()

        assert len(upload_calls) == 2

    def test_sync_s3_calls_upload_for_files(self):
        command = Command()
        command.AWS_BUCKET_NAME = "test-bucket"
        command.DIRECTORIES = ["/tmp/media"]
        mock_bucket = MagicMock()
        mock_key = MagicMock()

        with patch.object(command, "open_s3", return_value=(mock_bucket, mock_key)), \
             patch("os.walk", return_value=[]), \
             patch.object(command, "upload_s3") as mock_upload:
            command.sync_s3()
        mock_upload.assert_not_called()


class TestCommandOpenS3:
    def test_open_s3_returns_existing_bucket(self):
        command = Command()
        command.AWS_ACCESS_KEY_ID = "key"
        command.AWS_SECRET_ACCESS_KEY = "secret"
        command.AWS_BUCKET_NAME = "my-bucket"
        command.s3host = ""
        mock_boto = MagicMock()
        mock_conn = MagicMock()
        mock_bucket = MagicMock()
        mock_boto.connect_s3.return_value = mock_conn
        mock_conn.get_bucket.return_value = mock_bucket
        with patch("django_extensions.management.commands.sync_s3.boto", mock_boto, create=True):
            bucket, key = command.open_s3()
        assert bucket == mock_bucket

    def test_open_s3_creates_bucket_on_s3_response_error(self):
        command = Command()
        command.AWS_ACCESS_KEY_ID = "key"
        command.AWS_SECRET_ACCESS_KEY = "secret"
        command.AWS_BUCKET_NAME = "my-bucket"
        command.s3host = ""
        mock_boto = MagicMock()
        mock_conn = MagicMock()
        mock_new_bucket = MagicMock()

        class FakeS3ResponseError(Exception):
            pass

        mock_boto.exception.S3ResponseError = FakeS3ResponseError
        mock_boto.connect_s3.return_value = mock_conn
        mock_conn.get_bucket.side_effect = FakeS3ResponseError("not found")
        mock_conn.create_bucket.return_value = mock_new_bucket
        with patch("django_extensions.management.commands.sync_s3.boto", mock_boto, create=True):
            bucket, key = command.open_s3()
        mock_conn.create_bucket.assert_called_once_with("my-bucket")
        assert bucket == mock_new_bucket


class TestCommandUploadS3:
    def setup_method(self):
        self.command = Command()
        self.command.AWS_BUCKET_NAME = "test-bucket"
        self.command.DIRECTORIES = ["/tmp/media"]
        self.command.FILTER_LIST = [".DS_Store", ".svn"]
        self.command.do_gzip = False
        self.command.do_expires = False
        self.command.do_force = True
        self.command.prefix = ""
        self.command.default_acl = "public-read"
        self.command.verbosity = 0
        self.command.rename_gzip = False
        self.command.SYNC_S3_RENAME_GZIP_EXT = ".gz"
        self.command.upload_count = 0
        self.command.skip_count = 0
        self.command.uploaded_files = []
        self.mock_bucket = MagicMock()
        self.mock_key = MagicMock()

    def _arg(self, root_dir=None):
        return (self.mock_bucket, self.mock_key, "test-bucket", root_dir or "/tmp/media")

    def test_upload_s3_skips_filtered_directory_and_clears_subdirs(self):
        dirs = ["subdir"]
        self.command.DIRECTORIES = ["/tmp/media"]
        self.command.upload_s3(
            self._arg("/tmp"),
            "/tmp/media/.svn",
            [],
            dirs,
        )
        assert dirs == []

    def test_upload_s3_skips_files_in_filter_list(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            self.command.DIRECTORIES = [tmpdir]
            self.command.upload_s3(
                self._arg(tmpdir),
                tmpdir,
                [".DS_Store"],
                [],
            )
        assert self.command.upload_count == 0

    def test_upload_s3_uploads_file(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            self.command.DIRECTORIES = [tmpdir]
            test_file = os.path.join(tmpdir, "test.txt")
            with open(test_file, "w") as f:
                f.write("hello world")
            self.command.upload_s3(
                self._arg(tmpdir),
                tmpdir,
                ["test.txt"],
                [],
            )
        assert self.command.upload_count == 1
        assert "test.txt" in self.command.uploaded_files

    def test_upload_s3_uploads_with_prefix(self):
        self.command.prefix = "myprefix"
        with tempfile.TemporaryDirectory() as tmpdir:
            self.command.DIRECTORIES = [tmpdir]
            test_file = os.path.join(tmpdir, "test.txt")
            with open(test_file, "w") as f:
                f.write("hello world")
            self.command.upload_s3(
                self._arg(tmpdir),
                tmpdir,
                ["test.txt"],
                [],
            )
        assert "myprefix/test.txt" in self.command.uploaded_files

    def test_upload_s3_skips_file_when_s3_version_is_newer(self):
        self.command.do_force = False
        mock_s3_key = MagicMock()
        mock_s3_key.last_modified = "Mon, 01 Jan 2030 00:00:00 GMT"
        self.mock_bucket.get_key.return_value = mock_s3_key
        with tempfile.TemporaryDirectory() as tmpdir:
            self.command.DIRECTORIES = [tmpdir]
            test_file = os.path.join(tmpdir, "test.txt")
            with open(test_file, "w") as f:
                f.write("hello world")
            self.command.upload_s3(
                self._arg(tmpdir),
                tmpdir,
                ["test.txt"],
                [],
            )
        assert self.command.skip_count == 1
        assert self.command.upload_count == 0

    def test_upload_s3_uploads_file_when_s3_key_does_not_exist(self):
        self.command.do_force = False
        self.mock_bucket.get_key.return_value = None
        with tempfile.TemporaryDirectory() as tmpdir:
            self.command.DIRECTORIES = [tmpdir]
            test_file = os.path.join(tmpdir, "test.txt")
            with open(test_file, "w") as f:
                f.write("hello world")
            self.command.upload_s3(
                self._arg(tmpdir),
                tmpdir,
                ["test.txt"],
                [],
            )
        assert self.command.upload_count == 1

    def test_upload_s3_handles_s3_create_error_gracefully(self):
        class FakeS3CreateError(Exception):
            pass

        mock_boto = MagicMock()
        mock_boto.exception.S3CreateError = FakeS3CreateError
        with tempfile.TemporaryDirectory() as tmpdir:
            self.command.DIRECTORIES = [tmpdir]
            test_file = os.path.join(tmpdir, "test.txt")
            with open(test_file, "w") as f:
                f.write("hello world")
            self.mock_key.set_contents_from_string.side_effect = FakeS3CreateError("upload failed")
            with patch("django_extensions.management.commands.sync_s3.boto", mock_boto, create=True):
                self.command.upload_s3(
                    self._arg(tmpdir),
                    tmpdir,
                    ["test.txt"],
                    [],
                )
        assert self.command.upload_count == 0

    def test_upload_s3_root_dir_trailing_sep(self):
        """Tests that root_dir without trailing sep gets sep appended."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Ensure tmpdir doesn't end with sep to test the appending logic
            root_dir = tmpdir.rstrip(os.sep)
            self.command.DIRECTORIES = [root_dir]
            test_file = os.path.join(root_dir, "test.txt")
            with open(test_file, "w") as f:
                f.write("hello world")
            self.command.upload_s3(
                self._arg(root_dir),
                root_dir,
                ["test.txt"],
                [],
            )
        assert self.command.upload_count == 1

    def test_upload_s3_verbosity_prints_info(self, capsys):
        self.command.verbosity = 2
        with tempfile.TemporaryDirectory() as tmpdir:
            self.command.DIRECTORIES = [tmpdir]
            test_file = os.path.join(tmpdir, "test.txt")
            with open(test_file, "w") as f:
                f.write("hello world")
            self.command.upload_s3(
                self._arg(tmpdir),
                tmpdir,
                ["test.txt"],
                [],
            )
        captured = capsys.readouterr()
        assert "test.txt" in captured.out

    def test_upload_s3_skips_directory_entries_in_names(self):
        """Entries in names that are directories should be skipped (line 379)."""
        with tempfile.TemporaryDirectory() as tmpdir:
            self.command.DIRECTORIES = [tmpdir]
            subdir = os.path.join(tmpdir, "subdir")
            os.makedirs(subdir)
            self.command.upload_s3(
                self._arg(tmpdir),
                tmpdir,
                ["subdir"],
                [],
            )
        assert self.command.upload_count == 0

    def test_upload_s3_no_content_type_uses_octet_stream(self):
        """Unknown content type falls back to application/octet-stream (line 414)."""
        with tempfile.TemporaryDirectory() as tmpdir:
            self.command.DIRECTORIES = [tmpdir]
            test_file = os.path.join(tmpdir, "test.unknownextxyz")
            with open(test_file, "wb") as f:
                f.write(b"binary data")
            with patch("mimetypes.guess_type", return_value=(None, None)):
                self.command.upload_s3(
                    self._arg(tmpdir),
                    tmpdir,
                    ["test.unknownextxyz"],
                    [],
                )
        call_args = self.mock_key.set_contents_from_string.call_args
        headers = call_args[0][1]
        assert headers["Content-Type"] == "application/octet-stream"

    def test_upload_s3_skip_verbosity_message(self, capsys):
        """Verbosity>1 print when file skipped due to s3 being newer (line 400)."""
        self.command.do_force = False
        self.command.verbosity = 2
        mock_s3_key = MagicMock()
        mock_s3_key.last_modified = "Mon, 01 Jan 2030 00:00:00 GMT"
        self.mock_bucket.get_key.return_value = mock_s3_key
        with tempfile.TemporaryDirectory() as tmpdir:
            self.command.DIRECTORIES = [tmpdir]
            test_file = os.path.join(tmpdir, "test.txt")
            with open(test_file, "w") as f:
                f.write("hello world")
            self.command.upload_s3(
                self._arg(tmpdir),
                tmpdir,
                ["test.txt"],
                [],
            )
        captured = capsys.readouterr()
        assert "hasn't been modified" in captured.out
        assert self.command.skip_count == 1

    def test_upload_s3_gzip_compresses_large_css_file(self):
        """do_gzip=True compresses large CSS file and sets Content-Encoding (lines 422-429)."""
        self.command.do_gzip = True
        with tempfile.TemporaryDirectory() as tmpdir:
            self.command.DIRECTORIES = [tmpdir]
            test_file = os.path.join(tmpdir, "style.css")
            with open(test_file, "wb") as f:
                f.write(b"body { color: red; } " * 100)
            with patch.object(self.command, "compress_string", return_value=b"compressed"):
                self.command.upload_s3(
                    self._arg(tmpdir),
                    tmpdir,
                    ["style.css"],
                    [],
                )
        call_args = self.mock_key.set_contents_from_string.call_args
        headers = call_args[0][1]
        assert headers.get("Content-Encoding") == "gzip"

    def test_upload_s3_gzip_rename_appends_extension(self):
        """rename_gzip=True appends SYNC_S3_RENAME_GZIP_EXT to file_key (line 428)."""
        self.command.do_gzip = True
        self.command.rename_gzip = True
        self.command.SYNC_S3_RENAME_GZIP_EXT = ".gz"
        with tempfile.TemporaryDirectory() as tmpdir:
            self.command.DIRECTORIES = [tmpdir]
            test_file = os.path.join(tmpdir, "style.css")
            with open(test_file, "wb") as f:
                f.write(b"body { color: red; } " * 100)
            with patch.object(self.command, "compress_string", return_value=b"compressed"):
                self.command.upload_s3(
                    self._arg(tmpdir),
                    tmpdir,
                    ["style.css"],
                    [],
                )
        assert self.mock_key.name.endswith(".gz")

    def test_upload_s3_gzip_prints_size_info(self, capsys):
        """verbosity>1 prints gzip size info (lines 430-434)."""
        self.command.do_gzip = True
        self.command.verbosity = 2
        with tempfile.TemporaryDirectory() as tmpdir:
            self.command.DIRECTORIES = [tmpdir]
            test_file = os.path.join(tmpdir, "style.css")
            with open(test_file, "wb") as f:
                f.write(b"body { color: red; } " * 100)
            with patch.object(self.command, "compress_string", return_value=b"compressed"):
                self.command.upload_s3(
                    self._arg(tmpdir),
                    tmpdir,
                    ["style.css"],
                    [],
                )
        captured = capsys.readouterr()
        assert "gzipped" in captured.out

    def test_upload_s3_expires_sets_headers(self):
        """do_expires=True sets Expires and Cache-Control headers (lines 437-448)."""
        self.command.do_expires = True
        mock_utils = MagicMock()
        mock_utils.formatdate.return_value = "Thu, 01 Jan 2099 00:00:00 GMT"
        with tempfile.TemporaryDirectory() as tmpdir:
            self.command.DIRECTORIES = [tmpdir]
            test_file = os.path.join(tmpdir, "style.css")
            with open(test_file, "w") as f:
                f.write("body {}")
            with patch("email.Utils", mock_utils, create=True):
                self.command.upload_s3(
                    self._arg(tmpdir),
                    tmpdir,
                    ["style.css"],
                    [],
                )
        call_args = self.mock_key.set_contents_from_string.call_args
        headers = call_args[0][1]
        assert "Expires" in headers
        assert "Cache-Control" in headers

    def test_upload_s3_expires_verbosity_prints_info(self, capsys):
        """verbosity>1 prints expires and cache-control info (lines 449-451)."""
        self.command.do_expires = True
        self.command.verbosity = 2
        mock_utils = MagicMock()
        mock_utils.formatdate.return_value = "Thu, 01 Jan 2099 00:00:00 GMT"
        with tempfile.TemporaryDirectory() as tmpdir:
            self.command.DIRECTORIES = [tmpdir]
            test_file = os.path.join(tmpdir, "style.css")
            with open(test_file, "w") as f:
                f.write("body {}")
            with patch("email.Utils", mock_utils, create=True):
                self.command.upload_s3(
                    self._arg(tmpdir),
                    tmpdir,
                    ["style.css"],
                    [],
                )
        captured = capsys.readouterr()
        assert "expires" in captured.out
        assert "cache-control" in captured.out

    def test_upload_s3_general_exception_reraises(self):
        """Non-S3CreateError exceptions are re-raised (lines 460-462)."""
        class FakeS3CreateError(Exception):
            pass

        mock_boto = MagicMock()
        mock_boto.exception.S3CreateError = FakeS3CreateError
        with tempfile.TemporaryDirectory() as tmpdir:
            self.command.DIRECTORIES = [tmpdir]
            test_file = os.path.join(tmpdir, "test.txt")
            with open(test_file, "w") as f:
                f.write("hello world")
            self.mock_key.set_contents_from_string.side_effect = RuntimeError("unexpected")
            with patch("django_extensions.management.commands.sync_s3.boto", mock_boto, create=True):
                with pytest.raises(RuntimeError, match="unexpected"):
                    self.command.upload_s3(
                        self._arg(tmpdir),
                        tmpdir,
                        ["test.txt"],
                        [],
                    )


class TestCommandCompressString:
    def test_compress_string_returns_compressed_data(self):
        import gzip as gz
        from io import BytesIO
        command = Command()
        data = b"hello world" * 100
        with patch('django_extensions.management.commands.sync_s3.StringIO', BytesIO):
            result = command.compress_string(data)
        assert len(result) < len(data)
        assert gz.decompress(result) == data
