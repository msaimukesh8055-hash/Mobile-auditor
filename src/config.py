"""Configuration loading: config.yaml, selectors.yaml, and .env secrets.

Central so every module reads config the same way and secrets never leak into
YAML. Import ``load_config`` / ``load_selectors`` / ``get_secret``.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config.yaml"
SELECTORS_PATH = ROOT / "selectors.yaml"

# Load .env once, at import time. Missing file is fine (e.g. CI); callers that
# actually need a secret will raise via get_secret().
load_dotenv(ROOT / ".env")


def _read_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {path}")
    with path.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def load_config() -> dict[str, Any]:
    return _read_yaml(CONFIG_PATH)


def load_selectors() -> dict[str, Any]:
    return _read_yaml(SELECTORS_PATH)


def get_secret(name: str, *, required: bool = True) -> str | None:
    """Fetch a secret from the environment (populated from .env)."""
    val = os.environ.get(name)
    if required and not val:
        raise RuntimeError(
            f"Missing required secret '{name}'. Copy .env.example to .env and set it."
        )
    return val


def resolve_path(rel: str) -> Path:
    """Resolve a config path relative to the project root."""
    p = Path(rel)
    return p if p.is_absolute() else ROOT / p
