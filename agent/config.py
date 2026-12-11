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
USE_LLM = bool(os.getenv("OPENAI_API_KEY")) and os.getenv("MOCK_LLM") != "1"
LLM_MODEL = os.getenv("CREWAI_LLM", "openai/gpt-4o-mini")
OTLP_ENDPOINT = os.getenv("NASIKO_OTLP_ENDPOINT", "")


def startup_profile() -> dict:
    return json.loads((DATA / "minime.json").read_text())
