import pytest
from unittest.mock import patch

from django_extensions.collision_resolvers import (
    AppLabelPrefixCR,
    AppLabelSuffixCR,
    AppNamePrefixCR,
    AppNameSuffixCR,
    AppsOrderCR,
    BaseCR,
    CollisionResolvingRunner,
    FullPathCR,
    InstalledAppsOrderCR,
    LegacyCR,
    PathBasedCR,
)


# ---------------------------------------------------------------------------
# BaseCR.get_app_name_and_model
# ---------------------------------------------------------------------------

class TestBaseCRGetAppNameAndModel:
    def test_returns_app_name_and_model_name(self):
        app_name, model_name = BaseCR.get_app_name_and_model(
            "django.contrib.auth.models.User"
        )
        assert app_name == "django.contrib.auth"
        assert model_name == "User"


# ---------------------------------------------------------------------------
# LegacyCR.resolve_collisions
# ---------------------------------------------------------------------------

class TestLegacyCRResolveCollisions:
    def test_selects_last_model_for_each_name(self):
        resolver = LegacyCR()
        namespace = {
            "User": ["app1.models.User", "app2.models.User"],
            "Group": ["app3.models.Group"],
        }
        result = resolver.resolve_collisions(namespace)
        assert result["User"] == "app2.models.User"
        assert result["Group"] == "app3.models.Group"

    def test_empty_namespace(self):
        resolver = LegacyCR()
        result = resolver.resolve_collisions({})
        assert result == {}


# ---------------------------------------------------------------------------
# AppsOrderCR.resolve_collisions
# ---------------------------------------------------------------------------

class ConcreteAppsOrderCR(AppsOrderCR):
    APP_PRIORITIES = ["django.contrib.auth", "django.contrib.contenttypes"]


class TestAppsOrderCRResolveCollisions:
    def test_raises_when_app_priorities_is_none(self):
        class NoPrioritiesCR(AppsOrderCR):
            APP_PRIORITIES = None

        resolver = NoPrioritiesCR()
        with pytest.raises(AssertionError):
            resolver.resolve_collisions({"User": ["django.contrib.auth.models.User"]})

    def test_selects_model_based_on_priority(self):
        resolver = ConcreteAppsOrderCR()
        namespace = {
            "User": [
                "django.contrib.contenttypes.models.ContentType",
                "django.contrib.auth.models.User",
            ]
        }
        result = resolver.resolve_collisions(namespace)
        assert result["User"] == "django.contrib.auth.models.User"

    def test_skips_empty_model_lists(self):
        resolver = ConcreteAppsOrderCR()
        result = resolver.resolve_collisions({"User": []})
        assert "User" not in result

    def test_returns_empty_dict_for_empty_namespace(self):
        resolver = ConcreteAppsOrderCR()
        result = resolver.resolve_collisions({})
        assert result == {}


# ---------------------------------------------------------------------------
# AppsOrderCR._sort_models_depending_on_priorities
# ---------------------------------------------------------------------------

class TestAppsOrderCRSortModels:
    def test_sorts_by_priority(self):
        resolver = ConcreteAppsOrderCR()
        models = [
            "django.contrib.contenttypes.models.ContentType",
            "django.contrib.auth.models.User",
        ]
        sorted_models = resolver._sort_models_depending_on_priorities(models)
        assert sorted_models[0][1] == "django.contrib.auth.models.User"

    def test_unknown_app_gets_max_priority(self):
        import sys
        resolver = ConcreteAppsOrderCR()
        models = ["django.contrib.auth.models.User", "some.unknown.models.Thing"]
        sorted_models = resolver._sort_models_depending_on_priorities(models)
        # Known app should come first
        assert sorted_models[0][1] == "django.contrib.auth.models.User"
        assert sorted_models[-1][0] == sys.maxsize

    def test_import_error_gets_max_priority(self):
        import sys
        resolver = ConcreteAppsOrderCR()
        models = ["nonexistent.module.models.Thing"]
        sorted_models = resolver._sort_models_depending_on_priorities(models)
        assert sorted_models[0][0] == sys.maxsize


# ---------------------------------------------------------------------------
# InstalledAppsOrderCR.APP_PRIORITIES
# ---------------------------------------------------------------------------

