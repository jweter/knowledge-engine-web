# Knowledge Engine Web

Read-only web interface for the [Knowledge Engine](https://github.com/jweter/knowledge-engine-core)
project. Renders what `knowledge-engine-core` ("`core`") has already
validated -- for a person, in a browser, instead of a terminal. Claim detail
pages show deterministic Evidence Intelligence, while `/ask` can optionally
use a local LLM to narrate retrieved evidence with required citations. Neither
path authors evidence, relationships, or hidden confidence values; see "The
Seam" below.

Web entry points:

- [Render alpha homepage](https://knowledge-engine-web-alpha.onrender.com/)
  leads to the Evidence Explorer, guided demo, and Ask.
- [Evidence Explorer](https://knowledge-engine-web-alpha.onrender.com/evidence)
  searches reviewed records in the deployed evidence file and shows their
  results, limitations, and source DOIs.
- [Guided demo](https://knowledge-engine-web-alpha.onrender.com/demo) walks
  through one real SELECT trial evidence record.
- [Project showcase](https://knowledge-engine.steelzombie9999.chatgpt.site/)
  describes the long-term mission.

The Render entry points use the same alpha access settings.
The alpha is a live application over a published snapshot, not a live connection
to core and not a claim that the scientific question has been answered.

## Status

Early, but every page in this roadmap's original list is built. The stable
`/demo` route is the visitor-facing walkthrough of one real SELECT trial
evidence record, deterministic Evidence Intelligence, and reviewed
relationships. The broader application includes the graph
summary, claims list/detail (now including evidence-record content),
unconfirmed claims, relationship candidates, and paper detail. `GET /ask`
now turns the `/roadmap` page's old non-functional concept-preview mockup
into a real, working question-first page -- retrieval over `core`'s own
FTS5 index, each matched paper's evidence records showing their own
Evidence Intelligence numbers where a graph claim exists. See
`docs/web_design.md` for the design this project follows, and `core`'s
own `docs/roadmap.md` for where this project fits in the larger
Knowledge Engine roadmap (Phase 5).

## The Seam

`core` locates, validates, and persists evidence. It never decides what
that evidence means for a person's actual question -- see
`knowledge-engine-core/docs/core_interface_contract.md`'s "The seam"
section. This project holds the exact same boundary: it never sets or
infers a `research_question`, an `evidence_direction`, or authors a
`RelationshipRecord`.

**Revised for Evidence Intelligence (M1):** claim detail pages now show
a deterministic, no-LLM confidence score (Evidence Quality, Evidence
Consensus, Claim Confidence, Evidence Coverage --
`knowledge_engine_web/evidence_intelligence.py`, independently
rebuilding `core`'s own `docs/evidence_intelligence_design.md` formula).
This is a location change, not a loosening of the seam: the computation
is fully deterministic, reads only already-stored, already-classified
fields, and never involves an LLM or a judgment call this project makes
itself. See `docs/web_design.md`'s Out of Scope section for the full
rationale, and `core_interface_contract.md`'s own "Revised in M58" note
for the matching change on `core`'s side. What's still the future
`knowledge-engine-ai` layer's job: narrating what a number means, and
anything beyond the Clinical Medicine confidence profile. See
`CONTRIBUTING.md` before adding anything that might blur this line.

## Requirements

- Python 3.12+
- [Poetry](https://python-poetry.org/)
- A `knowledge-engine-core` SQLite database to point at (see `core`'s
  own README for how to build one)

## Installation

```bash
poetry install
```

## Quick Start

Point this project at an existing `core` database and run the dev
server:

```bash
export KE_WEB_DATABASE_URL="sqlite:///path/to/knowledge_engine.sqlite3"
poetry run knowledge-engine-web
```

Then open `http://127.0.0.1:8000/graph` for the graph summary page.

To also show evidence-record content (the actual `claim_text`,
`research_question`, `evidence_direction`, and so on) on claim detail
pages, point this project at `core`'s `evidence_records.jsonl` too:

```bash
export KE_WEB_EVIDENCE_RECORDS_PATH="/path/to/data/corpora/glp1_weight_loss/evidence_records.jsonl"
```

This is optional -- without it, claim detail pages still render graph
structure (concepts, relationships) exactly as before.

To also show each relationship edge's provenance (who determined it,
and how -- manual review or automated) on claim detail pages, point
this project at `core`'s `relationship_records.jsonl` too:

```bash
export KE_WEB_RELATIONSHIP_RECORDS_PATH="/path/to/data/corpora/glp1_weight_loss/relationship_records.jsonl"
```

This is optional as well -- without it, relationship edges still show
their type and rationale exactly as before, just without the
provenance line.

To let `/ask` run the complete local Research Copilot workflow (opt-in per
request), configure Ollama, core's `ke` executable, corpus metadata, evidence,
and the durable local session store:

```bash
ollama pull qwen2.5:1.5b
export KE_WEB_LLM_MODEL="qwen2.5:1.5b"
export KE_WEB_SOURCES_PATH="/path/to/sources.csv"
export KE_WEB_KE_EXECUTABLE="/path/to/core/.venv/bin/ke"
export KE_WEB_SESSION_DB_PATH="data/research_sessions.db"
```

All prerequisites are optional as a group. If any is unavailable, `/ask`
presents a disabled Research Copilot control and remains fully retrieval-only.
Stale or manually forged requests also fall back to retrieval without exposing
server configuration details. See
[`docs/ai_o14_capability_gated_ask.md`](docs/ai_o14_capability_gated_ask.md).
Persistent deployments must additionally place the Research Session database
inside an explicitly configured persistent mount; see
[`docs/ai_o15_deployed_session_persistence.md`](docs/ai_o15_deployed_session_persistence.md).
AI-O16 bounds the optional compute path with a shared execution deadline,
single-process concurrency ceiling, and small per-client fixed-window limit;
see [`docs/ai_o16_public_endpoint_guardrails.md`](docs/ai_o16_public_endpoint_guardrails.md).
AI-O17 verified the composed Web-to-AI-to-Core workflow with local Ollama and
made the independent close gate a presentation boundary: blocked drafts are
withheld while deterministic retrieval remains visible. The measured result
and hosted prerequisites are in
[`docs/ai_o17_live_verification.md`](docs/ai_o17_live_verification.md).

By default this binds to `127.0.0.1:8000` (local machine only). To
serve on a local network, or run as a persistent systemd service, see
`docs/deployment.md`.

## Retrieval Benchmark

The public Ask path has a deterministic golden-question benchmark over the
committed alpha snapshot:

```bash
poetry run knowledge-engine-retrieval-benchmark
```

It checks expected papers, Evidence Record IDs, study types, and citations
before reporting Recall@5, reciprocal rank, evidence-link coverage, and the
observed top results. It does not call an LLM. The first measured correction
keeps FTS5 candidate generation and deterministically reranks candidates by
question overlap with their source-linked Evidence Record text. The original
four-question GLP-1 benchmark improved from mean Recall@5 `0.500` to `1.000`.
Version 2 now regression-gates twelve reviewed questions across GLP-1, NSCLC,
and MDD: macro domain Recall@5 is `1.000`, while the honestly retained macro
domain reciprocal rank is `0.917`. The baseline, algorithm, exact per-domain
result, and limitations are documented in
[`docs/retrieval_benchmark_design.md`](docs/retrieval_benchmark_design.md).

## Architecture

This project reads `core`'s SQLite database directly, read-only, via
SQLAlchemy table reflection -- it does not import `knowledge_engine` as
a Python package (that would pull in `core`'s full dependency set,
including Phase 3's embedding/vector-search stack, for a page that only
needs a few `SELECT` statements) and it does not redeclare `core`'s
schema by hand (`core_interface_contract.md` explicitly does not
guarantee long-term column stability before v1.0 -- reflection reads
whatever is actually there). See `docs/web_design.md` for the full
design and its Decision, Out of Scope, and Open Questions sections.

## Data Model

This project reads, but never writes, three kinds of `core` data:

- **The knowledge graph** (`graph_concepts`/`graph_claims`/
  `graph_claim_concepts`/`graph_claim_relationships`/`graph_citations`)
  -- SQL tables in `core`'s SQLite database, read via reflection.
- **The FTS5 lexical index** (`paper_search`) -- `core`'s own SQLite
  full-text index over paper title/abstract/body text. `GET /ask`'s
  candidate query is ported from `core`'s `knowledge_engine.search`
  module rather than imported. When Evidence Records are configured, a
  deterministic second pass ranks candidates by question overlap with stored
  evidence question, claim, PICO, and result text. It does not use evidence
  quality or an LLM (`knowledge_engine_web/retrieval.py`).
- **Evidence Records** -- plain JSONL files `core` produces (e.g.
  `evidence_records.jsonl`), read directly via a configured path
  (`KE_WEB_EVIDENCE_RECORDS_PATH`), never imported from `core`. Rendered
  on claim detail pages when configured (`knowledge_engine_web/evidence_reader.py`).
- **Relationship Records** -- plain JSONL files `core` produces (e.g.
  `relationship_records.jsonl`), read directly via a configured path
  (`KE_WEB_RELATIONSHIP_RECORDS_PATH`), never imported from `core`.
  Each relationship edge's provenance is rendered on claim detail pages
  when configured (`knowledge_engine_web/relationship_reader.py`).

## Roadmap

The deployment dependency boundary and its remaining public-launch gates are
documented in [`docs/web_launch_gate_security.md`](docs/web_launch_gate_security.md).
Runtime dependencies are locked, the AI package is pinned to an immutable
commit, and Dependabot monitors Python, GitHub Actions, and Docker dependencies.

The project family now follows one ordered path: unify the public showcase and
this live alpha into one truthful journey; benchmark and improve Ask retrieval;
complete one defensible GLP-1/body-weight evidence map; build structured
Evidence and Analytical Intelligence over that evaluated foundation; then
migrate this site to core's read-only persistent host when its operator and
security trigger is met. Core's `docs/roadmap.md` is the canonical project-level
sequence.

The first concrete cleanup is freshness visibility: expose the snapshot's data
revision and ensure relationship-only graph changes trigger or explicitly queue
an alpha refresh instead of waiting silently for the weekly/manual path.

The implementation-ready design for that public-journey milestone is
[`docs/public_journey_design.md`](docs/public_journey_design.md). It recommends
a stable `/demo` route over one real SELECT trial claim, generated snapshot
provenance, shared trust language, and a bounded showcase-to-alpha bridge before
retrieval ranking changes begin.

The first three shared tasks are:

1. Make the showcase-to-alpha journey coherent and truthful, including README
   links, snapshot freshness, and a guided evidence example.
2. Build a golden-question benchmark and improve Ask ranking from measured
   failures. (Cross-domain version 2 baseline and regression gate complete.)
3. Present one complete GLP-1/body-weight evidence map with limitations,
   citations, population differences, and reviewed relationships.

- `GET /graph` -- corpus-wide graph summary (done).
- `GET /claims` / `GET /claims/{evidence_record_id}` -- claim listing and
  detail: concepts by PICO role, relationship edges (done).
- `GET /unconfirmed-claims` -- claims with zero relationship edges of
  any type (done).
- `GET /relationship-candidates` -- claim pairs sharing a PICO-resolved
  concept, for a human to review (done).
- `GET /papers/{paper_id}` -- one paper's citation edges, as citer and
  as cited (done). This completes every page named in this roadmap's
  original list.
- Evidence Record rendering on claim detail pages -- `claim_text`,
  `research_question`, `evidence_direction`, PICO fields,
  `result_summary`, `limitations`, and more, read directly from
  `evidence_records.jsonl` (done; optional via `KE_WEB_EVIDENCE_RECORDS_PATH`).
- Relationship Record rendering on claim detail pages -- each edge's
  `provenance` (who determined it, and how) and `created_for_milestone`,
  read directly from `relationship_records.jsonl` and matched to its SQL
  edge by `relationship_id` (done; optional via
  `KE_WEB_RELATIONSHIP_RECORDS_PATH`; see `docs/web_design.md`'s
  "Decision: RelationshipRecord rendering").
- `KE_WEB_HOST`/`KE_WEB_PORT` and a systemd service example for running
  as a persistent local server (done; see `docs/deployment.md`).
- A password-gated alpha deployment on Render (`Dockerfile`,
  `render.yaml`, `KE_WEB_ALPHA_USERNAME`/`KE_WEB_ALPHA_PASSWORD`) for
  testing hosting, browsers, and real-world latency outside a local
  network -- done; see `docs/deployment.md`'s "Alpha hosting (Render)"
  section. Serves a snapshot, refreshed automatically on a weekly
  schedule, plus event-triggered same-day refreshes whenever a corpus-
  growth or evidence-extraction cycle actually changes the data (see
  deployment.md's automation note) -- not yet a request-time live
  connection to `core`; see `docs/service_boundary_design.md` for the
  full decision and why a real API boundary remains future work until
  `core` runs as a persistent host.
- `GET /reports` and `GET /reports/{graph,relationship-candidates,unconfirmed-claims}`
  -- the same Markdown reports `ke graph-report`/`ke graph-relationship-candidates`/
  `ke graph-unconfirmed-claims` print, rebuilt from this site's own data
  and viewable or downloadable as `.md` (done).
- `GET /roadmap` -- what's shipped, what's next, and a clearly-labeled,
  non-functional concept preview of a possible future answer view (done).
- Evidence Intelligence rendering on claim detail pages -- deterministic,
  no-LLM Evidence Quality/Consensus/Claim Confidence/Coverage scores,
  computed from the same stored fields as the Evidence Record section
  above it (done; see "The Seam" above and
  `knowledge_engine_web/evidence_intelligence.py`).
- `GET /ask` -- a question-first page: retrieval over `core`'s FTS5
  index (`knowledge_engine_web/retrieval.py`, ported from `core`'s
  `knowledge_engine.search`, not shelled out to and not imported), each
  matched paper's evidence records (matched by DOI) shown with their own
  Evidence Intelligence numbers where a graph claim exists for them
  (done). Retrieval plus already-computed signals only -- no cross-paper
  synthesis, no single "the answer" verdict; the project owner's first
  piece of a larger question-first "Ask" experience connecting this
  project, `knowledge-engine-ai`, and `core`. `synthesize=1` now invokes
  Research Copilot's durable retrieval, local narration, deterministic
  verification, sourced citations, and close gate on fully configured local or
  LAN deployments (AI-O14 complete). The hosted Render alpha remains
  retrieval-only. AI-O15 now fails closed unless deployed sessions use a real
  persistent mount, and AI-O16 adds bounded execution, concurrency/rate
  controls, and an honest waiting/failure experience. AI-O17 verified the
  composed local path and withholds any narrative whose deterministic close
  gate does not pass. Core runtime, a paid
  persistent disk, and secured hosted inference remain operator prerequisites.
- `GET /dashboard` -- a corpus-wide Evidence Intelligence dashboard:
  the distribution of Evidence Quality scores and Claim Confidence
  reliability tiers across every claim with evidence configured (done;
  see `knowledge_engine_web/dashboard.py`). No new computation --
  extends M58/M1's existing per-claim numbers to a corpus-wide
  aggregate, the first item from "Planned: Reviewer & Evidence
  Intelligence Tooling" in `core`'s `docs/roadmap.md`.
- Live confidence-gauge visual on claim detail pages -- replaced the
  plain Claim Confidence table row with an SVG arc-and-needle gauge
  (reusing the visual language of the `/roadmap` page's old
  concept-preview mockup), wired to the real, already-computed
  `intelligence.confidence` number instead of illustrative content
  (done; see `knowledge_engine_web/templates/claim_detail.html`'s
  `.confidence-gauge`). The second item from "Planned: Reviewer &
  Evidence Intelligence Tooling."
- `GET /reports/what-changed` -- a recurring status report: new claims,
  new relationship edges, and corpus-wide Evidence Quality/Coverage
  deltas since the last alpha-snapshot refresh (done; see
  `knowledge_engine_web/whats_changed.py`). "Before" is a small saved
  baseline (`data/whats_changed_baseline.json`), captured from the
  about-to-be-replaced snapshot at the start of each refresh
  (`scripts/capture_whats_changed_baseline.py`) -- not reconstructed
  from graph row `created_at` timestamps, which don't survive a refresh
  (`core`'s working database has no persistent host and is rebuilt from
  scratch every session; see `docs/service_boundary_design.md`). No
  baseline yet is shown honestly rather than guessed. The third item
  from "Planned: Reviewer & Evidence Intelligence Tooling" in `core`'s
  `docs/roadmap.md`.
- `GET /relationship-candidates/{evidence_record_id_a}/{evidence_record_id_b}`
  -- both claims' full evidence content side by side, for reviewing one
  candidate pair from `/relationship-candidates` (done; see
  `knowledge_engine_web/templates/relationship_compare.html`). The same
  fields `ke relationship-review-worksheet` assembles into a Markdown
  document, browsable here instead of generated -- this page itself
  never infers, scores, or suggests a relationship: deciding whether one
  exists is, by default, `core`'s automated classifier's job (`ke
  relationship-classify-automate`, M72), accepted only after its quoted
  evidence passes deterministic grounding verification. A reviewer can
  still author one by hand directly in `core`'s
  `relationship_records.jsonl`. The fourth and final item from "Planned:
  Reviewer & Evidence Intelligence Tooling" in `core`'s
  `docs/roadmap.md`.

## Repository Family

- [`knowledge-engine-core`](https://github.com/jweter/knowledge-engine-core)
  -- offline scientific document ingestion, evidence validation, and the
  knowledge graph this project renders.
- `knowledge-engine-web` (this repository) -- read-only presentation.
- [`knowledge-engine-ai`](https://github.com/jweter/knowledge-engine-ai)
  -- the judgment layer: Retrieval/Evidence/Analytical/Discovery
  intelligences, research-question crafting, evidence synthesis,
  confidence rating.

## License

MIT. See `LICENSE`.
