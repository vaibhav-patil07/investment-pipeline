import logging
from pathlib import Path

from pipeline.config import CANDIDATES_FILE
from pipeline.models import Candidate, RunInput
from pipeline.sources import hackernews, producthunt
from pipeline.utils import dump_models, extract_domain, write_json

logger = logging.getLogger(__name__)


def _merge_candidates(primary: list[Candidate], secondary: list[Candidate]) -> list[Candidate]:
    by_domain: dict[str, Candidate] = {}

    for candidate in primary + secondary:
        domain = extract_domain(candidate.website)
        if not domain:
            continue
        if domain not in by_domain:
            by_domain[domain] = candidate
            continue

        existing = by_domain[domain]
        merged_founders = list(dict.fromkeys(existing.founders + candidate.founders))
        merged_signals = existing.traction_signals + candidate.traction_signals
        merged_sources = list(dict.fromkeys(existing.source_urls + candidate.source_urls))
        by_domain[domain] = existing.model_copy(
            update={
                "name": existing.name or candidate.name,
                "description": existing.description or candidate.description,
                "founders": merged_founders,
                "traction_signals": merged_signals,
                "source_urls": merged_sources,
            }
        )

    return list(by_domain.values())


def _rank_candidates(candidates: list[Candidate]) -> list[Candidate]:
    def traction_key(c: Candidate) -> tuple[int, int]:
        points = sum(s.points or 0 for s in c.traction_signals)
        comments = sum(s.comments or 0 for s in c.traction_signals)
        return (points, comments)

    return sorted(candidates, key=traction_key, reverse=True)


def run(run_input: RunInput, run_dir: Path) -> list[Candidate]:
    logger.info("starting sourcing stage", extra={"run_dir": str(run_dir)})

    if run_input.urls:
        candidates = [hackernews.candidate_from_url(url) for url in run_input.urls]
    else:
        topic = run_input.topic or ""
        hn_candidates = hackernews.search_candidates(topic, max_results=run_input.max_candidates)
        ph_candidates = producthunt.search_by_topic(topic, max_results=run_input.max_candidates // 2)
        candidates = _merge_candidates(hn_candidates, ph_candidates)

    candidates = _rank_candidates(candidates)[: run_input.max_candidates]

    # Optional PH supplement for maker data
    supplemented = [producthunt.supplement_candidate(c) for c in candidates]

    write_json(run_dir / CANDIDATES_FILE, dump_models(supplemented))
    logger.info("sourcing complete", extra={"count": len(supplemented)})
    return supplemented
