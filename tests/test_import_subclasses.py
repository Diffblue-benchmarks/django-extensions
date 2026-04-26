import pytest
from unittest.mock import patch

from django_extensions.import_subclasses import SubclassesFinder


class TestSubclassesFinderInit:
    def test_init_with_class_objects(self):
        finder = SubclassesFinder([int, str])
        assert finder.base_classes == [int, str]

    def test_init_with_string_class_path(self):
        from django.db.models import Model
        finder = SubclassesFinder(["django.db.models.Model"])
        assert finder.base_classes == [Model]

    def test_init_with_mixed_string_and_class(self):
        from django.db.models import Model
        finder = SubclassesFinder(["django.db.models.Model", int])
        assert finder.base_classes == [Model, int]

    def test_init_empty(self):
        finder = SubclassesFinder([])
        assert finder.base_classes == []


class TestSubclassesFinderShouldBeImported:
    def test_returns_true_for_subclass(self):
        finder = SubclassesFinder([int])
        assert finder._should_be_imported(("bool", bool)) is True

    def test_returns_false_for_non_subclass(self):
        finder = SubclassesFinder([int])
        assert finder._should_be_imported(("str", str)) is False

    def test_returns_true_for_exact_base_class(self):
        finder = SubclassesFinder([int])
        assert finder._should_be_imported(("int", int)) is True

    def test_returns_false_with_no_base_classes(self):
        finder = SubclassesFinder([])
        assert finder._should_be_imported(("int", int)) is False

    def test_returns_true_when_any_base_class_matches(self):
        finder = SubclassesFinder([str, int])
        assert finder._should_be_imported(("bool", bool)) is True


class TestSubclassesFinderCollectSubclasses:
    def test_collect_subclasses_empty_packages(self, settings):
        settings.BASE_DIR = "/fake/path"
        finder = SubclassesFinder([int])
        with patch("django_extensions.import_subclasses.walk_packages", return_value=[]):
            result = finder.collect_subclasses()
        assert result == {}

    def test_collect_subclasses_skips_module_with_no_matches(self, settings):
        settings.BASE_DIR = "/fake/path"
        finder = SubclassesFinder([int])
        mock_packages = [(None, "some_module", False)]
        with patch("django_extensions.import_subclasses.walk_packages", return_value=mock_packages):
            with patch.object(finder, "_collect_classes_from_module", return_value=[]):
                result = finder.collect_subclasses()
        assert result == {}

    def test_collect_subclasses_includes_module_with_matches(self, settings):
        settings.BASE_DIR = "/fake/path"
        finder = SubclassesFinder([int])
        mock_packages = [(None, "some_module", False)]
        with patch("django_extensions.import_subclasses.walk_packages", return_value=mock_packages):
            with patch.object(finder, "_collect_classes_from_module", return_value=[("MyInt", "MyInt")]):
                result = finder.collect_subclasses()
        assert result == {"some_module": [("MyInt", "MyInt")]}

    def test_collect_subclasses_multiple_modules(self, settings):
        settings.BASE_DIR = "/fake/path"
        finder = SubclassesFinder([int])
        mock_packages = [
            (None, "mod_a", False),
            (None, "mod_b", False),
            (None, "mod_c", False),
        ]
        side_effects = [
            [("ClassA", "ClassA")],
            [],
            [("ClassC", "ClassC")],
        ]
        with patch("django_extensions.import_subclasses.walk_packages", return_value=mock_packages):
            with patch.object(finder, "_collect_classes_from_module", side_effect=side_effects):
                result = finder.collect_subclasses()
        assert result == {
            "mod_a": [("ClassA", "ClassA")],
            "mod_c": [("ClassC", "ClassC")],
        }


class TestSubclassesFinderCollectClassesFromModule:
    def test_returns_empty_for_blacklisted_module(self, settings):
        settings.SHELL_PLUS_SUBCLASSES_IMPORT_MODULES_BLACKLIST = ["django.contrib"]
        finder = SubclassesFinder([object])
        result = finder._collect_classes_from_module("django.contrib.auth")
        assert result == []

    def test_blacklist_exact_match_prefix(self, settings):
        settings.SHELL_PLUS_SUBCLASSES_IMPORT_MODULES_BLACKLIST = ["myapp"]
        finder = SubclassesFinder([object])
        result = finder._collect_classes_from_module("myapp.models")
        assert result == []

    def test_non_blacklisted_module_is_not_excluded(self, settings):
        settings.SHELL_PLUS_SUBCLASSES_IMPORT_MODULES_BLACKLIST = ["other_app"]
        finder = SubclassesFinder([object])
        result = finder._collect_classes_from_module("django_extensions.import_subclasses")
        assert ("SubclassesFinder", "SubclassesFinder") in result

    def test_returns_classes_matching_base_class(self, settings):
        settings.SHELL_PLUS_SUBCLASSES_IMPORT_MODULES_BLACKLIST = []
        finder = SubclassesFinder([object])
        result = finder._collect_classes_from_module("django_extensions.import_subclasses")
        assert ("SubclassesFinder", "SubclassesFinder") in result

    def test_returns_empty_when_no_matching_subclasses(self, settings):
        settings.SHELL_PLUS_SUBCLASSES_IMPORT_MODULES_BLACKLIST = []
        # SubclassesFinder is not a subclass of int
        finder = SubclassesFinder([int])
        result = finder._collect_classes_from_module("django_extensions.import_subclasses")
        assert result == []

    def test_no_blacklist_setting_defaults_to_empty(self):
        # SHELL_PLUS_SUBCLASSES_IMPORT_MODULES_BLACKLIST not set — uses getattr default []
        from django.conf import settings as django_settings
        if hasattr(django_settings, "SHELL_PLUS_SUBCLASSES_IMPORT_MODULES_BLACKLIST"):
            pytest.skip("Setting already present; skip default test")
        finder = SubclassesFinder([int])
        result = finder._collect_classes_from_module("django_extensions.import_subclasses")
        assert result == []
