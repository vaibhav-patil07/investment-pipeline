import pytest

from pipeline.sources.hackernews import _hit_to_candidate, candidate_from_url
from pipeline.utils import extract_domain, sanitize_url, slugify, topic_to_slug


def test_slugify_company_name():
    assert slugify("Acme AI, Inc.") == "acme-ai-inc"


def test_topic_to_slug_truncates():
    slug = topic_to_slug("AI agents for small and medium businesses worldwide")
    assert len(slug) <= 40


def test_extract_domain():
    assert extract_domain("https://www.example.com/path") == "example.com"


def test_candidate_from_url():
    c = candidate_from_url("https://stripe.com")
    assert c.website.startswith("https://")
    assert "stripe.com" in c.website


def test_hit_to_candidate_parses_hn_story():
    hit = {
        "title": "Launch HN: Example (YC W25) – AI for invoices",
        "url": "https://example.com",
        "objectID": "12345",
        "points": 100,
        "num_comments": 42,
        "created_at_i": 1717200000,
        "author": "founder1",
    }
    candidate = _hit_to_candidate(hit)
    assert candidate is not None
    assert candidate.website == "https://example.com"
    assert candidate.traction_signals[0].points == 100


def test_sanitize_url_rejects_malformed_hn_url():
    raw = "https://https:&#x2F;&#x2F;github.com&#x2F;facebookresearch&#x2F;faiss&#x2F;issues&#x2F;4739<p>THE"
    cleaned = sanitize_url(raw)
    assert cleaned == "https://github.com/facebookresearch/faiss/issues/4739"


def test_sanitize_url_rejects_bare_scheme_host():
    assert sanitize_url("https://http") is None
