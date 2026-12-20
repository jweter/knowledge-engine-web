from __future__ import annotations

from typing import Any

import pytest

from knowledge_engine_web.coverage_budget_messages import coverage_budget_message

NOTHING = "no acquisition budget exhaustion reported"


@pytest.mark.parametrize(
    ("args", "expected"),
    [
        # A truthy count wins over both other fields (JS branch order).
        ((3, None, None), "3 candidate(s) skipped because the acquisition budget was exhausted."),
        (
            (3, "no discovery leads", "acquisition CLI timed out"),
            "3 candidate(s) skipped because the acquisition budget was exhausted.",
        ),
        ((1, None, None), "1 candidate(s) skipped because the acquisition budget was exhausted."),
        # A falsy count falls through to the skipped reason.
        ((0, "no discovery leads", None), "acquisition plan not attempted -- no discovery leads"),
        (
            (None, "no discovery leads", "acquisition CLI timed out"),
            "acquisition plan not attempted -- no discovery leads",
        ),
        # Then to the error.
        (
            (None, None, "acquisition CLI timed out"),
            "acquisition plan failed -- acquisition CLI timed out",
        ),
        (("", "", "boom"), "acquisition plan failed -- boom"),
        # Nothing reported is stated explicitly.
        ((None, None, None), NOTHING),
        ((0, None, None), NOTHING),
        ((0, "", ""), NOTHING),
        ((0.0, "", ""), NOTHING),
        ((False, False, False), NOTHING),
    ],
)
def test_branch_order_matches_the_javascript_panel(
    args: tuple[Any, Any, Any], expected: str
) -> None:
    assert coverage_budget_message(*args) == expected


def test_nan_count_is_falsy_like_javascript() -> None:
    assert coverage_budget_message(float("nan"), None, None) == NOTHING


def test_whole_number_float_prints_like_a_javascript_number() -> None:
    assert coverage_budget_message(2.0, None, None).startswith("2 candidate(s)")


def test_bool_true_prints_like_a_javascript_boolean() -> None:
    assert coverage_budget_message(True, None, None).startswith("true candidate(s)")


@pytest.mark.parametrize("weird", [object(), [], {}, (), b"", -1, "0"])
def test_never_raises_for_unexpected_values(weird: object) -> None:
    assert isinstance(coverage_budget_message(weird, weird, weird), str)


def test_string_zero_is_truthy_like_javascript() -> None:
    assert coverage_budget_message("0", None, None) == (
        "0 candidate(s) skipped because the acquisition budget was exhausted."
    )


def test_structured_errors_do_not_fall_through_to_no_exhaustion() -> None:
    assert coverage_budget_message(0, None, {}) == "acquisition plan failed -- [object Object]"
    assert coverage_budget_message(0, [], "later") == "acquisition plan not attempted -- "
    assert coverage_budget_message(0, None, ["timeout", None, False]) == (
        "acquisition plan failed -- timeout,,false"
    )
