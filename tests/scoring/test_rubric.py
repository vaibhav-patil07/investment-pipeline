import pytest

from pipeline.models import AnalysisFlags, DimensionScores, Recommendation, StartupAnalysis
from pipeline.scoring.rubric import (
    apply_overrides,
    score_analysis,
    score_to_recommendation,
    should_auto_pass,
    total_score,
)


def _minimal_analysis(**kwargs) -> StartupAnalysis:
    defaults = {
        "candidate_name": "Test Co",
        "website": "https://test.co",
        "one_liner": "AI workflow tool",
        "founders": ["Jane Doe"],
        "team": {"summary": "Founder with eng background", "bullets": [], "evidence": []},
        "product": {"summary": "B2B agent", "bullets": [], "evidence": []},
        "market": {"summary": "SMB ops", "bullets": [], "evidence": []},
        "risks": [],
        "dimension_scores": {
            "team": 18,
            "product": 20,
            "market": 14,
            "traction": 12,
            "thesis_fit": 8,
        },
        "flags": {},
    }
    defaults.update(kwargs)
    return StartupAnalysis.model_validate(defaults)


def test_total_score_sums_dimensions():
    scores = DimensionScores(team=20, product=20, market=15, traction=15, thesis_fit=8)
    assert total_score(scores) == 78


def test_score_to_recommendation_thresholds():
    assert score_to_recommendation(80) == Recommendation.TAKE_MEETING
    assert score_to_recommendation(60) == Recommendation.WATCH
    assert score_to_recommendation(40) == Recommendation.PASS


def test_auto_pass_crypto():
    flags = AnalysisFlags(is_crypto=True)
    assert should_auto_pass(flags) is True


def test_auto_pass_applied_in_score_analysis():
    analysis = _minimal_analysis(flags={"is_crypto": True})
    scored = score_analysis(analysis)
    assert scored.recommendation == Recommendation.PASS
    assert scored.total_score < 52
    assert any("Auto-pass" in n for n in scored.override_notes)


def test_missing_founder_caps_team_score():
    analysis = _minimal_analysis(
        founders=[],
        dimension_scores={"team": 22, "product": 10, "market": 10, "traction": 10, "thesis_fit": 5},
    )
    scored = score_analysis(analysis)
    assert scored.dimension_scores.team <= 11


def test_watch_floor_when_traction_missing():
    analysis = _minimal_analysis(
        dimension_scores={"team": 20, "product": 20, "market": 15, "traction": 15, "thesis_fit": 8},
        flags={"has_missing_traction": True},
    )
    total = total_score(analysis.dimension_scores)
    assert total >= 65
    _, recommendation, notes = apply_overrides(analysis, analysis.dimension_scores, total)
    assert recommendation == Recommendation.WATCH
    assert any("Auto-watch floor" in n for n in notes)
