import logging
import time
from pathlib import Path
from typing import Optional

from openai import OpenAI

from pipeline.config import (
    CRITERIA_PATH,
    LLM_REQUEST_DELAY_SECONDS,
    OPENAI_API_KEY,
    OPENAI_BASE_URL,
    OPENAI_MODEL,
    PROMPTS_DIR,
)

logger = logging.getLogger(__name__)


def load_prompt(name: str) -> str:
    path = PROMPTS_DIR / name
    return path.read_text(encoding="utf-8")


def load_criteria() -> str:
    return CRITERIA_PATH.read_text(encoding="utf-8")


class LLMClient:
    def __init__(self, model: Optional[str] = None) -> None:
        if not OPENAI_API_KEY:
            msg = "OPENAI_API_KEY is not set. Copy .env.example to .env and add your key."
            raise ValueError(msg)
        self.model = model or OPENAI_MODEL
        client_kwargs = {"api_key": OPENAI_API_KEY}
        if OPENAI_BASE_URL:
            client_kwargs["base_url"] = OPENAI_BASE_URL
        self.client = OpenAI(**client_kwargs)

    def analyze_startup(self, candidate_payload: dict, criteria: str) -> dict:
        system_prompt = load_prompt("analysis_system.txt")
        user_template = load_prompt("analysis_user.txt")
        user_prompt = user_template.format(
            criteria=criteria,
            candidate_json=candidate_payload,
        )

        last_error: Optional[Exception] = None
        for attempt in range(2):
            try:
                response = self.client.chat.completions.create(
                    model=self.model,
                    response_format={"type": "json_object"},
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    temperature=0.2,
                )
                content = response.choices[0].message.content or "{}"
                import json

                result = json.loads(content)
                time.sleep(LLM_REQUEST_DELAY_SECONDS)
                return result
            except Exception as exc:
                last_error = exc
                logger.warning(
                    "llm request failed",
                    extra={"attempt": attempt + 1, "error": str(exc)},
                )
                time.sleep(2**attempt)

        if last_error:
            raise last_error
        return {}
