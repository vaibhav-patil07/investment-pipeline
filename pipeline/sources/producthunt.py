import logging

import httpx

from pipeline.config import PRODUCT_HUNT_TOKEN
from pipeline.models import Candidate, TractionSignal
from pipeline.utils import extract_domain, normalize_url

logger = logging.getLogger(__name__)

PH_GRAPHQL_URL = "https://api.producthunt.com/v2/api/graphql"
REQUEST_TIMEOUT = 20.0

POSTS_QUERY = """
query Posts($first: Int!) {
  posts(order: NEWEST, first: $first) {
    edges {
      node {
        id
        name
        tagline
        url
        website
        votesCount
        createdAt
        makers {
          name
          headline
        }
      }
    }
  }
}
"""


def _has_token() -> bool:
    return bool(PRODUCT_HUNT_TOKEN)


def _graphql(query: str, variables: dict) -> dict:
    headers = {
        "Authorization": f"Bearer {PRODUCT_HUNT_TOKEN}",
        "Content-Type": "application/json",
    }
    with httpx.Client(timeout=REQUEST_TIMEOUT) as client:
        response = client.post(
            PH_GRAPHQL_URL,
            headers=headers,
            json={"query": query, "variables": variables},
        )
        response.raise_for_status()
        payload = response.json()
    if "errors" in payload:
        msg = str(payload["errors"])
        raise RuntimeError(msg)
    return payload.get("data", {})


def search_by_topic(topic: str, max_results: int = 10) -> list[Candidate]:
    if not _has_token():
        logger.warning("PRODUCT_HUNT_TOKEN not set; skipping Product Hunt sourcing")
        return []

    try:
        data = _graphql(POSTS_QUERY, {"first": max_results * 3})
    except (httpx.HTTPError, RuntimeError) as exc:
        logger.warning("product hunt fetch failed", extra={"error": str(exc)})
        return []

    topic_lower = topic.lower()
    topic_terms = [t for t in topic_lower.replace(",", " ").split() if len(t) > 2]

    candidates: list[Candidate] = []
    seen_domains: set[str] = set()

    for edge in data.get("posts", {}).get("edges", []):
        node = edge.get("node", {})
        tagline = (node.get("tagline") or "").lower()
        name = (node.get("name") or "").lower()
        haystack = f"{name} {tagline}"
        if topic_terms and not any(term in haystack for term in topic_terms):
            continue

        website = node.get("website") or node.get("url") or ""
        if not website:
            continue
        website = normalize_url(website)
        domain = extract_domain(website)
        if not domain or domain in seen_domains:
            continue
        seen_domains.add(domain)

        makers = node.get("makers") or []
        founders = [
            f"{m.get('name', 'unknown')} ({m.get('headline') or 'maker'})"
            for m in makers
            if m.get("name")
        ]

        ph_url = node.get("url") or website
        signal = TractionSignal(
            type="ph",
            url=ph_url,
            points=node.get("votesCount"),
            date=(node.get("createdAt") or "")[:10] or None,
            label=node.get("tagline"),
        )

        candidates.append(
            Candidate(
                name=node.get("name") or domain.split(".")[0].title(),
                website=website,
                description=node.get("tagline") or "Product Hunt listing",
                founders=founders,
                traction_signals=[signal],
                source_urls=[ph_url, website],
            )
        )
        if len(candidates) >= max_results:
            break

    logger.info(
        "product hunt sourcing complete",
        extra={"topic": topic, "count": len(candidates)},
    )
    return candidates


def supplement_candidate(candidate: Candidate) -> Candidate:
    """Merge PH maker info when token is available and domain matches."""
    if not _has_token():
        return candidate

    ph_candidates = search_by_topic(candidate.name, max_results=5)
    domain = extract_domain(candidate.website)
    for ph in ph_candidates:
        if extract_domain(ph.website) == domain:
            merged_founders = list(dict.fromkeys(candidate.founders + ph.founders))
            merged_signals = candidate.traction_signals + ph.traction_signals
            merged_sources = list(dict.fromkeys(candidate.source_urls + ph.source_urls))
            return candidate.model_copy(
                update={
                    "name": ph.name or candidate.name,
                    "description": ph.description or candidate.description,
                    "founders": merged_founders,
                    "traction_signals": merged_signals,
                    "source_urls": merged_sources,
                }
            )
    return candidate
