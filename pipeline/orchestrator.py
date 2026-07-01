import logging
from datetime import date
from pathlib import Path
from typing import Optional

from pipeline.config import (
    MANIFEST_FILE,
    RUNS_DIR,
    SCHEMA_VERSION,
)
from pipeline.models import Manifest, RunInput, utc_now_iso
from pipeline.stages import analysis, enrichment, memo, scoring, sourcing
from pipeline.utils import read_json, topic_to_slug, write_json

logger = logging.getLogger(__name__)

STAGES = ("sourcing", "enrichment", "analysis", "scoring", "memo")


def make_run_id(run_input: RunInput) -> str:
    today = date.today().isoformat()
    if run_input.topic:
        slug = topic_to_slug(run_input.topic)
    elif run_input.urls:
        slug = "url-batch"
    else:
        slug = "run"
    return f"{today}-{slug}"


def _load_manifest(run_dir: Path) -> Manifest:
    data = read_json(run_dir / MANIFEST_FILE)
    return Manifest.model_validate(data)


def _save_manifest(run_dir: Path, manifest: Manifest) -> None:
    write_json(run_dir / MANIFEST_FILE, manifest.model_dump(mode="json"))


def _stage_index(stage: str) -> int:
    try:
        return STAGES.index(stage)
    except ValueError as exc:
        msg = f"Unknown stage: {stage}. Choose from {', '.join(STAGES)}"
        raise ValueError(msg) from exc


def run_pipeline(
    run_input: RunInput,
    run_dir: Optional[Path] = None,
    from_stage: str = "sourcing",
    model: Optional[str] = None,
) -> Path:
    if run_dir is None:
        run_id = make_run_id(run_input)
        run_dir = RUNS_DIR / run_id
    else:
        run_id = run_dir.name

    run_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = run_dir / MANIFEST_FILE
    if manifest_path.exists():
        manifest = _load_manifest(run_dir)
    else:
        manifest = Manifest(
            schema_version=SCHEMA_VERSION,
            run_id=run_id,
            created_at=utc_now_iso(),
            input=run_input,
            model=model,
        )
        _save_manifest(run_dir, manifest)

    start = _stage_index(from_stage)
    completed = list(manifest.stages_completed)

    if start <= _stage_index("sourcing"):
        sourcing.run(run_input, run_dir)
        completed.append("sourcing")

    if start <= _stage_index("enrichment"):
        enrichment.run(run_dir)
        completed.append("enrichment")

    if start <= _stage_index("analysis"):
        analysis.run(run_dir, model=model or manifest.model)
        completed.append("analysis")

    if start <= _stage_index("scoring"):
        scoring.run(run_dir)
        completed.append("scoring")

    if start <= _stage_index("memo"):
        memo.run(run_dir)
        completed.append("memo")

    manifest.stages_completed = list(dict.fromkeys(completed))
    if model:
        manifest.model = model
    _save_manifest(run_dir, manifest)

    logger.info("pipeline complete", extra={"run_dir": str(run_dir)})
    return run_dir
