# Clean Code Rules

Conventions for this repo. When in doubt, match the surrounding code and stay consistent with `architecture.md`.

---

## General Principles

1. **Small and focused** — One module, one job. A stage file orchestrates; helpers live beside it or in a dedicated util.
2. **Explicit over clever** — Readable beats compact. No magic.
3. **Typed boundaries** — Pydantic models at stage inputs/outputs. Plain dicts only at JSON file edges.
4. **Traceable by default** — Every extracted fact should be linkable to a `source_url`.
5. **Fail soft at the edges** — One bad candidate must not crash the run. Log, mark partial, continue.
6. **No scope creep** — No job queues, vector DBs, or UI. See `requirements.md`.

---

## File & Directory Naming

### Directories

| Path | Convention | Example |
|---|---|---|
| Python package | lowercase, no underscores unless needed | `pipeline/`, `stages/`, `sources/` |
| Run outputs | `runs/<run-id>/` | `runs/2026-07-01-ai-agents-smbs/` |
| Docs | lowercase | `docs/decisions/` |
| Tests | mirror source layout | `tests/stages/test_scoring.py` |

### Files

| Type | Convention | Example |
|---|---|---|
| Python modules | `snake_case.py` | `hackernews.py`, `rubric.py` |
| Pydantic / domain models | singular noun in `models.py` | `Candidate`, `Analysis` |
| Stage modules | verb or noun matching stage | `sourcing.py`, `memo.py` |
| Prompt templates | `snake_case.txt` or `.md` | `analysis_system.txt` |
| Run artifacts | numbered prefix + `snake_case` | `01_candidates.json` |
| Memos | `kebab-case.md` from company slug | `acme-ai.md` |
| ADRs | `NNN-short-title.md` | `001-hn-as-primary-source.md` |
| Root docs | `snake_case.md` or single word | `criteria.md`, `architecture.md` |

### Run ID format

```
YYYY-MM-DD-<topic-slug>
```

Example: `2026-07-01-ai-agents-smbs`

- Lowercase, hyphen-separated
- Topic slug: max ~40 chars, alphanumeric + hyphens only

### Artifact numbering

Stages write numbered JSON so order is obvious when browsing:

| File | Stage |
|---|---|
| `manifest.json` | Run metadata (no number) |
| `01_candidates.json` | Sourcing |
| `02_enriched.json` | Enrichment |
| `03_analyses.json` | Analysis + scoring |
| `memos/*.md` | Recommendation |

Do not rename these without updating the orchestrator and docs.

---

## Python Naming

### Variables & functions

- **snake_case** for variables, functions, and module-level helpers
- Names describe *what*, not *how*

```python
# Good
candidate_count = len(candidates)
def fetch_homepage_text(url: str) -> str: ...

# Bad
def get_data(x): ...
n = len(candidates)
```

### Classes & Pydantic models

- **PascalCase** for classes and Pydantic models
- Model names are singular nouns: `Candidate`, `TractionSignal`, `DimensionScores`
- Avoid prefix noise: `CandidateModel` → just `Candidate`

### Constants

- **UPPER_SNAKE_CASE** at module top
- Group related constants together

```python
MAX_CANDIDATES = 20
HTTP_TIMEOUT_SECONDS = 15
SCORE_MEETING_THRESHOLD = 72
```

### Private helpers

- Prefix with single underscore: `_parse_hn_hit`, `_slugify`
- Do not use double underscore

### Enums

- **PascalCase** class name, **UPPER_SNAKE_CASE** members

```python
class Recommendation(str, Enum):
    PASS = "pass"
    WATCH = "watch"
    TAKE_MEETING = "take_a_meeting"
```

Use `str, Enum` (or `StrEnum` on 3.11+) so values serialize cleanly to JSON.

### Booleans

- Prefix with `is_`, `has_`, `can_`, or `should_`

```python
is_enriched: bool
has_founder_signal: bool
should_auto_pass: bool
```

### Collections

- Plural nouns: `candidates`, `source_urls`, `traction_signals`
- Singular for one item: `candidate`, `memo`

---

## Imports

Order (blank line between groups):

1. Standard library
2. Third-party
3. Local `pipeline` package

```python
import json
from pathlib import Path

import httpx
from pydantic import BaseModel

from pipeline.models import Candidate
```

- Prefer absolute imports: `from pipeline.stages import sourcing`
- No wildcard imports: `from foo import *`
- Keep imports at top of file unless avoiding a real circular dependency (rare here)

---

## Types & Schemas

- All public functions have type hints for parameters and return values
- Stage boundaries use Pydantic models, not raw dicts
- Use `Optional[T]` or `T | None` (Python 3.11+) for nullable fields
- JSON on disk uses snake_case keys matching model field names

```python
class TractionSignal(BaseModel):
    type: str          # "hn" | "ph" | "github"
    url: str
    points: int | None = None
    date: str | None = None
```

- Validate at load time: `Candidate.model_validate(data)`
- Use `model_dump(mode="json")` when writing artifacts

---

## Stage Design

Each stage module exposes one primary entry point:

```python
def run(inputs: StageInput, run_dir: Path) -> StageOutput:
    ...
```

Rules:

- Stages do not call each other directly — the orchestrator wires them
- Stages read/write only their designated artifact file(s)
- Side effects (HTTP, LLM) stay inside the stage that needs them
- Return the in-memory result *and* persist to disk (or persist in orchestrator — pick one pattern and stick to it)

### Sourcing / sources split

- `sources/` — API clients and parsers (HN, PH). No scoring, no LLM.
- `stages/sourcing.py` — composes sources, dedupes, ranks, writes `01_candidates.json`

