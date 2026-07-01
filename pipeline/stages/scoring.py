import logging
from pathlib import Path

from pipeline.config import ANALYSES_FILE, ENRICHED_FILE
from pipeline.models import (
    AnalysisFlags,
    DimensionAnalysis,
    DimensionScores,
    EnrichedCandidate,
    ScoredAnalysis,
    StartupAnalysis,
)
from pipeline.scoring.rubric import score_analysis
from pipeline.utils import dump_models, load_models, write_json

logger = logging.getLogger(__name__)


def run(run_dir: Path) -> list[ScoredAnalysis]:
    """Re-score analyses from enriched data + existing analysis content."""
    logger.info("starting scoring stage", extra={"run_dir": str(run_dir)})
    analyses_path = run_dir / ANALYSES_FILE

    if analyses_path.exists():
        raw = load_models(analyses_path, ScoredAnalysis)
        rescored = []
        for item in raw:
            base = StartupAnalysis.model_validate(item.model_dump())
            rescored.append(score_analysis(base))
    else:
        enriched = load_models(run_dir / ENRICHED_FILE, EnrichedCandidate)
        rescored = []
        for candidate in enriched:
            placeholder = StartupAnalysis(
                candidate_name=candidate.name,
                website=candidate.website,
                one_liner=candidate.description,
                founders=candidate.founders,
                team=DimensionAnalysis(summary="unknown"),
                product=DimensionAnalysis(summary="unknown"),
                market=DimensionAnalysis(summary="unknown"),
                risks=["Analysis not available"],
                dimension_scores=DimensionScores(
                    team=5,
                    product=5,
                    market=5,
                    traction=5,
                    thesis_fit=3,
                ),
                flags=AnalysisFlags(has_missing_traction=True),
                source_urls=candidate.source_urls,
            )
            rescored.append(score_analysis(placeholder))

    write_json(analyses_path, dump_models(rescored))
    logger.info("scoring complete", extra={"count": len(rescored)})
    return rescored
