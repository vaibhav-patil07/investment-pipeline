from datetime import datetime, timezone
from enum import Enum
from typing import Literal, Optional

from pydantic import BaseModel, Field


class Recommendation(str, Enum):
    PASS = "pass"
    WATCH = "watch"
    TAKE_MEETING = "take_a_meeting"


class TractionSignal(BaseModel):
    type: Literal["hn", "ph", "github", "other"]
    url: str
    points: Optional[int] = None
    comments: Optional[int] = None
    date: Optional[str] = None
    label: Optional[str] = None


class Candidate(BaseModel):
    name: str
    website: str
    description: str
    founders: list[str] = Field(default_factory=list)
    traction_signals: list[TractionSignal] = Field(default_factory=list)
    source_urls: list[str] = Field(default_factory=list)


class GitHubSignal(BaseModel):
    url: Optional[str] = None
    stars: Optional[int] = None
    last_commit_date: Optional[str] = None


class EnrichedCandidate(BaseModel):
    name: str
    website: str
    description: str
    founders: list[str] = Field(default_factory=list)
    traction_signals: list[TractionSignal] = Field(default_factory=list)
    source_urls: list[str] = Field(default_factory=list)
    enrichment_status: Literal["complete", "partial", "failed"] = "complete"
    page_title: Optional[str] = None
    meta_description: Optional[str] = None
    homepage_text: Optional[str] = None
    about_text: Optional[str] = None
    github: Optional[GitHubSignal] = None


class Evidence(BaseModel):
    claim: str
    url: str


class DimensionAnalysis(BaseModel):
    summary: str
    bullets: list[str] = Field(default_factory=list)
    evidence: list[Evidence] = Field(default_factory=list)


class DimensionScores(BaseModel):
    team: int = Field(ge=0, le=25)
    product: int = Field(ge=0, le=25)
    market: int = Field(ge=0, le=20)
    traction: int = Field(ge=0, le=20)
    thesis_fit: int = Field(ge=0, le=10)


class AnalysisFlags(BaseModel):
    is_consumer_only: bool = False
    is_crypto: bool = False
    is_hardware: bool = False
    is_services_only: bool = False
    is_api_wrapper: bool = False
    has_missing_traction: bool = False
    has_exceptional_team: bool = False
    has_live_product: bool = False


class StartupAnalysis(BaseModel):
    candidate_name: str
    website: str
    one_liner: str
    founders: list[str] = Field(default_factory=list)
    team: DimensionAnalysis
    product: DimensionAnalysis
    market: DimensionAnalysis
    risks: list[str] = Field(default_factory=list)
    thesis_fit_notes: str = ""
    dimension_scores: DimensionScores
    score_rationale: str = ""
    flags: AnalysisFlags = Field(default_factory=AnalysisFlags)
    change_my_mind: list[str] = Field(default_factory=list)
    rationale: list[str] = Field(default_factory=list)
    source_urls: list[str] = Field(default_factory=list)


class ScoredAnalysis(StartupAnalysis):
    total_score: int = Field(ge=0, le=100)
    recommendation: Recommendation
    override_notes: list[str] = Field(default_factory=list)


class RunInput(BaseModel):
    topic: Optional[str] = None
    urls: list[str] = Field(default_factory=list)
    max_candidates: int = 15


class Manifest(BaseModel):
    schema_version: str
    run_id: str
    created_at: str
    input: RunInput
    model: Optional[str] = None
    stages_completed: list[str] = Field(default_factory=list)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
