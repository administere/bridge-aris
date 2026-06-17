#!/usr/bin/env python3
"""
Centralized configuration for the Bridge Skill pipeline.

All paths, defaults, and environment-specific settings are defined here.
Override via environment variables or by creating a bridge_config.local.json.
"""

import json
import os
from pathlib import Path

# ── Project root ──
BRIDGE_SKILL_DIR = Path(os.environ.get(
    "BRIDGE_SKILL_DIR",
    Path(__file__).parent.resolve()
))

# ── Conda environment ──
CONDA_ENV = os.environ.get("BRIDGE_CONDA_ENV", "bridge_skill")
CONDA_EXE = os.environ.get("CONDA_EXE", "conda")

# ── FreeCAD ──
# Prefer conda-managed freecadcmd; fall back to system
_FREECAD_CANDIDATES = [
    os.environ.get("FREECAD_CMD", ""),
    str(Path.home() / "miniconda3" / "envs" / CONDA_ENV / "bin" / "freecadcmd"),
    str(Path.home() / "miniconda3" / "bin" / "freecadcmd"),
    "freecadcmd",
]
FREECAD_CMD = next((c for c in _FREECAD_CANDIDATES if c and Path(c).exists()), "freecadcmd")

# ── Output defaults ──
OUTPUT_DIR = os.environ.get("BRIDGE_OUTPUT_DIR", "./bridge_output")

# ── Pipeline defaults ──
DEFAULT_SPAN = 30.0
DEFAULT_WIDTH = 8.0
DEFAULT_PIER_HEIGHT = 5.0
DEFAULT_VOXEL_SIZE = 0.1
DEFAULT_RANSAC_THRESHOLD = 0.15
DEFAULT_DBSCAN_EPS = 0.5
DEFAULT_DBSCAN_MIN_POINTS = 30

# ── Design defaults ──
DEFAULT_DESIGN_CODE = "AASHTO"
DEFAULT_LIVE_LOAD = "HL93"

# ── Validated schema version ──
SCHEMA_VERSION = "0.4.0"


def load_local_overrides():
    """Load optional local config overrides from bridge_config.local.json."""
    local_path = BRIDGE_SKILL_DIR / "bridge_config.local.json"
    if local_path.exists():
        try:
            with open(local_path) as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            pass
    return {}


# Apply local overrides to module globals
_overrides = load_local_overrides()
for _key, _val in _overrides.items():
    if _key.isupper() and _key in globals():
        globals()[_key] = _val
