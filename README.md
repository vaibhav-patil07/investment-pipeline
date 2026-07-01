# Investment Pipeline

AI-augmented triage pipeline for seed-stage VC: source startups from public feeds, enrich from company sites, analyze with an LLM, score against `criteria.md`, and output one-page memos.

## Quick start

```bash
# Install
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# Configure
cp .env.example .env
# Add OPENAI_API_KEY (required for analysis stage)

# Run full pipeline
pipeline run --topic "AI agents for SMBs" --max-candidates 15

# Or analyze specific URLs
pipeline run --url https://example.com --url https://another.com

# Resume from a stage
pipeline resume --run-id 2026-07-01-ai-agents-smbs --from scoring
```

Outputs land in `runs/<run-id>/`:

| File | Description |
|---|---|
| `manifest.json` | Run metadata and inputs |
| `01_candidates.json` | Sourced startups |
| `02_enriched.json` | Fetched homepage/about text |
| `03_analyses.json` | Scored analyses |
| `memos/*.md` | One-page partner memos |

## Architecture

See [architecture.md](architecture.md), [criteria.md](criteria.md), and [clean_code.md](clean_code.md).

```
Topic/URLs → Sourcing (HN + optional PH) → Enrichment (HTTP) → Analysis (LLM) → Scoring (rubric) → Memos
```

## Spot-checking a claim

1. Open `runs/<run-id>/memos/<company>.md` → note the call and sources.
2. Cross-reference `02_enriched.json` for raw page text.
3. Follow HN/PH links in `01_candidates.json` traction signals.

## Tests

```bash
pytest
```

## Optional: Product Hunt

Set `PRODUCT_HUNT_TOKEN` in `.env` for maker metadata. Sourcing works without it (HN only).

## AI workflow trail

- [docs/decisions/](docs/decisions/) — architecture decision records
- `pipeline/llm/prompts/` — versioned LLM prompts
- `runs/<id>/manifest.json` — model and stage history per run
