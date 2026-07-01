import html
import json
import logging
import re
from pathlib import Path
from typing import Optional, TypeVar
from urllib.parse import urlparse

import httpx
from pydantic import BaseModel

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)


def slugify(name: str) -> str:
    """Convert company name to kebab-case memo filename."""
    slug = name.lower().strip()
    slug = re.sub(r"[^a-z0-9]+", "-", slug)
    slug = slug.strip("-")
    return slug or "unknown"


def topic_to_slug(topic: str, max_length: int = 40) -> str:
    slug = topic.lower().strip()
    slug = re.sub(r"[^a-z0-9]+", "-", slug)
    slug = slug.strip("-")
    return slug[:max_length].rstrip("-")


def extract_domain(url: str) -> Optional[str]:
    try:
        parsed = urlparse(url if "://" in url else f"https://{url}")
        host = parsed.netloc or parsed.path
        host = host.lower().removeprefix("www.")
        return host or None
    except Exception:
        return None


def normalize_url(url: str) -> str:
    url = url.strip()
    if not url.startswith(("http://", "https://")):
        url = f"https://{url}"
    return url


_URL_IN_TEXT_PATTERN = re.compile(r"https?://[^\s<>\"')]+", re.IGNORECASE)
_INVALID_HOSTS = {"", "http", "https", "localhost"}


def sanitize_url(url: str) -> Optional[str]:
    """Return a fetchable URL or None if the value is malformed."""
    if not url or not url.strip():
        return None

    decoded = html.unescape(url.strip())
    while True:
        collapsed = re.sub(r"^(https?://)(?:https?://)+", r"\1", decoded, count=1)
        if collapsed == decoded:
            break
        decoded = collapsed

    candidates = _URL_IN_TEXT_PATTERN.findall(decoded)
    if not candidates:
        candidates = [normalize_url(decoded)]

    for candidate in candidates:
        cleaned = candidate.rstrip(".,;:!?)>]")
        try:
            parsed = urlparse(cleaned)
            httpx.URL(cleaned)
        except Exception:
            continue

        if parsed.scheme not in ("http", "https"):
            continue

        host = parsed.netloc.lower().removeprefix("www.")
        if not host or host in _INVALID_HOSTS or "." not in host:
            continue

        return cleaned

    return None


def write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    logger.info("wrote artifact", extra={"path": str(path)})


def read_json(path: Path) -> object:
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def load_models(path: Path, model_cls: type[T]) -> list[T]:
    raw = read_json(path)
    if not isinstance(raw, list):
        msg = f"Expected list in {path}"
        raise ValueError(msg)
    return [model_cls.model_validate(item) for item in raw]


def dump_models(models: list[BaseModel]) -> list[dict]:
    return [m.model_dump(mode="json") for m in models]
