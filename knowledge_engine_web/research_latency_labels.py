"""Mirrors ask.html's JS `milliseconds()` helper for server-rendered fallbacks."""

from decimal import ROUND_HALF_UP, Decimal


def format_research_latency_ms(duration_ms: int | None) -> str:
    if duration_ms is None:
        return "not recorded"
    if duration_ms < 1000:
        return f"{duration_ms}ms"
    seconds = (Decimal(duration_ms) / Decimal(1000)).quantize(
        Decimal("0.1"), rounding=ROUND_HALF_UP
    )
    return f"{seconds}s"
