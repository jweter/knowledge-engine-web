# Research Report v1 — Web Experience Contract

## Owner-approved architecture (2026-10-25)

The default Ask/Research Report flow must accept one user question and orchestrate local processing with online, on-demand source retrieval. It must not require a pre-ingested local corpus or large persistent local document storage. Preserve the existing answer-first, evidence-inspection, and progressive-report contracts. See `docs/OWNER_APPROVED_ROADMAP_2026-10-25.md`.


Status: active roadmap contract  
Date: 2026-08-31  
Parent product contract: `knowledge-engine-core/docs/roadmap/research_report_v1.md`

## Goal

The Ask page must make a Knowledge Engine research result **immediately understandable without hiding the evidence machinery that makes it trustworthy**.

The product target is:

> A researcher gets the answer quickly, then can inspect exactly how the answer was built.

The Web layer must not force a choice between readability and auditability.

## Two-layer presentation

### Layer 1 — Answer first

Default view should prioritize:

1. **Bottom line** — direct answer in concise prose.
2. **Conclusion matrix** — major sub-questions, conclusion, and certainty.
3. **Evidence-weighted explanation** — readable narrative tied to citations.
4. **Missing evidence / key limitation** — visible without expanding a diagnostics panel.
5. **Practical interpretation** — only when supported by the report contract.

Pipeline internals must not crowd out the answer.

### Layer 2 — Evidence and methodology

An expandable or secondary view should expose:

- claim-to-source citations;
- EvidenceRecord provenance;
- indexed-before-run vs acquired-during-run evidence;
- direct vs indirect evidence;
- supporting vs null/contradictory evidence;
- population, exposure/intervention, dose, duration, comparator, measurement method, effect size, confidence interval, study design, and limitations where available;
- provider coverage and degraded providers;
- acquisition/extraction funnel and failure reasons;
- missing direct evidence;
- certainty rationale;
- durable research-session identity and research state.

This layer is not a debug console. It is the researcher's audit trail.

Implementation status: the Web renderer now has an expandable Layer-2 audit surface driven only by the existing structured `ResearchReport` contract. It exposes conclusion-level supporting and null/contradictory EvidenceRecord IDs, directness, direct/indirect summaries, indexed-vs-new provenance, provider coverage/degradation/status, limitations/missing evidence, and durable session/state identity. Each EvidenceRecord ID in conclusion relationships and provenance lists now links to Web's existing authoritative `/claims/{evidence_record_id}` detail route, where the stored evidence record, paper citation, DOI/source navigation, concepts, relationship edges, and deterministic Evidence Intelligence can be inspected without fabricating source metadata in the report renderer. Richer inline study-detail composition remains follow-up work where the authoritative detail surface lacks a requested study attribute.

## Progressive research behavior

Long research runs must remain useful while work continues.

Required behavior:

- show the first deterministic state immediately;
- never turn an initial indexed miss into a final `no papers found` outcome while bounded research is still eligible;
- show durable completed stages without inventing a percent complete;
- render a bounded partial answer when validated evidence already supports one;
- preserve the same session identity as research deepens;
- make provider degradation and incomplete coverage visible without blanking the whole answer when usable grounded evidence exists;
- replace the running view with the verified final report only after AI's release gates pass.

## Monster Energy acceptance case

The deployed Ask page must pass the `monster-energy-bp-one-year` golden case.

The Layer-1 answer must make these distinctions visible without requiring the user to open methodology:

- acute post-consumption BP effect;
- chronic/baseline BP evidence;
- incident hypertension evidence;
- measurement artifact from recent caffeine;
- Zero Ultra vs Original Monster;
- whether direct approximately one-year evidence was found;
- certainty for each conclusion.

The Layer-2 view must make visible:

- direct Monster vs broader energy-drink vs caffeine/coffee/soda evidence;
- positive and null/counter-evidence;
- source-level study details and limitations;
- provider coverage/degradation;
- newly acquired vs previously indexed evidence;
- missing-evidence disclosure.

## UX acceptance criteria

Research Report v1 fails if:

1. the user must inspect pipeline details before learning the answer;
2. the primary answer is materially harder to understand than a strong scholarly-assistant baseline;
3. acute/chronic/incident-hypertension conclusions are visually collapsed;
4. certainty is shown without the reason being inspectable;
5. citations do not resolve to source/evidence detail;
6. direct and indirect evidence are visually indistinguishable;
7. a missing one-year direct study is buried or omitted;
8. null/contradictory evidence is not accessible;
9. research progress implies a stage succeeded before durable AI/Core state says it did;
10. provider or extraction degradation that changes interpretation is hidden.

## Roadmap priority

Until the Monster benchmark passes on the deployed Ask path, prioritize:

1. render AI's structured Research Report contract;
2. answer-first Layer-1 composition;
3. conclusion/certainty matrix;
4. evidence/methodology Layer-2 inspection;
5. source-level directness and counter-evidence presentation;
6. durable long-running session/polling experience;
7. end-to-end Monster acceptance run;
8. cross-domain golden cases and polish.

Decorative UI work should not outrank these requirements.

## Related work

- #86 — General Question Research Loop v1 research-state UI and provenance
- #93 — progressive research UX
- `docs/general_question_research_loop_v1.md`
- `docs/federated_discovery_transparency_roadmap.md`

