#!/usr/bin/env python3
"""
Input validation for Bridge Skill pipeline data interchange.
Ensures data integrity between pipeline stages.
"""

import json
from pathlib import Path


# ── bridge_params.json schema ──
BRIDGE_PARAMS_SCHEMA = {
    "required": ["bridge_type", "dimensions", "deck_elevation", "ground_elevation"],
    "dimensions_required": ["span_length", "deck_width", "deck_elevation"],
    "bridge_types": ["beam", "arch", "truss", "auto", "prestressed_beam",
                     "steel_girder", "steel_truss", "cable_stayed"],
    "min_span": 1.0,
    "max_span": 2000.0,
    "min_width": 1.0,
    "max_width": 100.0,
}


def validate_bridge_params(params, strict=False):
    """Validate bridge_params.json structure. Returns (ok, errors)."""
    errors = []

    # Required top-level keys
    for key in BRIDGE_PARAMS_SCHEMA["required"]:
        if key not in params:
            errors.append(f"Missing required key: '{key}'")

    # Validate dimensions
    dims = params.get("dimensions", {})
    for key in BRIDGE_PARAMS_SCHEMA["dimensions_required"]:
        if key not in dims:
            errors.append(f"Missing dimension: '{key}'")

    # Validate bridge type
    bt = params.get("bridge_type", "")
    if bt not in BRIDGE_PARAMS_SCHEMA["bridge_types"]:
        errors.append(f"Unknown bridge_type: '{bt}'")

    # Range checks
    span = dims.get("span_length", 0)
    if not (BRIDGE_PARAMS_SCHEMA["min_span"] <= span <= BRIDGE_PARAMS_SCHEMA["max_span"]):
        errors.append(f"span_length {span}m out of range "
                      f"({BRIDGE_PARAMS_SCHEMA['min_span']}-{BRIDGE_PARAMS_SCHEMA['max_span']})")

    width = dims.get("deck_width", 0)
    if not (BRIDGE_PARAMS_SCHEMA["min_width"] <= width <= BRIDGE_PARAMS_SCHEMA["max_width"]):
        errors.append(f"deck_width {width}m out of range")

    # Warnings (non-fatal)
    warnings = []
    if dims.get("num_piers", 0) == 0 and span > 20:
        warnings.append("No piers detected for span > 20m — check point cloud quality")
    if not params.get("centerline"):
        warnings.append("No centerline data — downstream geometry may be inaccurate")

    if strict and errors:
        return False, errors + warnings

    return len(errors) == 0, errors + warnings


def validate_detailed_design(design):
    """Validate detailed_design.json structure. Returns (ok, errors)."""
    errors = []

    required = ["bridge_type", "design_code", "superstructure", "quantities"]
    for key in required:
        if key not in design:
            errors.append(f"Missing required key: '{key}'")

    qty = design.get("quantities", {})
    if "total_concrete_m3" not in qty:
        errors.append("Missing total_concrete_m3 in quantities")
    if "total_rebar_kg" not in qty:
        errors.append("Missing total_rebar_kg in quantities")

    # Check for physically impossible values
    sup = design.get("superstructure", {})
    for depth_key in ["girder_depth", "rib_depth"]:
        if depth_key in sup and sup[depth_key] <= 0:
            errors.append(f"{depth_key} must be positive")

    return len(errors) == 0, errors


def validate_pipeline_output(params_path, design_path=None):
    """Validate both pipeline outputs. Prints results and returns exit code."""
    all_ok = True

    with open(params_path) as f:
        params = json.load(f)
    ok, msgs = validate_bridge_params(params, strict=False)
    status = "✅" if ok else "⚠️"
    print(f"{status} bridge_params.json: {len(msgs)} issue(s)")
    for m in msgs:
        print(f"   {'❌' if 'Missing' in m or 'out of range' in m else '⚠️'}  {m}")
    if not ok:
        all_ok = False

    if design_path and Path(design_path).exists():
        with open(design_path) as f:
            design = json.load(f)
        ok, msgs = validate_detailed_design(design)
        status = "✅" if ok else "❌"
        print(f"{status} detailed_design.json: {len(msgs)} issue(s)")
        for m in msgs:
            print(f"   ❌ {m}")
        if not ok:
            all_ok = False

    return 0 if all_ok else 1


if __name__ == "__main__":
    import sys
    params_file = sys.argv[1] if len(sys.argv) > 1 else "bridge_params.json"
    design_file = sys.argv[2] if len(sys.argv) > 2 else None
    sys.exit(validate_pipeline_output(params_file, design_file))
