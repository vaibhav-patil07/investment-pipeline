# Why Hybrid Scoring (LLM proposes, code decides)

The LLM extracts facts and proposes dimension scores from enriched page text. Final scores and Pass/Watch/Meeting calls are applied in `pipeline/scoring/rubric.py` using thresholds from `criteria.md`.

# Consequences

- Recommendations are reproducible and auditable.
- Override rules (auto-pass, watch floor, meeting bump) are tested in unit tests.
- Partners can trust that the call matches stated criteria, not model whim.