### Scoring

- `scoring/rubric.py` — pure functions: scores in, recommendation out
- No LLM calls in scoring. No I/O in rubric functions (easy to test)

---

## Error Handling

```python
# Good — log, degrade, continue
try:
    text = fetch_homepage_text(url)
except httpx.HTTPError as exc:
    logger.warning("fetch failed", extra={"url": url, "error": str(exc)})
    return EnrichmentResult(status="partial", text=None)

# Bad — silent swallow
except Exception:
    pass

# Bad — crash entire run for one URL
text = fetch_homepage_text(url)  # unhandled
```

- Catch specific exceptions (`httpx.HTTPError`, `ValidationError`), not bare `Exception` unless at the CLI top level
- Never fabricate data on failure — use `None`, empty list, or `"unknown"`
- Surface partial runs in artifact metadata: `"enrichment_status": "partial"`

---

## Logging

- Use the `logging` module, not `print` (except CLI user-facing output via Typer/Click)
- Structured context in `extra=` where helpful: `url`, `run_id`, `candidate_name`
- Levels:
  - `INFO` — stage start/finish, candidate counts
  - `WARNING` — fetch/parse failures, missing data
  - `ERROR` — unrecoverable stage failure
  - `DEBUG` — raw API snippets (never log API keys or full page HTML)

---

## Comments & Docstrings

- Code should be self-explanatory; comments explain *why*, not *what*
- Docstrings on public stage entry points and non-obvious pure functions
- No commented-out code in commits
- No AI-generated essay comments

```python
# Good
# Cap team score when no founder data — criteria.md requires conservative scoring.
def apply_missing_founder_cap(score: int) -> int: ...

# Bad
# This function caps the score
def apply_missing_founder_cap(score: int) -> int: ...
```

---

## Prompts

- Live in `pipeline/llm/prompts/` as plain text or markdown files
- Name by purpose: `analysis_system.txt`, `analysis_user.txt`
- Load from disk in code — do not hardcode 200-line strings inline
- Version changes: note in `prompts/CHANGELOG.md` or commit message, not buried in prompt text

---

## Tests

| What to test | Where |
|---|---|
| Rubric weights, thresholds, overrides | `tests/scoring/` |
| HN/PH response parsing | `tests/sources/` |
| Slugify, dedupe, ranking helpers | `tests/utils/` |
| Full pipeline e2e | One smoke test with mocked HTTP/LLM |

Conventions:

- Files: `test_<module>.py`
- Functions: `test_<behavior>_<expected>()`
- Fixtures in `tests/conftest.py`
- No network in unit tests — use recorded JSON fixtures under `tests/fixtures/`

```python
def test_auto_pass_crypto_startup_scores_below_threshold():
    ...
```

Test the scoring logic thoroughly; it is deterministic and high-value.

---

## JSON & Markdown Outputs

### JSON artifacts

- Pretty-print with 2-space indent for human review
- Include `schema_version` in `manifest.json` when models evolve
- ISO 8601 dates: `"2026-05-01"` or full datetime with timezone
- Empty unknowns: `[]` or `null`, not omitted keys (keeps schema stable)

### Memos

- One file per startup under `memos/`
- Filename: slugified company name, lowercase, hyphens
- Sections match `criteria.md` memo bar: Header → Team/Product/Market/Risks → Rationale → Change-my-mind → Sources
- Links must be full URLs, not footnote placeholders

---

## Configuration & Secrets

- Secrets in environment variables: `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`
- Load via a small `pipeline/config.py` — no secrets in code or committed files
- `.env` in `.gitignore`; provide `.env.example` with key names only
- Tunables (timeouts, max candidates) as constants or CLI flags, not scattered literals

---

## CLI

- Entry point: `pipeline` (via `pyproject.toml` `[project.scripts]`)
- Subcommands: `run`, `resume`
- User-facing messages via Typer/Click (`typer.echo`, colored errors)
- Exit codes: `0` success, `1` general failure, `2` usage error

```bash
pipeline run --topic "AI agents for SMBs" --max-candidates 15
pipeline resume --run-id 2026-07-01-ai-agents-smbs --from scoring
```

---

## Formatting & Linting

Recommended tooling (configure in `pyproject.toml` when code lands):

| Tool | Purpose |
|---|---|
| **ruff** | lint + import sort |
| **ruff format** or **black** | formatting |
| **mypy** | type checking (strict on `pipeline/`) |

Defaults:

- Line length: **88** or **100** (pick one, document here: **88**)
- UTF-8 everywhere
- Trailing newline at EOF
- No trailing whitespace

---

## What to Avoid

| Anti-pattern | Do instead |
|---|---|
| God module (`utils.py` with everything) | Split by domain: `sources/`, `scoring/`, `stages/` |
| LLM decides final Pass/Watch/Meeting | Code applies `criteria.md` thresholds |
| Hardcoded thesis in prompts | Load from `criteria.md` or shared constant |
| `print` debugging left in commits | `logger.debug` or remove |
| Deep nesting (>3 levels) | Early returns, extract helpers |
| Premature abstraction (base classes for 2 sources) | Two plain modules until a third appears |
| Committing `.env` or API keys | `.env.example` only |
| Giant functions (>50 lines) | Split into named steps |

---

## Checklist Before Opening a PR

- [ ] Stage boundaries respected; artifacts named correctly
- [ ] Types on public functions; Pydantic at boundaries
- [ ] Scoring changes have tests
- [ ] No secrets, no `print` debug noise
- [ ] Missing data handled with `unknown` / partial status, not fabrication
- [ ] Memos include traceable `source_urls`
- [ ] README updated if CLI flags or run layout changed
