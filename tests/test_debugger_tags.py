"""
Tests for django_extensions.templatetags.debugger_tags module.
Covers the pdb filter.
"""
import pytest
from unittest.mock import patch

from django_extensions.templatetags.debugger_tags import pdb


class TestPdbFilter:
    """Tests for the pdb template filter."""

    def test_pdb_returns_object(self):
        obj = object()
        with patch("pdb.set_trace"):
            result = pdb(obj)
        assert result is obj

    def test_pdb_calls_set_trace(self):
        obj = "test value"
        with patch("pdb.set_trace") as mock_set_trace:
            pdb(obj)
        mock_set_trace.assert_called_once()

    def test_pdb_returns_none_when_obj_is_none(self):
        with patch("pdb.set_trace"):
            result = pdb(None)
        assert result is None
