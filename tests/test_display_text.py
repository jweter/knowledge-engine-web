from __future__ import annotations

from typing import Any

from knowledge_engine_web.display_text import display_text


def test_none_maps_to_default_fallback() -> None:
    assert display_text(None) == "not available"


def test_empty_string_maps_to_default_fallback() -> None:
    assert display_text("") == "not available"


def test_none_maps_to_custom_fallback() -> None:
    assert display_text(None, "none reported") == "none reported"


def test_empty_string_maps_to_custom_fallback() -> None:
    assert display_text("", "none reported") == "none reported"


def test_zero_is_stringified_not_replaced() -> None:
    assert display_text(0) == "0"


def test_false_is_stringified_not_replaced() -> None:
    assert display_text(False) == "False"


def test_whitespace_only_string_is_returned_unchanged() -> None:
    assert display_text("   ") == "   "


def test_ordinary_string_is_returned_unchanged() -> None:
    assert display_text("Researched answer") == "Researched answer"


def test_non_string_value_is_stringified() -> None:
    assert display_text(3.5) == "3.5"


def test_function_never_raises_for_assorted_values() -> None:
    values: tuple[Any, ...] = (None, "", 0, False, "   ", "x", [], {}, 3.5)
    for value in values:
        display_text(value)
