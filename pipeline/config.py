import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CRITERIA_PATH = PROJECT_ROOT / "criteria.md"
RUNS_DIR = PROJECT_ROOT / "runs"
PROMPTS_DIR = Path(__file__).resolve().parent / "llm" / "prompts"

SCHEMA_VERSION = "1.0"

# Artifact filenames
MANIFEST_FILE = "manifest.json"
CANDIDATES_FILE = "01_candidates.json"
ENRICHED_FILE = "02_enriched.json"
ANALYSES_FILE = "03_analyses.json"
MEMOS_DIR = "memos"

# Tunables
MAX_CANDIDATES_DEFAULT = 15
HTTP_TIMEOUT_SECONDS = 15
HTTP_MAX_BYTES = 500_000
LLM_REQUEST_DELAY_SECONDS = float(os.getenv("LLM_REQUEST_DELAY_SECONDS", "1.0"))

# Scoring thresholds (criteria.md)
SCORE_MEETING_THRESHOLD = 72
SCORE_WATCH_THRESHOLD = 52
SCORE_WATCH_FLOOR_TRIGGER = 65
SCORE_MEETING_BUMP_MIN = 68
SCORE_MEETING_BUMP_MAX = 71

# Dimension max scores
MAX_TEAM_SCORE = 25
MAX_PRODUCT_SCORE = 25
MAX_MARKET_SCORE = 20
MAX_TRACTION_SCORE = 20
MAX_THESIS_FIT_SCORE = 10

# API keys / LLM client
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
PRODUCT_HUNT_TOKEN = os.getenv("PRODUCT_HUNT_TOKEN", "")
