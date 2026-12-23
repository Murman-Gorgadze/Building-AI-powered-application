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
    "free": ("openrouter", "nvidia/nemotron-3.5-lightning:free"),       # the golden gate answers on this one
    "backup": ("openrouter", "particle-ai/particle-1:free"),            # plan B: another maker, the same gateway
    "judge": ("openrouter", "recursive/flint-v1.1:free"),               # grades; never the family that answers
    "judge-2": ("openrouter", "google/gemma-4-31b-it:free"),            # asked only when the judge is unreachable
    "judge-3": ("openrouter", "google/gemma-4-26b-a4b-it:free"),
}

PATH_VARIABLE = "FANRESERVE_PATH"
DEFAULT = "cheap"

PRICES = {
    "google/gemini-3.8-flash": (0.825, 4.125),
    "nvidia/nemotron-3.5-lightning:free": (0.0, 0.0),
    "particle-ai/particle-1:free": (0.0, 0.0),
    "recursive/flint-v1.1:free": (0.0, 0.0),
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


def key_name(path: str | None = None) -> str | None:
    """The name of the variable a path needs, for a clear error message. Never its value."""
    return PROVIDERS[PATHS[current(path)][0]][1]