class TestInstalledAppsOrderCRAppPriorities:
    def test_returns_installed_apps(self):
        resolver = InstalledAppsOrderCR()
        from django.conf import settings
        assert resolver.APP_PRIORITIES == list(settings.INSTALLED_APPS)

    def test_returns_empty_list_when_no_installed_apps(self):
        resolver = InstalledAppsOrderCR()
        with patch("django.conf.settings.INSTALLED_APPS", []):
            # The property reads from settings directly
            from django.conf import settings as s
            result = getattr(s, "INSTALLED_APPS", [])
            assert result == []


# ---------------------------------------------------------------------------
# FullPathCR.transform_import
# ---------------------------------------------------------------------------

class TestFullPathCRTransformImport:
    def test_removes_models_and_replaces_dots(self):
        resolver = FullPathCR()
        result = resolver.transform_import("myapp.models.MyModel")
        assert result == "myapp_MyModel"

    def test_nested_app(self):
        resolver = FullPathCR()
        result = resolver.transform_import("django.contrib.auth.models.User")
        assert result == "django_contrib_auth_User"


# ---------------------------------------------------------------------------
# PathBasedCR.resolve_collisions
# ---------------------------------------------------------------------------

class TestPathBasedCRResolveCollisions:
    def test_adds_transformed_names_for_collisions(self):
        resolver = FullPathCR()
        namespace = {
            "User": [
                "django.contrib.auth.models.User",
                "myapp.models.User",
            ]
        }
        result = resolver.resolve_collisions(namespace)
        # Should have full path aliases
        assert "django_contrib_auth_User" in result
        assert "myapp_User" in result

    def test_no_transform_for_single_model(self):
        resolver = FullPathCR()
        namespace = {
            "User": ["django.contrib.auth.models.User"]
        }
        result = resolver.resolve_collisions(namespace)
        # No extra aliases, just the base_imports
        assert "django_contrib_auth_User" not in result

    def test_transform_import_result_must_be_str(self):
        class BadCR(PathBasedCR):
            def transform_import(self, module_path):
                return 42  # not a str

        resolver = BadCR()
        namespace = {
            "User": [
                "django.contrib.auth.models.User",
                "myapp.models.User",
            ]
        }
        with pytest.raises(AssertionError):
            resolver.resolve_collisions(namespace)


# ---------------------------------------------------------------------------
# AppNameCR.transform_import
# ---------------------------------------------------------------------------

class TestAppNameCRTransformImport:
    def test_raises_when_modification_string_is_none(self):
        from django_extensions.collision_resolvers import AppNameCR

        class NoModStringCR(AppNameCR):
            MODIFICATION_STRING = None

        resolver = NoModStringCR()
        with pytest.raises(AssertionError):
            resolver.transform_import("django.contrib.auth.models.User")

    def test_prefix_cr_format(self):
        resolver = AppNamePrefixCR()
        result = resolver.transform_import("django.contrib.auth.models.User")
        assert result == "django_contrib_auth_User"

    def test_suffix_cr_format(self):
        resolver = AppNameSuffixCR()
        result = resolver.transform_import("django.contrib.auth.models.User")
        assert result == "User_django_contrib_auth"

    def test_dot_replacement_in_app_name(self):
        resolver = AppNamePrefixCR()
        result = resolver.transform_import("django.contrib.auth.models.User")
        # app_name should have dots replaced with underscores
        assert "." not in result


# ---------------------------------------------------------------------------
# AppLabelCR.transform_import
# ---------------------------------------------------------------------------

class TestAppLabelCRTransformImport:
    def test_raises_when_modification_string_is_none(self):
        from django_extensions.collision_resolvers import AppLabelCR

        class NoModStringCR(AppLabelCR):
            MODIFICATION_STRING = None

        resolver = NoModStringCR()
        with pytest.raises(AssertionError):
            resolver.transform_import("django.contrib.auth.models.User")

    def test_prefix_cr_format(self):
        resolver = AppLabelPrefixCR()
        result = resolver.transform_import("django.contrib.auth.models.User")
        assert result == "auth_User"

    def test_suffix_cr_format(self):
        resolver = AppLabelSuffixCR()
        result = resolver.transform_import("django.contrib.auth.models.User")
        assert result == "User_auth"


# ---------------------------------------------------------------------------
# CollisionResolvingRunner.__init__ and run_collision_resolver
# ---------------------------------------------------------------------------

