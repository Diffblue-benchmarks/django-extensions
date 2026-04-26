import pytest
from django.core.exceptions import ValidationError

from django_extensions.validators import (
    HexValidator,
    NoControlCharactersValidator,
    NoWhitespaceValidator,
)


# NoControlCharactersValidator tests

class TestNoControlCharactersValidatorInit:
    def test_default_init(self):
        v = NoControlCharactersValidator()
        assert v.whitelist is None
        assert v.code == "no_control_characters"

    def test_custom_message(self):
        v = NoControlCharactersValidator(message="custom msg")
        assert v.message == "custom msg"

    def test_custom_code(self):
        v = NoControlCharactersValidator(code="custom_code")
        assert v.code == "custom_code"

    def test_custom_whitelist(self):
        v = NoControlCharactersValidator(whitelist=["\n"])
        assert v.whitelist == ["\n"]


class TestNoControlCharactersValidatorCall:
    def test_valid_string(self):
        v = NoControlCharactersValidator()
        v("hello world")  # should not raise

    def test_invalid_control_character(self):
        v = NoControlCharactersValidator()
        with pytest.raises(ValidationError):
            v("hello\nworld")

    def test_whitelist_allows_control_character(self):
        v = NoControlCharactersValidator(whitelist=["\n"])
        v("hello\nworld")  # should not raise

    def test_tab_raises(self):
        v = NoControlCharactersValidator()
        with pytest.raises(ValidationError):
            v("hello\tworld")

    def test_empty_string(self):
        v = NoControlCharactersValidator()
        v("")  # should not raise


class TestNoControlCharactersValidatorEq:
    def test_equal_validators(self):
        v1 = NoControlCharactersValidator()
        v2 = NoControlCharactersValidator()
        assert v1 == v2

    def test_not_equal_different_type(self):
        v1 = NoControlCharactersValidator()
        assert v1 != "not a validator"

    def test_not_equal_different_whitelist(self):
        v1 = NoControlCharactersValidator(whitelist=["\n"])
        v2 = NoControlCharactersValidator()
        assert v1 != v2


# NoWhitespaceValidator tests

class TestNoWhitespaceValidatorInit:
    def test_default_init(self):
        v = NoWhitespaceValidator()
        assert v.code == "no_whitespace"

    def test_custom_message(self):
        v = NoWhitespaceValidator(message="no spaces")
        assert v.message == "no spaces"

    def test_custom_code(self):
        v = NoWhitespaceValidator(code="my_code")
        assert v.code == "my_code"


class TestNoWhitespaceValidatorCall:
    def test_valid_string(self):
        v = NoWhitespaceValidator()
        v("hello")  # should not raise

    def test_leading_whitespace_raises(self):
        v = NoWhitespaceValidator()
        with pytest.raises(ValidationError):
            v(" hello")

    def test_trailing_whitespace_raises(self):
        v = NoWhitespaceValidator()
        with pytest.raises(ValidationError):
            v("hello ")

    def test_empty_string(self):
        v = NoWhitespaceValidator()
        v("")  # should not raise


class TestNoWhitespaceValidatorEq:
    def test_equal_validators(self):
        v1 = NoWhitespaceValidator()
        v2 = NoWhitespaceValidator()
        assert v1 == v2

    def test_not_equal_different_type(self):
        v1 = NoWhitespaceValidator()
        assert v1 != "not a validator"

    def test_not_equal_different_code(self):
        v1 = NoWhitespaceValidator(code="a")
        v2 = NoWhitespaceValidator(code="b")
        assert v1 != v2


# HexValidator tests

class TestHexValidatorInit:
    def test_default_init(self):
        v = HexValidator()
        assert v.length is None
        assert v.min_length is None
        assert v.max_length is None
        assert v.code == "hex_only"

    def test_with_length(self):
        v = HexValidator(length=4)
        assert v.length == 4

    def test_with_min_max(self):
        v = HexValidator(min_length=2, max_length=10)
        assert v.min_length == 2
        assert v.max_length == 10

    def test_custom_message(self):
        v = HexValidator(message="custom")
        assert v.message == "custom"

    def test_custom_code(self):
        v = HexValidator(code="my_hex")
        assert v.code == "my_hex"

    def test_default_message_from_messages(self):
        v = HexValidator()
        assert v.message == v.messages["invalid"]


class TestHexValidatorCall:
    def test_valid_hex(self):
        v = HexValidator()
        v("deadbeef")  # should not raise

    def test_invalid_hex_raises(self):
        v = HexValidator()
        with pytest.raises(ValidationError):
            v("zzzz")

    def test_wrong_length_raises(self):
        v = HexValidator(length=4)
        with pytest.raises(ValidationError):
            v("deadbeef")  # length 8 != 4

    def test_correct_length(self):
        v = HexValidator(length=8)
        v("deadbeef")  # should not raise

    def test_below_min_length_raises(self):
        v = HexValidator(min_length=10)
        with pytest.raises(ValidationError):
            v("dead")

    def test_above_max_length_raises(self):
        v = HexValidator(max_length=4)
        with pytest.raises(ValidationError):
            v("deadbeef")

    def test_within_min_max(self):
        v = HexValidator(min_length=2, max_length=10)
        v("deadbeef")  # should not raise


class TestHexValidatorEq:
    def test_equal_validators(self):
        v1 = HexValidator()
        v2 = HexValidator()
        assert v1 == v2

    def test_not_equal_different_type(self):
        v1 = HexValidator()
        assert v1 != "not a validator"

    def test_not_equal_different_code(self):
        v1 = HexValidator(code="a")
        v2 = HexValidator(code="b")
        assert v1 != v2
