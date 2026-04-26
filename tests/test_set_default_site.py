import pytest
from argparse import ArgumentParser
from unittest.mock import MagicMock, patch

from django.core.management.base import CommandError
from django.test import override_settings

from django_extensions.management.commands.set_default_site import Command


class TestSetDefaultSiteAddArguments:
    def test_add_arguments_adds_name(self):
        command = Command()
        parser = ArgumentParser()
        command.add_arguments(parser)
        args = parser.parse_args(["--name", "mysite"])
        assert args.site_name == "mysite"

    def test_add_arguments_adds_domain(self):
        command = Command()
        parser = ArgumentParser()
        command.add_arguments(parser)
        args = parser.parse_args(["--domain", "example.com"])
        assert args.site_domain == "example.com"

    def test_add_arguments_adds_system_fqdn(self):
        command = Command()
        parser = ArgumentParser()
        command.add_arguments(parser)
        args = parser.parse_args(["--system-fqdn"])
        assert args.set_as_system_fqdn is True

    def test_add_arguments_defaults(self):
        command = Command()
        parser = ArgumentParser()
        command.add_arguments(parser)
        args = parser.parse_args([])
        assert args.site_name is None
        assert args.site_domain is None
        assert args.set_as_system_fqdn is False


class TestSetDefaultSiteHandle:
    def _make_site(self, pk=1, name="example.com", domain="example.com"):
        site = MagicMock()
        site.id = pk
        site.name = name
        site.domain = domain
        return site

    @patch("django_extensions.management.commands.set_default_site.apps")
    def test_handle_raises_when_sites_not_installed(self, mock_apps):
        mock_apps.is_installed.return_value = False
        command = Command()
        with pytest.raises(CommandError, match="sites framework is not installed"):
            command.handle(site_name=None, site_domain=None, set_as_system_fqdn=False)

    @override_settings(SITE_ID=1)
    @patch("django_extensions.management.commands.set_default_site.apps")
    def test_handle_raises_when_site_does_not_exist(self, mock_apps):
        mock_apps.is_installed.return_value = True
        mock_site_cls = MagicMock()
        DoesNotExist = type("DoesNotExist", (Exception,), {})
        mock_site_cls.DoesNotExist = DoesNotExist
        mock_site_cls.objects.get.side_effect = DoesNotExist("not found")
        with patch.dict("sys.modules", {"django.contrib.sites.models": MagicMock(Site=mock_site_cls)}):
            command = Command()
            with pytest.raises(CommandError):
                command.handle(site_name=None, site_domain=None, set_as_system_fqdn=False)

    @override_settings(SITE_ID=1)
    @patch("django_extensions.management.commands.set_default_site.apps")
    def test_handle_raises_when_domain_and_fqdn_both_set(self, mock_apps):
        mock_apps.is_installed.return_value = True
        site = self._make_site()
        mock_site_cls = MagicMock()
        mock_site_cls.DoesNotExist = type("DoesNotExist", (Exception,), {})
        mock_site_cls.objects.get.return_value = site
        mock_sites_module = MagicMock()
        mock_sites_module.Site = mock_site_cls
        with patch.dict("sys.modules", {"django.contrib.sites.models": mock_sites_module}):
            command = Command()
            with pytest.raises(CommandError, match="set_as_system_fqdn cannot be used with domain"):
                command.handle(
                    site_name=None,
                    site_domain="override.com",
                    set_as_system_fqdn=True,
                )

    @override_settings(SITE_ID=1)
    @patch("django_extensions.management.commands.set_default_site.apps")
    def test_handle_uses_fqdn_when_set_as_system_fqdn(self, mock_apps):
        mock_apps.is_installed.return_value = True
        site = self._make_site(name="old", domain="old.com")
        updated_site = self._make_site(name="fqdn.host", domain="fqdn.host")
        mock_site_cls = MagicMock()
        mock_site_cls.DoesNotExist = type("DoesNotExist", (Exception,), {})
        mock_site_cls.objects.get.side_effect = [site, updated_site]
        mock_site_cls.objects.filter.return_value.update.return_value = 1
        mock_sites_module = MagicMock()
        mock_sites_module.Site = mock_site_cls
        with patch.dict("sys.modules", {"django.contrib.sites.models": mock_sites_module}):
            with patch("socket.getfqdn", return_value="fqdn.host"):
                command = Command()
                command.handle(
                    site_name=None,
                    site_domain=None,
                    set_as_system_fqdn=True,
                )
        mock_site_cls.objects.filter.assert_called_once()

    @override_settings(SITE_ID=1)
    @patch("django_extensions.management.commands.set_default_site.apps")
    def test_handle_nothing_to_update(self, mock_apps):
        mock_apps.is_installed.return_value = True
        site = self._make_site(name="example.com", domain="example.com")
        mock_site_cls = MagicMock()
        mock_site_cls.DoesNotExist = type("DoesNotExist", (Exception,), {})
        mock_site_cls.objects.get.return_value = site
        mock_sites_module = MagicMock()
        mock_sites_module.Site = mock_site_cls
        with patch.dict("sys.modules", {"django.contrib.sites.models": mock_sites_module}):
            command = Command()
            command.handle(
                site_name="example.com",
                site_domain="example.com",
                set_as_system_fqdn=False,
            )
        mock_site_cls.objects.filter.assert_not_called()

    @override_settings(SITE_ID=1)
    @patch("django_extensions.management.commands.set_default_site.apps")
    def test_handle_updates_name_and_domain(self, mock_apps):
        mock_apps.is_installed.return_value = True
        site = self._make_site(name="old", domain="old.com")
        updated_site = self._make_site(name="new", domain="new.com")
        mock_site_cls = MagicMock()
        mock_site_cls.DoesNotExist = type("DoesNotExist", (Exception,), {})
        mock_site_cls.objects.get.side_effect = [site, updated_site]
        mock_site_cls.objects.filter.return_value.update.return_value = 1
        mock_sites_module = MagicMock()
        mock_sites_module.Site = mock_site_cls
        with patch.dict("sys.modules", {"django.contrib.sites.models": mock_sites_module}):
            command = Command()
            command.handle(
                site_name="new",
                site_domain="new.com",
                set_as_system_fqdn=False,
            )
        mock_site_cls.objects.filter.assert_called_once()
        call_kwargs = mock_site_cls.objects.filter.return_value.update.call_args[1]
        assert call_kwargs.get("name") == "new"
        assert call_kwargs.get("domain") == "new.com"

    @override_settings(SITE_ID=1)
    @patch("django_extensions.management.commands.set_default_site.apps")
    def test_handle_fqdn_sets_name_when_name_is_none(self, mock_apps):
        mock_apps.is_installed.return_value = True
        site = self._make_site(name="old", domain="old.com")
        updated_site = self._make_site(name="myfqdn.host", domain="myfqdn.host")
        mock_site_cls = MagicMock()
        mock_site_cls.DoesNotExist = type("DoesNotExist", (Exception,), {})
        mock_site_cls.objects.get.side_effect = [site, updated_site]
        mock_site_cls.objects.filter.return_value.update.return_value = 1
        mock_sites_module = MagicMock()
        mock_sites_module.Site = mock_site_cls
        with patch.dict("sys.modules", {"django.contrib.sites.models": mock_sites_module}):
            with patch("socket.getfqdn", return_value="myfqdn.host"):
                command = Command()
                command.handle(
                    site_name=None,
                    site_domain=None,
                    set_as_system_fqdn=True,
                )
        call_kwargs = mock_site_cls.objects.filter.return_value.update.call_args[1]
        assert call_kwargs.get("name") == "myfqdn.host"
        assert call_kwargs.get("domain") == "myfqdn.host"
