"""
config.py / logging
-------------------
Loads config.yaml and sets up logging. All tunable thresholds live in the YAML
file so you never edit code to change behaviour (and so you can see exactly
which knobs exist).
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

import yaml


def load_config(path: str | Path = "config.yaml") -> dict:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(
            f"Config not found at {path}. Copy config.yaml from the repo root."
        )
    with open(path) as f:
        return yaml.safe_load(f)


def setup_logging(level: str = "INFO", logfile: str | None = "scanner.log") -> None:
    handlers: list[logging.Handler] = [logging.StreamHandler(sys.stdout)]
    if logfile:
        handlers.append(logging.FileHandler(logfile))
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)-7s %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=handlers,
    )
