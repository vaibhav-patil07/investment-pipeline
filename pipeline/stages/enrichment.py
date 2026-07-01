import logging
import re
from pathlib import Path
from typing import Optional, Tuple

import httpx
from bs4 import BeautifulSoup

from pipeline.config import (
    CANDIDATES_FILE,
    ENRICHED_FILE,
    HTTP_MAX_BYTES,
    HTTP_TIMEOUT_SECONDS,
)
from pipeline.models import (
    Candidate,
    EnrichedCandidate,
    GitHubSignal,
    TractionSignal,
)
from pipeline.utils import dump_models, load_models, sanitize_url, write_json

logger = logging.getLogger(__name__)

GITHUB_URL_PATTERN = re.compile(
    r"https?://(?:www\.)?github\.com/[\w.-]+/[\w.-]+",
    re.IGNORECASE,
)


def _fetch_text(url: str) -> Optional[str]:
    safe_url = sanitize_url(url)
    if not safe_url:
        logger.warning("invalid url skipped", extra={"url": url})
        return None
    try:
        with httpx.Client(
            timeout=HTTP_TIMEOUT_SECONDS,
            follow_redirects=True,
            headers={"User-Agent": "investment-pipeline/0.1"},
        ) as client:
            response = client.get(safe_url)
            response.raise_for_status()
            content = response.content[:HTTP_MAX_BYTES]
            return content.decode("utf-8", errors="replace")
    except (httpx.HTTPError, httpx.InvalidURL, ValueError) as exc:
        logger.warning("fetch failed", extra={"url": safe_url, "error": str(exc)})
        return None


def _extract_visible_text(html: str, max_chars: int = 8000) -> str:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "nav", "footer", "header"]):
        tag.decompose()
    text = " ".join(soup.stripped_strings)
    return text[:max_chars]


def _extract_meta(html: str) -> Tuple[Optional[str], Optional[str]]:
    soup = BeautifulSoup(html, "html.parser")
    title = soup.title.string.strip() if soup.title and soup.title.string else None
    meta = soup.find("meta", attrs={"name": "description"})
    description = meta.get("content") if meta else None
    if not description:
        og = soup.find("meta", property="og:description")
        description = og.get("content") if og else None
    return title, description


def _find_github_url(html: str) -> Optional[str]:
    match = GITHUB_URL_PATTERN.search(html)
    return match.group(0) if match else None


def _fetch_github_signal(url: str) -> Optional[GitHubSignal]:
    api_url = url.replace("https://github.com/", "https://api.github.com/repos/")
    api_url = api_url.replace("http://github.com/", "https://api.github.com/repos/")
    try:
        with httpx.Client(
            timeout=HTTP_TIMEOUT_SECONDS,
            headers={"User-Agent": "investment-pipeline/0.1"},
        ) as client:
            response = client.get(api_url)
            if response.status_code != 200:
                return GitHubSignal(url=url)
            data = response.json()
            pushed = data.get("pushed_at")
            return GitHubSignal(
                url=url,
                stars=data.get("stargazers_count"),
                last_commit_date=pushed[:10] if pushed else None,
            )
    except httpx.HTTPError as exc:
        logger.warning("github fetch failed", extra={"url": url, "error": str(exc)})
        return GitHubSignal(url=url)


def _enrich_one(candidate: Candidate) -> EnrichedCandidate:
    base = EnrichedCandidate(**candidate.model_dump())
    website = sanitize_url(candidate.website)
    if not website:
        logger.warning(
            "candidate has invalid website",
            extra={"candidate_name": candidate.name, "website": candidate.website},
        )
        return base.model_copy(update={"enrichment_status": "failed"})

    homepage_html = _fetch_text(website)
    if not homepage_html:
        return base.model_copy(update={"enrichment_status": "failed"})

    title, description = _extract_meta(homepage_html)
    homepage_text = _extract_visible_text(homepage_html)

    about_url = f"{website.rstrip('/')}/about"
    about_html = _fetch_text(about_url)
    about_text = _extract_visible_text(about_html) if about_html else None

    github_url = _find_github_url(homepage_html) or (
        _find_github_url(about_html) if about_html else None
    )
    github = _fetch_github_signal(github_url) if github_url else None

    traction_signals = list(candidate.traction_signals)
    if github and github.stars:
        traction_signals.append(
            TractionSignal(
                type="github",
                url=github.url or github_url or "",
                points=github.stars,
                date=github.last_commit_date,
                label="GitHub stars",
            )
        )

    status = "complete" if homepage_text else "partial"
    return base.model_copy(
        update={
            "enrichment_status": status,
            "page_title": title,
            "meta_description": description,
            "homepage_text": homepage_text,
            "about_text": about_text,
            "github": github,
            "traction_signals": traction_signals,
        }
    )


def run(run_dir: Path) -> list[EnrichedCandidate]:
    logger.info("starting enrichment stage", extra={"run_dir": str(run_dir)})
    candidates = load_models(run_dir / CANDIDATES_FILE, Candidate)
    enriched = [_enrich_one(c) for c in candidates]
    write_json(run_dir / ENRICHED_FILE, dump_models(enriched))
    logger.info("enrichment complete", extra={"count": len(enriched)})
    return enriched
