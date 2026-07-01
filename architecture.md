# Technical Architecture

A lean **CLI pipeline** with three stages, **filesystem artifacts**, and **no infrastructure** beyond HTTP + an LLM API. This design satisfies the take-home requirements (one command → memos, replayable, no queue/vector DB/UI) and implements the investment logic defined in `criteria.md` (thesis, weighted scoring, traceable sources).

---

## Design Principles


| Principle            | How it shows up                                                          |
| -------------------- | ------------------------------------------------------------------------ |
| **One command**      | `pipeline run --topic "AI agents for SMBs"`                              |
| **Stage separation** | Each stage reads/writes JSON under a run folder                          |
| **Replayable**       | Re-run any stage from saved artifacts (`--from analysis`)                |
| **Traceable claims** | Every fact carries a `source_url`; memos link back                       |
| **Criteria-driven**  | LLM extracts facts; **code** applies `criteria.md` weights and overrides |
| **Graceful gaps**    | Missing fields → `unknown`, conservative scores, flagged in Risks        |


---

## High-Level Flow

```mermaid
flowchart LR
    CLI[CLI Entry Point] --> ORCH[Orchestrator]
    ORCH --> S1[Sourcing]
    S1 --> S2[Enrichment]
    S2 --> S3[Analysis]
    S3 --> S4[Scoring]
    S4 --> S5[Memo Generation]

    S1 --> HN[Hacker News Algolia API]
    S1 --> PH[Product Hunt API / RSS]

    S2 --> WEB[HTTP fetch company sites]

    S3 --> LLM[LLM API structured output]
    S5 --> OUT[Markdown memos + JSON artifacts]
```



---

## Recommended Stack


| Layer    | Choice                                | Why                                   |
| -------- | ------------------------------------- | ------------------------------------- |
| Language | **Python 3.11+**                      | Fast to build, good HTTP/JSON tooling |
| CLI      | **Typer** or **Click**                | Single entry point, clear flags       |
| Schemas  | **Pydantic**                          | Typed contracts between stages        |
| HTTP     | **httpx**                             | Fetch sites + public APIs             |
| HTML     | **beautifulsoup4** or **trafilatura** | Light page text extraction            |
| LLM      | **OpenAI / Anthropic** with JSON mode | Structured analysis output            |
| Storage  | **Filesystem only**                   | No DB, no vector store                |
| Tests    | **pytest**                            | Scoring logic + parsers               |


---

## Source Strategy (1–2 Sources, Go Deep)

**Primary: Hacker News (Algolia API)** — free, no auth

- Topic search → recent launches, traction (points, comments), links
- Strong **Traction & freshness** signal for `criteria.md`

**Secondary: Product Hunt** — launch metadata, tagline, maker info

- Good **Product** + **Team** signal; complements HN

Skip Crunchbase/Twitter at v1 — more auth/rate-limit pain, weaker ROI for a take-home.

---

## Repo Layout

```
investment-pipeline/
├── pipeline/
│   ├── cli.py                 # pipeline run | pipeline resume
│   ├── orchestrator.py        # stage runner, run directory management
│   ├── models.py              # Candidate, Evidence, Analysis, Memo schemas
│   ├── stages/
│   │   ├── sourcing.py        # Stage 1: discover 10–20 candidates
│   │   ├── enrichment.py      # fetch & extract page text
│   │   ├── analysis.py        # Stage 2: LLM structured extraction
│   │   ├── scoring.py         # apply criteria.md rubric + overrides
│   │   └── memo.py            # Stage 3: render one-page memo
│   ├── sources/
│   │   ├── hackernews.py
│   │   └── producthunt.py
│   ├── llm/
│   │   ├── client.py
│   │   └── prompts/           # analysis, memo prompts
│   └── scoring/
│       └── rubric.py          # weights, bands, auto-pass/watch rules
├── criteria.md                # loaded at runtime into prompts + scorer
├── runs/                      # committed sample outputs
│   └── 2026-07-01-ai-agents-smbs/
│       ├── manifest.json
│       ├── 01_candidates.json
│       ├── 02_enriched.json
│       ├── 03_analyses.json
│       └── memos/
│           └── acme-ai.md
├── pyproject.toml
└── README.md
```

---

## Stage Contracts

### Stage 1 — Sourcing

**Input:** `{ "topic": "AI agents for SMBs" }` or URL list or YC batch URL

**Output:** `01_candidates.json` — 10–20 items

```json
{
  "name": "Acme AI",
  "website": "https://acme.ai",
  "description": "AI agent for invoice reconciliation",
  "founders": ["Jane Doe (ex-Stripe)"],
  "traction_signals": [
    { "type": "hn", "url": "...", "points": 142, "date": "2026-05-01" }
  ],
  "source_urls": ["https://news.ycombinator.com/item?id=..."]
}
```

**Logic:** Query HN Algolia → dedupe by domain → optional PH lookup → cap at 20, rank by recency + engagement.

---

### Stage 1.5 — Enrichment (lightweight, not a fourth "product stage")

**Input:** `01_candidates.json`

**Output:** `02_enriched.json`

