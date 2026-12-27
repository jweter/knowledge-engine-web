from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from knowledge_engine_web import unattended_worker as worker
from knowledge_engine_web.unattended_verification_contract import WorkerResultStatus


@pytest.mark.parametrize("check", [worker.run_browser_ask, worker.run_browser_e2e])
@pytest.mark.parametrize("fresh_report", [False, True])
def test_browser_worker_does_not_reuse_prior_evidence(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    check: Callable[[Path, Path, int], tuple[WorkerResultStatus, str, str | None]],
    fresh_report: bool,
) -> None:
    state_dir = tmp_path / "state"
    invocation = 0

    def fake_run_logged(command: list[str], **kwargs: object) -> tuple[int, float, bool]:
        nonlocal invocation
        invocation += 1
        junit = Path(
            next(
                arg.removeprefix("--junitxml=") for arg in command if arg.startswith("--junitxml=")
            )
        )
        env = kwargs["env"]
        assert isinstance(env, dict)
        screenshots = Path(env[worker.SCREENSHOT_DIR_ENV_VAR])
        if invocation == 1 or fresh_report:
            junit.parent.mkdir(parents=True, exist_ok=True)
            junit.write_text(
                '<testsuites><testsuite tests="2" failures="0" errors="0" skipped="0"/>'
                "</testsuites>",
                encoding="utf-8",
            )
        if invocation == 1:
            (screenshots / "prior.png").write_bytes(b"synthetic")
        return 0, 0.1, False

    monkeypatch.setattr(worker, "run_logged", fake_run_logged)
    first_status, first_summary, _ = check(tmp_path, state_dir, 30)
    assert first_status == "PASS"
    assert "Captured 1 screenshot(s)" in first_summary

    status, summary, failure = check(tmp_path, state_dir, 30)
    if fresh_report:
        assert status == "PASS"
        assert failure is None
    else:
        assert status == "ENVIRONMENT_FAILURE"
        assert failure == "ENVIRONMENT_FAILURE"
        assert "no readable JUnit report" in summary
    assert "Captured" not in summary
    assert len(list(state_dir.rglob("prior.png"))) == 1
