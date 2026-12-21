"""Exercise the actual Ask polling script with synthetic durable job payloads.

No Research worker, provider, model, or network service is needed.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import Page, Route, expect

pytestmark = pytest.mark.browser_e2e

_SESSION = "fixture-session"
_ORIGIN = "https://research-fixture.invalid"
_STAGE = {
    "label": "Acquiring eligible sources",
    "history": [
        {"label": "Searching indexed evidence", "elapsed_ms": 10},
        {"label": "Acquiring eligible sources", "elapsed_ms": 20},
    ],
}


def _running() -> dict[str, object]:
    return {"job_status": "running", "terminal": False, "current_stage": _STAGE}


def _open_polling_page(page: Page, response: dict[str, object]) -> None:
    # The actual session section is static apart from its session identity.
    # Use the real inline script and markup, leaving upstream evidence and
    # Research worker behavior out of this presentation-only regression.
    template = (
        Path(__file__).parents[1] / "knowledge_engine_web" / "templates" / "ask.html"
    ).read_text(encoding="utf-8")
    start = template.index(
        '<section class="ask-result-card ask-synthesis" id="async-research-session"'
    )
    end = template.index("</section>", start) + len("</section>")
    section = template[start:end].replace("{{ research_job_session_id }}", _SESSION)
    script = template.rsplit("<script>", 1)[1].split("</script>", 1)[0]

    def handle(route: Route) -> None:
        path = urlsplit(route.request.url).path
        if path == "/ask":
            route.fulfill(body=f"{section}<script>{script}</script>", content_type="text/html")
        elif path == f"/ask/session/{_SESSION}":
            route.fulfill(
                status=503 if response.get("unavailable") else 200,
                body=json.dumps(response),
                content_type="application/json",
            )
        else:
            route.fulfill(status=404, body="Not found")

    page.route(f"{_ORIGIN}/**", handle)
    page.goto(f"{_ORIGIN}/ask")


@pytest.mark.parametrize(
    ("job_update", "message", "has_result"),
    [
        (
            {"terminal": True, "job_status": "failed", "visitor_error": "Worker failed."},
            "Research session ended without a displayable result.",
            False,
        ),
        (
            {"interrupted": True, "visitor_error": "Worker restarted."},
            "Research session interrupted.",
            False,
        ),
        (
            {"terminal": True, "job_status": "completed", "result": {"narrative": "Unreleased"}},
            "Bounded research completed.",
            True,
        ),
        (
            {"terminal": True, "job_status": "completed"},
            "Research session ended without a displayable result.",
            False,
        ),
    ],
)
def test_terminal_or_interrupted_poll_does_not_announce_running(
    page: Page, job_update: dict[str, object], message: str, has_result: bool
) -> None:
    response = _running()
    response.update(job_update)
    _open_polling_page(page, response)

    expect(page.locator("#async-research-progress")).to_have_text(message)
    history = page.locator("#async-research-stage-history")
    expect(history.locator("li")).to_have_count(2)
    expect(history.locator('[aria-current="step"]')).to_have_count(0)
    expect(page.get_by_text("Research session running", exact=True)).to_have_count(0)
    if has_result:
        expect(page.locator("#async-research-result")).to_be_visible()
        expect(page.locator("#async-research-error")).to_be_hidden()
    else:
        expect(page.locator("#async-research-result")).to_be_hidden()
        expect(page.locator("#async-research-error")).to_be_visible()


def test_unreachable_poll_clears_active_stage_until_status_recovers(page: Page) -> None:
    response = _running()
    _open_polling_page(page, response)

    progress = page.locator("#async-research-progress")
    history = page.locator("#async-research-stage-history")
    current = history.locator('[aria-current="step"]')
    expect(progress).to_have_text(re.compile("Now: Acquiring eligible sources"))
    expect(current).to_have_count(1)

    response["unavailable"] = True
    expect(progress).to_have_text("Research status is temporarily unavailable. Retrying...")
    expect(history.locator("li")).to_have_count(2)
    expect(current).to_have_count(0)

    response["unavailable"] = False
    expect(progress).to_have_text(re.compile("Now: Acquiring eligible sources"))
    expect(current).to_have_count(1)

    response.update({"terminal": True, "job_status": "failed"})
    expect(progress).to_have_text("Research session ended without a displayable result.")
    expect(current).to_have_count(0)
    expect(page.locator("#async-research-error")).to_be_visible()


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        (
            "online_evidence_only",
            "This is a partial result from content-checked online evidence, not a synthesized "
            "answer from the local indexed corpus. See the cited sources and coverage "
            "limitations in the Research Report.",
        ),
        (
            "local_corpus",
            "This is a grounded partial answer from indexed evidence. Additional discovered "
            "leads did not become the evidence used for this answer.",
        ),
        (
            None,
            "This is a partial research result. The evidence source is unknown; consult the "
            "available provenance and limitations.",
        ),
        (
            "future_source",
            "This is a partial research result. The evidence source is unknown; consult the "
            "available provenance and limitations.",
        ),
    ],
)
def test_partial_result_explanation_matches_its_evidence_source(
    page: Page, source: str | None, expected: str
) -> None:
    response = {
        "terminal": True,
        "job_status": "completed",
        "result": {
            "research_state": "partial_answer",
            "evidence_source": source,
            "narrative_releaseable": False,
        },
    }
    _open_polling_page(page, response)

    expect(page.locator("#async-research-result")).to_be_visible()
    expect(page.locator("#async-research-state-explanation")).to_have_text(expected)
