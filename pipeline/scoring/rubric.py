from pipeline.config import (
    MAX_MARKET_SCORE,
    MAX_PRODUCT_SCORE,
    MAX_TEAM_SCORE,
    MAX_THESIS_FIT_SCORE,
    MAX_TRACTION_SCORE,
    SCORE_MEETING_BUMP_MAX,
    SCORE_MEETING_BUMP_MIN,
    SCORE_MEETING_THRESHOLD,
    SCORE_WATCH_FLOOR_TRIGGER,
    SCORE_WATCH_THRESHOLD,
)
from pipeline.models import (
    AnalysisFlags,
    DimensionScores,
    Recommendation,
    ScoredAnalysis,
    StartupAnalysis,
)


def clamp_score(value: int, maximum: int) -> int:
    return max(0, min(value, maximum))


def validate_dimension_scores(scores: DimensionScores) -> DimensionScores:
    return DimensionScores(
        team=clamp_score(scores.team, MAX_TEAM_SCORE),
        product=clamp_score(scores.product, MAX_PRODUCT_SCORE),
        market=clamp_score(scores.market, MAX_MARKET_SCORE),
        traction=clamp_score(scores.traction, MAX_TRACTION_SCORE),
        thesis_fit=clamp_score(scores.thesis_fit, MAX_THESIS_FIT_SCORE),
    )


def total_score(scores: DimensionScores) -> int:
    return (
        scores.team
        + scores.product
        + scores.market
        + scores.traction
        + scores.thesis_fit
    )


def should_auto_pass(flags: AnalysisFlags) -> bool:
    return any(
        [
            flags.is_consumer_only,
            flags.is_crypto,
            flags.is_hardware,
            flags.is_services_only,
            flags.is_api_wrapper,
        ]
    )


def score_to_recommendation(score: int) -> Recommendation:
    if score >= SCORE_MEETING_THRESHOLD:
        return Recommendation.TAKE_MEETING
    if score >= SCORE_WATCH_THRESHOLD:
        return Recommendation.WATCH
    return Recommendation.PASS


def apply_missing_founder_cap(scores: DimensionScores, founders: list[str]) -> DimensionScores:
    if founders:
        return scores
    # criteria.md: no founder info -> conservative team score
    capped_team = min(scores.team, 11)
    return scores.model_copy(update={"team": capped_team})


def apply_overrides(
    analysis: StartupAnalysis,
    scores: DimensionScores,
    total: int,
) -> tuple[int, Recommendation, list[str]]:
    notes: list[str] = []
    flags = analysis.flags
    recommendation = score_to_recommendation(total)

    if should_auto_pass(flags):
        total = min(total, SCORE_WATCH_THRESHOLD - 1)
        recommendation = Recommendation.PASS
        notes.append("Auto-pass: thesis disqualifier detected")

    if (
        total >= SCORE_WATCH_FLOOR_TRIGGER
        and flags.has_missing_traction
        and recommendation == Recommendation.TAKE_MEETING
    ):
        recommendation = Recommendation.WATCH
        notes.append("Auto-watch floor: score >= 65 but traction data missing")

    if (
        SCORE_MEETING_BUMP_MIN <= total <= SCORE_MEETING_BUMP_MAX
        and flags.has_exceptional_team
        and flags.has_live_product
        and recommendation == Recommendation.WATCH
    ):
        recommendation = Recommendation.TAKE_MEETING
        notes.append(
            "Auto-meeting bump: exceptional team + live product in 68-71 band"
        )

    return total, recommendation, notes


def score_analysis(analysis: StartupAnalysis) -> ScoredAnalysis:
    scores = validate_dimension_scores(analysis.dimension_scores)
    scores = apply_missing_founder_cap(scores, analysis.founders)

    total = total_score(scores)
    total, recommendation, override_notes = apply_overrides(analysis, scores, total)
    analysis_data = analysis.model_dump()
    analysis_data["dimension_scores"] = scores.model_dump()

    return ScoredAnalysis(
        **analysis_data,
        total_score=total,
        recommendation=recommendation,
        override_notes=override_notes,
    )
