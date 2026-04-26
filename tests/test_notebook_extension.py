from unittest.mock import MagicMock, patch


def test_load_ipython_extension_calls_push():
    ipython = MagicMock()
    imported_objects = {"MyModel": object()}

    with patch("django_extensions.management.shells.import_objects", return_value=imported_objects):
        from django_extensions.management.notebook_extension import load_ipython_extension

        load_ipython_extension(ipython)

    ipython.push.assert_called_once_with(imported_objects)


def test_load_ipython_extension_passes_options():
    ipython = MagicMock()

    with patch("django_extensions.management.shells.import_objects", return_value={}) as mock_import:
        from django_extensions.management.notebook_extension import load_ipython_extension

        load_ipython_extension(ipython)

    call_kwargs = mock_import.call_args
    assert call_kwargs is not None
    options = call_kwargs.kwargs.get("options") or call_kwargs.args[0] if call_kwargs.args else call_kwargs.kwargs.get("options")
    assert options == {"dont_load": []}