## Incremental Web online-evidence preview (2026-11-02)

A separately guarded, opt-in API preview can expose AI/Core content-checked
online retrieval without a local indexed corpus or Ollama. It is deliberately
not a ResearchReport: no synthesis, conclusion matrix, certainty grading,
durable provider ledger, progressive session, or Monster Product Reality has
been demonstrated. The default Ask route is unchanged until full acceptance.

The preview response also includes a deterministic `source_status_summary`
(counts by returned-source status and observed provider). Its scope is
explicitly **returned sources only**, not exhaustive provider-search coverage,
scientific certainty, or Research Report completion. Unavailable, failed, and
not-permitted sources remain visible instead of being counted as evidence.

## One-question online evidence page (2026-11-06)

`GET /research/online` renders a one-question UI over the guarded
`POST /research/online-evidence` preview: progress text, returned sources
(provider, status, hash, failure reasons), claims with excerpt citations linked
to their source cards, and the returned-sources-only status summary. Hidden
with an "unavailable" notice unless `online_evidence_enabled`. Still retrieval
only: no synthesis, certainty grading, or Research Report; default Ask is
unchanged. Remaining: real online-source Product Reality acceptance (roadmap
slice 3) and AI synthesis.

## Run stages on the online evidence page (2026-11-08)

`POST /research/online-evidence` now returns `stages`: the stages that actually
ran (`discovery_retrieval_validation`, `deterministic_analysis`) with `status`
and measured `elapsed_ms`. Core exposes discovery, retrieval and validation as
one blocking run, so Web does not fabricate finer-grained live progress; while
waiting the page shows only a real elapsed-time counter and states that stage
detail arrives when the run finishes. Temporary retrieval data lives in a
`TemporaryDirectory` inside the AI client call and is removed on success or
failure. Still retrieval only: remaining debt is live per-stage progress (needs
a Core/AI progress contract), AI synthesis, and Product Reality acceptance.

## Default `/ask` falls back to online-evidence-only when the local path is unavailable (2026-11-15)

`/ask`'s real Research job path (`research_jobs._execute_research_job`) now
implements the owner-approved 2026-10-25 architecture's "must not require a
pre-ingested local corpus" requirement for the one case it previously left
unhandled: a deployment with no local corpus/Ollama configured. When the
complete local-corpus/Ollama Research Copilot path raises
`AIOrchestrationError` (including the static "unavailable on this deployment"
case) and `online_evidence_enabled` is on, Web now calls AI's
`run_online_research_question()` -- the deterministic online-evidence
`ResearchReport` projection, not a synthesized answer -- and completes the job
from that report instead of failing it. A deployment whose local path already
works is unaffected; this is strictly a fallback, attempted only after the
local path has already failed closed.

The resulting job payload sets `evidence_source: "online_evidence_only"` and
leaves `progress`, `conversion_funnel`, `close_gate`, and `verification_clean`
as `None` rather than fabricating local-session values that path never
produces; `narrative_releaseable` is `False` since no synthesis ran.
`research_report` reuses the exact `ResearchReportBuildResult` shape the local
path already produces, so Layer 1/Layer 2 rendering and Mobile Product
Reality evidence counting handle it with no changes. The legacy progress/
evidence-count/provider-coverage line in `ask.html` is replaced with an
explicit "not applicable, see the Research Report above" disclosure for this
path rather than showing a misleading zero. `knowledge-engine-ai`'s pinned git
revision was bumped (`pyproject.toml`) to include `run_online_research_question`
and its same-day invalid-request/bridge-failure classification fix (AI #220,
#223); the prior pin predated that function.

Remaining debt toward the Monster Energy golden case on this path: the online
projection's `research_state` is capped at `partial_answer` or
`insufficient_evidence` (see `knowledge_engine_ai.copilot.online_report`), so
this fallback alone cannot reach `researched_answer`; the complete local path
remains the only one that can. Full Monster Product Reality acceptance on
either path is still undemonstrated.

## Layer 1 key limitations and directness (2026-12-20)

Layer 1 now surfaces, without opening Layer 2: a per-conclusion directness badge (text plus solid/dashed border, not color alone) with supporting vs null/contradicting evidence counts, a "Key limitations and missing evidence" block driven by the report-level `missing_evidence`, and a visible notice when `degraded_providers` is non-empty. All fields come from the existing structured `ResearchReport`; no prose scraping and no new contract fields. Still open: source-level study attributes (population/dose/duration/CI) depend on AI exposing them, and Monster Product Reality acceptance and the scholarly-baseline readability judgment remain undemonstrated, so #107 is not closed by this change. Not run in this sandbox: pytest/browser suites (no poetry env); JS syntax-checked with `node --check` only.


### 2026-12-27 ? Local claim-detail study attributes (#107)

The linked local Evidence Record detail now reads and displays existing optional
Core JSONL dose, duration, measurement method, effect size and confidence
interval strings verbatim. Older records, null/blank statements and unsupported
value shapes remain explicitly not recorded. This does not parse prose, calculate
statistics, change the AI report contract, or add a claim link for online-only
excerpt IDs. The broader deployed acceptance and scholarly-baseline judgment
remain outstanding.
