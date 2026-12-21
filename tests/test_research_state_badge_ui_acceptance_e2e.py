"""Browser E2E acceptance: a visitor actually *sees* the mapped research-state
badge and evidence-source label, not just that the underlying JSON payload for
a completed async Research job contains them.

This drives the real ``/ask`` form submission through to a terminal async
Research session with only the external ``ke`` executable replaced by a
deterministic fake -- the same fake-Core-CLI contract proven against the real
online-evidence-only fallback path in ``tests/test_ask_online_fallback_acceptance.py``
-- then reads the rendered DOM that ``ask.html``'s polling script
(``renderResult``) produces from ``research_state_badge_label`` /
``research_state_badge_css_class`` / ``evidence_source_label``.
"""

from __future__ import annotations

import os
import stat
import subprocess
import sys
import textwrap
from collections.abc import Iterator
from pathlib import Path

import pytest
from playwright.sync_api import Page

from tests._browser_e2e_support import (
    free_port,
    isolated_server_env,
    seed_fixture_data,
    wait_until_serving,
)

pytestmark = pytest.mark.browser_e2e

QUESTION = "Does caffeine raise blood pressure?"

FAKE_KE = textwrap.dedent(
    """\
    #!{python}
    import hashlib, json, sys
    from pathlib import Path

    args = sys.argv[1:]

    def opt(name):
        return args[args.index(name) + 1]

    if args[0] == "online-research":
        cache, out = Path(opt("--cache-dir")), Path(opt("--output"))
        ledger = Path(opt("--ledger-root"))
        cache.mkdir(parents=True)
        ledger.mkdir(parents=True)
        (ledger / "run.sqlite3").write_bytes(b"ledger")
        text = "Caffeine raised systolic pressure by 8 mmHg in a small trial. No long-term data."
        digest = hashlib.sha256(text.encode()).hexdigest()
        (cache / (digest + ".txt")).write_text(text)
        quote = "raised systolic pressure by 8 mmHg"
        start = text.index(quote)
        material = "src-1\\n" + str(start) + "\\n" + quote
        excerpt_id = "src-1#" + hashlib.sha256(material.encode()).hexdigest()[:12]
        bundle = {{
            "schema": "ke-online-evidence/v1",
            "question": "Does caffeine raise blood pressure?",
            "sources": [
                {{"source_id": "src-1", "url": "https://example.org/trial", "provider": "pubmed",
                  "retrieved_at": "2026-11-16T12:00:00+00:00", "status": "retrieved",
                  "content_sha256": digest, "failure_reason": None, "title": "Caffeine trial"}},
                {{"source_id": "src-2", "url": "https://example.org/review", "provider": "crossref",
                  "retrieved_at": "2026-11-16T12:00:01+00:00", "status": "unavailable",
                  "content_sha256": None, "failure_reason": "provider timed out", "title": None}},
            ],
            "excerpts": [{{"excerpt_id": excerpt_id, "source_id": "src-1", "text": quote,
                           "char_start": start, "char_end": start + len(quote)}}],
            "claims": [{{"claim_id": "c1", "text": "Caffeine acutely raises blood pressure.",
                         "status": "supported",
                         "citations": [{{"excerpt_id": excerpt_id, "stance": "supports"}}]}}],
        }}
        out.write_text(json.dumps(bundle))
        out.with_name(out.name + ".discovery.json").write_text(
            json.dumps({{"search_run_id": "run-badge-ui-acceptance", "bundle": out.name}}))
        sys.exit(0)
    if args[0] == "online-evidence-validate":
        sys.exit(0)
    sys.exit(2)
    """
)


@pytest.fixture
def live_app_with_async_online_fallback(tmp_path: Path) -> Iterator[str]:
    """Real Web app, real async Research job executor, real online-evidence-only
    fallback -- with no local corpus/Ollama model configured and only the external
    `ke` executable replaced by the deterministic fake above. A completed job on
    this fixture always lands on `research_state="partial_answer"` (one source
    unavailable) and `evidence_source="online_evidence_only"` (no local model).
    """
    _, evidence_path = seed_fixture_data(tmp_path)
    fake = tmp_path / "ke"
    fake.write_text(FAKE_KE.format(python=sys.executable))
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    if os.name == "nt":
        # Windows cannot execute a shebang script directly -- see the identical
        # allowance in tests/test_ask_online_fallback_acceptance.py.
        script, fake = fake, tmp_path / "ke.cmd"
        fake.write_text(f'@"{sys.executable}" "{script}" %*\r\n')

    port = free_port()
    base_url = f"http://127.0.0.1:{port}"
    env = isolated_server_env(tmp_path, evidence_path, port)
    env.update(
        {
            "KE_WEB_ASYNC_RESEARCH_ENABLED": "true",
            "KE_WEB_ONLINE_EVIDENCE_ENABLED": "true",
            "KE_WEB_KE_EXECUTABLE": str(fake),
        }
    )
    process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "knowledge_engine_web.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
        ],
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    try:
        wait_until_serving(base_url, process)
        yield base_url
    finally:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=10)


def _ask(page: Page, base: str) -> None:
    page.goto(base + "/ask")
    page.fill("#q", QUESTION)
    page.click("#ask-submit")


def test_visitor_sees_mapped_research_state_badge_and_evidence_source_label(
    page: Page, live_app_with_async_online_fallback: str
) -> None:
    _ask(page, live_app_with_async_online_fallback)

    page.locator("#async-research-result").wait_for(state="visible")

    badge = page.locator("#async-research-state")
    assert badge.inner_text() == "Partial answer"
    assert "is-partial" in (badge.get_attribute("class") or "").split()

    evidence_source = page.locator("#async-research-evidence-source")
    assert evidence_source.inner_text() == "Online evidence only (no local corpus)"
    assert page.locator("#async-research-state-explanation").inner_text() == (
        "This is a partial result from content-checked online evidence, not a synthesized "
        "answer from the local indexed corpus. See the cited sources and coverage "
        "limitations in the Research Report."
    )
