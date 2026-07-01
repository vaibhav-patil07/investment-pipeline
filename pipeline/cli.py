import logging
from enum import Enum
from typing import Annotated, List, Optional

import typer

from pipeline.config import MAX_CANDIDATES_DEFAULT, RUNS_DIR
from pipeline.models import RunInput
from pipeline.orchestrator import run_pipeline

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger(__name__)

app = typer.Typer(
    name="pipeline",
    help="AI-augmented investment triage pipeline",
    no_args_is_help=True,
)


class FromStage(str, Enum):
    sourcing = "sourcing"
    enrichment = "enrichment"
    analysis = "analysis"
    scoring = "scoring"
    memo = "memo"


@app.command("run")
def run_cmd(
    topic: Annotated[
        Optional[str],
        typer.Option("--topic", "-t", help="Search topic, e.g. 'AI agents for SMBs'"),
    ] = None,
    url: Annotated[
        List[str],
        typer.Option("--url", "-u", help="Direct startup URL (repeatable)"),
    ] = [],
    max_candidates: Annotated[
        int,
        typer.Option("--max-candidates", "-n", help="Max startups to source"),
    ] = MAX_CANDIDATES_DEFAULT,
    model: Annotated[
        Optional[str],
        typer.Option("--model", "-m", help="OpenAI model override"),
    ] = None,
) -> None:
    """Run the full pipeline for a topic or URL list."""
    if not topic and not url:
        typer.echo("Provide --topic or at least one --url.", err=True)
        raise typer.Exit(code=2)

    run_input = RunInput(topic=topic, urls=url, max_candidates=max_candidates)
    try:
        run_dir = run_pipeline(run_input, model=model)
        typer.echo(f"Pipeline complete. Outputs: {run_dir}")
    except Exception as exc:
        logger.exception("pipeline failed")
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc


@app.command("resume")
def resume_cmd(
    run_id: Annotated[str, typer.Option("--run-id", help="Existing run folder name")],
    from_stage: Annotated[
        FromStage,
        typer.Option("--from", help="Stage to resume from"),
    ] = FromStage.sourcing,
    model: Annotated[
        Optional[str],
        typer.Option("--model", "-m", help="OpenAI model override"),
    ] = None,
) -> None:
    """Resume or re-run stages from an existing run directory."""
    run_dir = RUNS_DIR / run_id
    if not run_dir.exists():
        typer.echo(f"Run not found: {run_dir}", err=True)
        raise typer.Exit(code=2)

    from pipeline.utils import read_json

    manifest_data = read_json(run_dir / "manifest.json")
    run_input = RunInput.model_validate(manifest_data["input"])

    try:
        result_dir = run_pipeline(
            run_input,
            run_dir=run_dir,
            from_stage=from_stage.value,
            model=model,
        )
        typer.echo(f"Pipeline resumed. Outputs: {result_dir}")
    except Exception as exc:
        logger.exception("pipeline resume failed")
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc


if __name__ == "__main__":
    app()
