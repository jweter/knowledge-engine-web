"""Mirrors ask.html's JS `milliseconds()` helper for server-rendered fallbacks."""


def format_research_latency_ms(duration_ms: int | None) -> str:
    if duration_ms is None:
        return "not recorded"
    if duration_ms < 1000:
        return f"{duration_ms}ms"
    # Round milliseconds to tenths without depending on decimal context precision.
    seconds, tenth = divmod((duration_ms + 50) // 100, 10)
    return f"{seconds}.{tenth}s"
