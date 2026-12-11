import json

from ..config import DATA
from .base import Source


class MockSource(Source):
    """12 sample people from data/candidates.json."""
    name = "mock"

    def fetch(self) -> list[dict]:
        return json.loads((DATA / "candidates.json").read_text())
