"""Settings, loaded once from .env."""
import json
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
load_dotenv(ROOT / ".env")

WORKFLOW_ID = os.getenv("WORKFLOW_ID", "minime-cofounder-search")  # fixed id = resume, not restart
STEP_DELAY = float(os.getenv("STEP_DELAY", "1.5"))
GRAPH_PATH = str(DATA / "graph.rl")
RUN_LOG = DATA / "run_log.jsonl"
# Any one LLM key turns on real CrewAI scoring. Anthropic is preferred when both are set.
_HAS_ANTHROPIC = bool(os.getenv("ANTHROPIC_API_KEY"))
_HAS_OPENAI = bool(os.getenv("OPENAI_API_KEY"))
USE_LLM = (_HAS_ANTHROPIC or _HAS_OPENAI) and os.getenv("MOCK_LLM") != "1"
LLM_MODEL = os.getenv("CREWAI_LLM") or ("anthropic/claude-haiku-5-5" if _HAS_ANTHROPIC else "openai/gpt-4o-mini")
OTLP_ENDPOINT = os.getenv("NASIKO_OTLP_ENDPOINT", "")


def startup_profile() -> dict:
    return json.loads((DATA / "minime.json").read_text())
