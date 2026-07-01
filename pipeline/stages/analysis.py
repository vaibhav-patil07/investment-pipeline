import logging
from pathlib import Path
from typing import Optional

from pipeline.config import ANALYSES_FILE, ENRICHED_FILE
from pipeline.llm.client import LLMClient, load_criteria
from pipeline.models import EnrichedCandidate, StartupAnalysis
from pipeline.scoring.rubric import score_analysis
from pipeline.utils import dump_models, load_models, write_json

logger = logging.getLogger(__name__)


def run(run_dir: Path, model: Optional[str] = None) -> list:
    logger.info("starting analysis stage", extra={"run_dir": str(run_dir)})
    enriched = load_models(run_dir / ENRICHED_FILE, EnrichedCandidate)
    criteria = load_criteria()
    llm = LLMClient(model=model)

    scored_analyses = []
    for candidate in enriched:
        try:
            payload = candidate.model_dump(mode="json")
            raw = llm.analyze_startup(payload, criteria)
            analysis = StartupAnalysis.model_validate(raw)
            if not analysis.founders:
                analysis.founders = candidate.founders
            if not analysis.source_urls:
                analysis.source_urls = candidate.source_urls
            scored = score_analysis(analysis)
            scored_analyses.append(scored)
        except Exception as exc:
            logger.error(
                "analysis failed for candidate",
                extra={"candidate_name": candidate.name, "error": str(exc)},
            )

    write_json(run_dir / ANALYSES_FILE, dump_models(scored_analyses))
    logger.info("analysis complete", extra={"count": len(scored_analyses)})
    return scored_analyses
