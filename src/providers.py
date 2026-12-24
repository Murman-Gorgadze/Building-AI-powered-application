"""The table (Lab 11): the only file that names a model or a supplier.

Everything else asks for a path by name: "cheap", "free", "judge". tests/test_seam.py checks that.

    PROVIDERS   supplier name -> (base URL, the NAME of the environment variable that holds its key)
    PATHS       path name     -> (supplier name, model name)
    DEFAULT     the path the product uses when nobody says otherwise. Moving it is one setting:
                    FANRESERVE_PATH=free python -m src.act "..."
    PRICES      USD per million tokens (in, out), with the date they were read
    where()     path name -> (URL, key, model). Only src/llm.py calls it for the key.
"""
from __future__ import annotations

import os

PROVIDERS = {
    "openrouter": ("https://openrouter.ai/api/v1", "OPENROUTER_API_KEY"),
}

PATHS = {
    "cheap": ("openrouter", "google/gemini-3.8-flash"),                 # the product default since Week 4; needs credit
    "free": ("openrouter", "nvidia/nemotron-3.5-lightning:free"),       # answered in the golden gate until 0013
    "backup": ("openrouter", "particle-ai/particle-1:free"),            # plan B, and what the golden gate asks (0013)
    "judge": ("openrouter", "nvidia/nemotron-3.5-super-vl:free"),       # grades (0013); never its own maker's answers
    "judge-2": ("openrouter", "google/gemma-4-31b-it:free"),            # asked only when the judge is unreachable
    "judge-3": ("openrouter", "google/gemma-4-26b-a4b-it:free"),
}

PATH_VARIABLE = "FANRESERVE_PATH"
DEFAULT = "cheap"

PRICES = {
    "google/gemini-3.8-flash": (0.825, 4.125),
    "nvidia/nemotron-3.5-lightning:free": (0.0, 0.0),
    "particle-ai/particle-1:free": (0.0, 0.0),
    "nvidia/nemotron-3.5-super-vl:free": (0.0, 0.0),
    "google/gemma-4-31b-it:free": (0.0, 0.0),
    "google/gemma-4-26b-a4b-it:free": (0.0, 0.0),
}
PRICES_CHECKED = "2026-12-23"                   # openrouter.ai/api/v1/models


def current(path: str | None = None) -> str:
    """The path in use: the one asked for, else FANRESERVE_PATH, else DEFAULT. Read at call time."""
    return path or os.environ.get(PATH_VARIABLE) or DEFAULT


def where(path: str | None = None) -> tuple[str, str, str]:
    """The URL, the key and the model for one path. A name that is not in PATHS is a KeyError."""
    provider, model = PATHS[current(path)]
    url, key = PROVIDERS[provider]
    return url, os.environ.get(key, "") if key else "none", model


def maker(path: str | None = None) -> str:
    """Who made the model on this path: a judge never grades its own maker's answers."""
    return PATHS[current(path)][1].split("/")[0]


def key_name(path: str | None = None) -> str | None:
    """The name of the variable a path needs, for a clear error message. Never its value."""
    return PROVIDERS[PATHS[current(path)][0]][1]
