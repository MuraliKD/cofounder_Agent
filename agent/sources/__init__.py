"""Pluggable candidate sources.

A source is any object with:
    name: str
    fetch() -> list[dict]          # candidates: id, name, headline, skills[list], location, source
    enrich(candidate) -> dict      # optional extra lookups; return the candidate (possibly with more fields)

Turn sources on with CANDIDATE_SOURCES in .env, e.g. CANDIDATE_SOURCES=mock,csv
To add one (Luma, YC cofounder matching, LinkedIn, Boardy...): write a module here with a class
like MockSource, then add it to REGISTRY below. Nothing else in the agent changes.

Ids must be stable across runs (e.g. "linkedin:<profile-slug>"), because the graph MERGEs on them.
"""
import os

from .base import Source
from .csv_source import CsvSource
from .linkedin import LinkedInSource
from .luma import LumaSource
from .manual_csv import BoardySource, ManualCsvSource, YcCofounderMatchingSource
from .mock import MockSource

REGISTRY: dict[str, type[Source]] = {
    "mock": MockSource,
    "csv": CsvSource,
    "linkedin": LinkedInSource,
    "luma": LumaSource,
    "yc_cfm": YcCofounderMatchingSource,
    "boardy": BoardySource,
    "manual": ManualCsvSource,
}


def enabled() -> list[Source]:
    names = [n.strip() for n in os.getenv("CANDIDATE_SOURCES", "mock").split(",") if n.strip()]
    return [REGISTRY[n]() for n in names]


def by_name(name: str) -> Source:
    return REGISTRY[name]()
