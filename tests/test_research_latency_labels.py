from __future__ import annotations

from knowledge_engine_web.research_latency_labels import format_research_latency_ms


def test_none_maps_to_not_recorded() -> None:
    assert format_research_latency_ms(None) == "not recorded"


def test_zero_maps_to_integer_ms() -> None:
    assert format_research_latency_ms(0) == "0ms"


def test_negative_value_maps_to_integer_ms() -> None:
    assert format_research_latency_ms(-5) == "-5ms"


def test_value_below_1000_maps_to_integer_ms() -> None:
    assert format_research_latency_ms(999) == "999ms"


def test_1000_falls_on_seconds_side_of_boundary() -> None:
    assert format_research_latency_ms(1000) == "1.0s"


def test_value_above_1000_maps_to_seconds_with_one_decimal() -> None:
    assert format_research_latency_ms(1500) == "1.5s"


def test_rounding_uses_half_away_from_zero() -> None:
    assert format_research_latency_ms(1250) == "1.3s"
    assert format_research_latency_ms(1050) == "1.1s"


def test_large_value_formats_without_scientific_notation() -> None:
    assert format_research_latency_ms(123456) == "123.5s"


def test_function_never_raises_for_any_int_input() -> None:
    for value in (-(10**9), -1, 0, 1, 999, 1000, 1001, 10**9):
        format_research_latency_ms(value)


def test_large_duration_rounds_without_decimal_context_overflow() -> None:
    base = 10**32
    for offset, suffix in ((49, ".0s"), (50, ".1s"), (950, None)):
        expected = str(base) + suffix if suffix else str(base + 1) + ".0s"
        assert format_research_latency_ms(base * 1000 + offset) == expected