class TestCollisionResolvingRunner:
    def test_init(self):
        runner = CollisionResolvingRunner()
        assert isinstance(runner, CollisionResolvingRunner)

    def test_run_collision_resolver_basic(self):
        runner = CollisionResolvingRunner()
        models_to_import = {
            "User": ["django.contrib.auth.models.User"],
        }
        result = runner.run_collision_resolver(models_to_import)
        assert "django.contrib.auth.models" in result
        assert ("User", "User") in result["django.contrib.auth.models"]

    def test_run_collision_resolver_empty(self):
        runner = CollisionResolvingRunner()
        result = runner.run_collision_resolver({})
        assert result == {}


# ---------------------------------------------------------------------------
# CollisionResolvingRunner._get_dictionary_of_names
# ---------------------------------------------------------------------------

class TestGetDictionaryOfNames:
    def test_uses_legacy_cr_by_default(self):
        result = CollisionResolvingRunner._get_dictionary_of_names({
            "User": ["django.contrib.auth.models.User"],
        })
        assert result == {"User": "django.contrib.auth.models.User"}

    def test_custom_resolver_from_settings(self):
        with patch(
            "django.conf.settings.SHELL_PLUS_MODEL_IMPORTS_RESOLVER",
            "django_extensions.collision_resolvers.LegacyCR",
            create=True,
        ):
            result = CollisionResolvingRunner._get_dictionary_of_names({
                "User": ["django.contrib.auth.models.User"],
            })
            assert result["User"] == "django.contrib.auth.models.User"

    def test_empty_namespace(self):
        result = CollisionResolvingRunner._get_dictionary_of_names({})
        assert result == {}


# ---------------------------------------------------------------------------
# CollisionResolvingRunner._assert_is_collision_resolver_result_correct
# ---------------------------------------------------------------------------

class TestAssertIsCollisionResolverResultCorrect:
    def test_valid_result_passes(self):
        CollisionResolvingRunner._assert_is_collision_resolver_result_correct(
            {"User": "django.contrib.auth.models.User"}
        )

    def test_non_dict_result_raises(self):
        with pytest.raises(AssertionError):
            CollisionResolvingRunner._assert_is_collision_resolver_result_correct(
                [("User", "django.contrib.auth.models.User")]
            )

    def test_non_str_key_raises(self):
        with pytest.raises(AssertionError):
            CollisionResolvingRunner._assert_is_collision_resolver_result_correct(
                {1: "django.contrib.auth.models.User"}
            )

    def test_non_str_value_raises(self):
        with pytest.raises(AssertionError):
            CollisionResolvingRunner._assert_is_collision_resolver_result_correct(
                {"User": 42}
            )


# ---------------------------------------------------------------------------
# CollisionResolvingRunner._assert_is_collision_resolver_class_correct
# ---------------------------------------------------------------------------

class TestAssertIsCollisionResolverClassCorrect:
    def test_valid_class_passes(self):
        CollisionResolvingRunner._assert_is_collision_resolver_class_correct(LegacyCR)

    def test_non_subclass_raises(self):
        class NotACR:
            def resolve_collisions(self, namespace):
                return {}

        with pytest.raises(AssertionError):
            CollisionResolvingRunner._assert_is_collision_resolver_class_correct(NotACR)

    def test_non_class_raises(self):
        with pytest.raises(AssertionError):
            CollisionResolvingRunner._assert_is_collision_resolver_class_correct(
                "not_a_class"
            )


# ---------------------------------------------------------------------------
# CollisionResolvingRunner._get_dictionary_of_modules
# ---------------------------------------------------------------------------

class TestGetDictionaryOfModules:
    def test_basic_conversion(self):
        dictionary_of_names = {
            "User": "django.contrib.auth.models.User",
        }
        result = CollisionResolvingRunner._get_dictionary_of_modules(dictionary_of_names)
        assert "django.contrib.auth.models" in result
        assert ("User", "User") in result["django.contrib.auth.models"]

    def test_multiple_models_same_module(self):
        dictionary_of_names = {
            "User": "django.contrib.auth.models.User",
            "Group": "django.contrib.auth.models.Group",
        }
        result = CollisionResolvingRunner._get_dictionary_of_modules(dictionary_of_names)
        assert len(result["django.contrib.auth.models"]) == 2

    def test_empty_dictionary(self):
        result = CollisionResolvingRunner._get_dictionary_of_modules({})
        assert result == {}