- Fetch homepage + `/about` (timeout, size cap)
- Extract title, meta description, visible text (no headless browser)
- Optional GitHub link → stars, last commit

Keeps analysis grounded in **primary sources** per `criteria.md`.

---

### Stage 2 — Analysis (LLM)

**Input:** `02_enriched.json` + `criteria.md` (thesis + dimension guides)

**Output:** `03_analyses.json`

LLM returns **facts + evidence**, not the final score:

```json
{
  "team": { "summary": "...", "evidence": [{ "claim": "...", "url": "..." }] },
  "product": { ... },
  "market": { ... },
  "risks": ["..."],
  "thesis_fit_notes": "...",
  "dimension_scores": { "team": 18, "product": 20, "market": 14, "traction": 12, "thesis_fit": 8 },
  "score_rationale": "..."
}
```

**Prompt design:** Inject thesis, pass-on list, and "never fabricate; use `unknown`" from `criteria.md`.

---

### Stage 2.5 — Scoring (deterministic code)

**Why separate from LLM:** Makes scores **defensible and consistent** with `criteria.md`.

`scoring/rubric.py`:

- Apply weights: Team 25%, Product 25%, Market 20%, Traction 20%, Thesis 10%
- Enforce overrides (auto-pass, watch floor, meeting bump)
- Map total → **Pass / Watch / Take a meeting** (72 / 52 thresholds)

LLM proposes dimension scores; code validates ranges and applies overrides.

---

### Stage 3 — Recommendation (memo)

**Input:** `03_analyses.json` + scored result

**Output:** `memos/<slug>.md`

Template sections:

1. Header (name, site, one-liner, **score**, **call**)
2. Team / Product / Market / Risks (bullets)
3. Rationale (top 2–3 reasons)
4. Change-my-mind (2–3 falsifiable conditions)
5. Sources (linked list)

Optional: short LLM pass for prose polish **after** facts and call are fixed in code.

---

## Orchestrator Behavior

```mermaid
sequenceDiagram
    participant User
    participant CLI
    participant Orch as Orchestrator
    participant FS as Run Directory
    participant LLM

    User->>CLI: pipeline run --topic "..."
    CLI->>Orch: create run_id, write manifest.json
    Orch->>FS: 01_candidates.json
    Orch->>FS: 02_enriched.json
    loop each candidate batch of 3-5
        Orch->>LLM: analyze with criteria context
        LLM-->>Orch: structured analysis
    end
    Orch->>Orch: apply rubric + overrides
    Orch->>FS: 03_analyses.json + memos/*.md
    User->>CLI: pipeline resume --from analysis
    CLI->>Orch: skip sourcing, reuse 02_enriched.json
```



**Replay flags:**

- `--from sourcing | enrichment | analysis | memo`
- `--run-id <id>` to resume or regenerate memos only

No job queue: **sequential loop** with simple rate limiting (`time.sleep`) between LLM/HTTP calls.

---

## Data & Error Handling


| Scenario            | Handling                                          |
| ------------------- | ------------------------------------------------- |
| Site fetch fails    | Keep candidate; mark `enrichment_status: partial` |
| No founder info     | `founders: []`, Team score capped conservatively  |
| Conflicting signals | Both noted in Risks; conservative traction score  |
| LLM invalid JSON    | Retry once; fallback to partial analysis + flag   |
| Rate limits         | Exponential backoff in `llm/client.py` (no queue) |


---

## What We Explicitly Avoid


| Anti-pattern             | Alternative                                                   |
| ------------------------ | ------------------------------------------------------------- |
| Celery / Redis job queue | Sequential orchestrator + resume flags                        |
| Pinecone / Weaviate      | Pass raw enriched text to LLM (10–20 candidates fits context) |
| React dashboard          | Markdown memos + committed `runs/`                            |
| 12 shallow sources       | HN + PH only, deep parsing                                    |
| LLM-only scoring         | Hybrid: LLM extracts, code scores per `criteria.md`           |


---

## AI Workflow Visibility (40% of Rubric)

Leave a trail without extra infra:

- `docs/decisions/` — short ADRs (why HN+PH, why hybrid scoring)
- `prompts/` — versioned prompts with changelog notes
- `runs/<id>/manifest.json` — inputs, timestamps, model used
- README — how to run, how to spot-check a claim

---

## Example Run

```bash
# Full pipeline
pipeline run --topic "AI agents for SMBs" --max-candidates 15

# Re-score after criteria tweak
pipeline resume --run-id 2026-07-01-ai-agents-smbs --from scoring

# Regenerate memos only
pipeline resume --run-id 2026-07-01-ai-agents-smbs --from memo
```

**Partner outcome:** Open `runs/.../memos/`, see call in 60 seconds.

**Reviewer outcome:** Follow `source_urls` from memo → `02_enriched.json` → HN/PH links.

---

## Summary

A **file-backed, three-stage CLI pipeline**: HN + PH for sourcing, HTTP enrichment for primary sources, LLM for structured extraction, **deterministic scoring** from `criteria.md`, markdown memos as output. Simple to run, replay, and audit — and well within scope for the take-home.