import logging
from pathlib import Path

from pipeline.config import ANALYSES_FILE, MEMOS_DIR
from pipeline.models import Recommendation, ScoredAnalysis
from pipeline.utils import load_models, slugify

logger = logging.getLogger(__name__)

CALL_LABELS = {
    Recommendation.PASS: "Pass",
    Recommendation.WATCH: "Watch",
    Recommendation.TAKE_MEETING: "Take a meeting",
}


def _format_dimension(title: str, dimension) -> str:
    lines = [f"## {title}", "", dimension.summary, ""]
    for bullet in dimension.bullets:
        lines.append(f"- {bullet}")
    if dimension.evidence:
        lines.append("")
        lines.append("**Evidence:**")
        for ev in dimension.evidence:
            lines.append(f"- {ev.claim} — {ev.url}")
    lines.append("")
    return "\n".join(lines)


def render_memo(analysis: ScoredAnalysis) -> str:
    call = CALL_LABELS.get(analysis.recommendation, str(analysis.recommendation))
    lines = [
        f"# {analysis.candidate_name}",
        "",
        f"**Website:** {analysis.website}  ",
        f"**One-liner:** {analysis.one_liner}  ",
        f"**Score:** {analysis.total_score}/100  ",
        f"**Call:** {call}",
        "",
        _format_dimension("Team", analysis.team),
        _format_dimension("Product", analysis.product),
        _format_dimension("Market", analysis.market),
        "## Risks",
        "",
    ]
    for risk in analysis.risks:
        lines.append(f"- {risk}")
    lines.extend(["", "## Rationale", ""])
    for reason in analysis.rationale:
        lines.append(f"- {reason}")
    if analysis.override_notes:
        lines.append("")
        lines.append("**Override notes:**")
        for note in analysis.override_notes:
            lines.append(f"- {note}")
    lines.extend(["", "## Change my mind", ""])
    for item in analysis.change_my_mind:
        lines.append(f"- {item}")
    lines.extend(["", "## Sources", ""])
    seen: set[str] = set()
    for url in analysis.source_urls:
        if url and url not in seen:
            lines.append(f"- {url}")
            seen.add(url)
    for dimension in (analysis.team, analysis.product, analysis.market):
        for ev in dimension.evidence:
            if ev.url not in seen:
                lines.append(f"- {ev.url}")
                seen.add(ev.url)
    lines.append("")
    return "\n".join(lines)


def run(run_dir: Path) -> list[Path]:
    logger.info("starting memo stage", extra={"run_dir": str(run_dir)})
    analyses = load_models(run_dir / ANALYSES_FILE, ScoredAnalysis)
    memos_dir = run_dir / MEMOS_DIR
    memos_dir.mkdir(parents=True, exist_ok=True)

    paths: list[Path] = []
    for analysis in analyses:
        filename = f"{slugify(analysis.candidate_name)}.md"
        path = memos_dir / filename
        path.write_text(render_memo(analysis), encoding="utf-8")
        paths.append(path)
        logger.info("wrote memo", extra={"path": str(path)})

    logger.info("memo stage complete", extra={"count": len(paths)})
    return paths
