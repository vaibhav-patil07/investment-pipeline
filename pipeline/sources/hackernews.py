import logging
from datetime import datetime, timezone
from typing import Optional
from urllib.parse import urlparse

import httpx

from pipeline.models import Candidate, TractionSignal
from pipeline.utils import extract_domain, normalize_url, sanitize_url

logger = logging.getLogger(__name__)

HN_ALGOLIA_URL = "https://hn.algolia.com/api/v1/search"
REQUEST_TIMEOUT = 20.0


def _parse_timestamp(unix_ts: Optional[int]) -> Optional[str]:
    if unix_ts is None:
        return None
    return datetime.fromtimestamp(unix_ts, tz=timezone.utc).strftime("%Y-%m-%d")


def _is_likely_startup_url(url: str) -> bool:
    domain = extract_domain(url)
    if not domain:
        return False
    blocked = {
        "github.com",
        "news.ycombinator.com",
        "medium.com",
        "substack.com",
        "twitter.com",
        "x.com",
        "linkedin.com",
        "youtube.com",
        "reddit.com",
        "wikipedia.org",
        "arxiv.org",
        "chromewebstore.google.com",
    }
    return domain not in blocked and not domain.endswith(".github.io")


def _extract_website_from_hit(hit: dict) -> Optional[str]:
    url = hit.get("url") or ""
    if url:
        cleaned = sanitize_url(url)
        if cleaned and _is_likely_startup_url(cleaned):
            return cleaned

    story_text = hit.get("story_text") or hit.get("comment_text") or ""
    for token in story_text.split():
        if token.startswith("http"):
            cleaned = sanitize_url(token.strip("()[]>,."))
            if cleaned and _is_likely_startup_url(cleaned):
                return cleaned
    return None


def _hit_to_candidate(hit: dict) -> Optional[Candidate]:
    website = _extract_website_from_hit(hit)
    if not website:
        return None

    domain = extract_domain(website) or website
    title = (hit.get("title") or hit.get("story_title") or domain).strip()
    hn_url = f"https://news.ycombinator.com/item?id={hit.get('objectID', '')}"

    signal = TractionSignal(
        type="hn",
        url=hn_url,
        points=hit.get("points"),
        comments=hit.get("num_comments"),
        date=_parse_timestamp(hit.get("created_at_i")),
        label=title,
    )

    author = hit.get("author")
    founders = [f"HN poster: {author}"] if author else []

    return Candidate(
        name=domain.split(".")[0].title(),
        website=website,
        description=title,
        founders=founders,
        traction_signals=[signal],
        source_urls=[hn_url, website],
    )


def search_stories(query: str, max_hits: int = 50) -> list[dict]:
    params = {
        "query": query,
        "tags": "story",
        "hitsPerPage": max_hits,
    }
    with httpx.Client(timeout=REQUEST_TIMEOUT) as client:
        response = client.get(HN_ALGOLIA_URL, params=params)
        response.raise_for_status()
        data = response.json()
    return data.get("hits", [])


def search_candidates(query: str, max_results: int = 20) -> list[Candidate]:
    hits = search_stories(query, max_hits=max_results * 3)
    candidates: list[Candidate] = []
    seen_domains: set[str] = set()

    for hit in hits:
        candidate = _hit_to_candidate(hit)
        if candidate is None:
            continue

        domain = extract_domain(candidate.website)
        if not domain or domain in seen_domains:
            continue

        seen_domains.add(domain)
        candidates.append(candidate)
        if len(candidates) >= max_results:
            break

    candidates.sort(
        key=lambda c: (
            c.traction_signals[0].points or 0,
            c.traction_signals[0].comments or 0,
        ),
        reverse=True,
    )
    logger.info(
        "hn sourcing complete",
        extra={"query": query, "count": len(candidates)},
    )
    return candidates


def candidate_from_url(url: str) -> Candidate:
    normalized = sanitize_url(url) or sanitize_url(normalize_url(url))
    if not normalized:
        normalized = normalize_url(url)
    domain = extract_domain(normalized) or normalized
    name = domain.split(".")[0].title()
    return Candidate(
        name=name,
        website=normalized,
        description=f"Direct URL input: {domain}",
        founders=[],
        traction_signals=[],
        source_urls=[normalized],
    )
