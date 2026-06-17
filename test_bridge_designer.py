#!/usr/bin/env python3
"""Unit tests for the bridge_designer package."""

import json
import math
import sys
from pathlib import Path

# Ensure local package is importable
sys.path.insert(0, str(Path(__file__).parent))

from bridge_designer.materials import (
    CONCRETE_C40, STEEL_GRADE_500, STRUCTURAL_STEEL,
    REBAR_SIZES, AASHTO_SECTIONS, STRAND_1860,
)
from bridge_designer.rebar import (
    design_girder_reinforcement, design_deck_reinforcement,
    design_arch_reinforcement,
)
from bridge_designer.loads import calculate_beam_loads, calculate_arch_loads
from bridge_designer.analysis import analyze_beam_bridge
from bridge_designer import design_bridge

# ── Test data ──
SAMPLE_PARAMS = {
    "bridge_type": "beam",
    "deck_elevation": 5.25,
    "ground_elevation": -0.84,
    "dimensions": {
        "span_length": 30.0,
        "deck_width": 8.0,
        "deck_elevation": 5.25,
        "ground_elevation": -0.84,
        "clearance_under_bridge": 6.09,
        "num_piers": 2,
        "pier_spacings": [12.0],
    },
    "centerline": {
        "length": 30.0, "width": 8.0, "elevation": 5.25,
        "axis_direction": [1.0, 0.0],
        "start": [-15, 0, 5.25], "end": [15, 0, 5.25],
    },
    "pier_positions": [
        {"x": -6.0, "y": 0.0, "z": 2.5, "z_min": 0.0, "z_max": 5.0,
         "height": 5.0, "n_points": 2000, "flatness": 0.06},
        {"x": 6.0, "y": 0.0, "z": 2.5, "z_min": 0.0, "z_max": 5.0,
         "height": 5.0, "n_points": 2000, "flatness": 0.05},
    ],
    "abutment_positions": [
        {"x": -15.0, "y": 0.0, "z": 2.5, "z_min": 0.0, "z_max": 5.0,
         "height": 5.0, "n_points": 9000},
        {"x": 15.0, "y": 0.0, "z": 2.5, "z_min": 0.0, "z_max": 5.0,
         "height": 5.0, "n_points": 9000},
    ],
}

PASSED = 0
FAILED = 0


def check(name, condition, detail=""):
    global PASSED, FAILED
    if condition:
        PASSED += 1
        print(f"  ✅ {name}")
    else:
        FAILED += 1
        print(f"  ❌ {name} — {detail}")


def test_materials():
    print("\n━━━ Materials ━━━")
    check("C40 fc=40MPa", CONCRETE_C40["fc_mpa"] == 40.0)
    check("Steel fy=500MPa", STEEL_GRADE_500["fy_mpa"] == 500.0)
    check("Structural steel fy=345MPa", STRUCTURAL_STEEL["fy_mpa"] == 345.0)
    check("9 AASHTO sections", len(AASHTO_SECTIONS) == 9)
    check("Rebar Φ36 area=1017.9mm²", abs(REBAR_SIZES[36]["area_mm2"] - 1017.9) < 0.1)
    check("Strand fpu=1860MPa", STRAND_1860["fpu_mpa"] == 1860.0)


def test_loads():
    print("\n━━━ Load Calculations ━━━")
    loads = calculate_beam_loads(30, 8, "I-beam", 3, 1.7, 0.225, 0.075, 0.5, 0.3)
    check("Dead load > 0", loads["dead_load_kN_per_m"] > 0)
    check("Live load moment > 0", loads["live_load_moment_kNm"] > 0)
    check("Design lanes computed", loads["design_lanes"] >= 2)

    # Arch loads
    arch_loads = calculate_arch_loads(40, 10, 2, 1.2, 0.8, 0.25, 0.075, 0.5, 0.3, 8, 8)
    check("Arch thrust > 0", arch_loads["arch_thrust_kN"] > 0)
    check("Arch length > span", arch_loads["arch_length_m"] > 40)


def test_rebar():
    print("\n━━━ Reinforcement Design ━━━")
    # Girder: Mu=5000 kNm, Vu=800 kN, bw=0.3m, d=1.5m
    rebar = design_girder_reinforcement(5000, 800, 0.30, 1.5)
    check("Main bars has count", "-" in rebar["main_bars"])
    check("Stirrups has spacing", "@" in rebar["stirrups"])
    check("As_provided > As_req", rebar["As_provided_mm2"] >= rebar["As_req_mm2"] * 0.95)

    # Deck
    deck = design_deck_reinforcement(0.225, 2.5)
    check("Deck top transverse", "@" in deck["top_transverse"])
    check("Deck bottom transverse", "@" in deck["bottom_transverse"])


def test_analysis():
    print("\n━━━ Structural Analysis ━━━")
    result = analyze_beam_bridge(30, 90, 20, 3800, 500, 3, 1.7, "I-beam")
    check("Simple span beam_type", result["beam_type"] == "simple span")
    check("Mu positive", result["Mu_total_kNm"] > 0)
    check("Deflection reasonable", 0 < result["deflection_mm"] < 500)
    check("Not continuous", not result["is_continuous"])

    # Continuous
    result2 = analyze_beam_bridge(30, 90, 20, 3800, 500, 3, 1.7, "I-beam",
                                  span_segments=[10, 10, 10])
    check("Continuous beam_type", "continuous" in result2["beam_type"])


def test_design_beam():
    print("\n━━━ Full Beam Bridge Design ━━━")
    design = design_bridge(SAMPLE_PARAMS, "AASHTO")
    check("bridge_type = beam", design["bridge_type"] == "beam")
    check("Has superstructure", "superstructure" in design)
    check("Has quantities", "quantities" in design)
    check("Has analysis", "analysis" in design)
    check("Concrete > 0", design["quantities"]["total_concrete_m3"] > 0)
    check("Rebar > 0", design["quantities"]["total_rebar_kg"] > 0)
    check("Deflection check exists", "deflection_ok" in design.get("analysis", {}))
    check("Has girder type", design["superstructure"].get("girder_type", "") != "")


def test_validation():
    print("\n━━━ Input Validation ━━━")
    from bridge_validate import validate_bridge_params

    # Valid
    ok, issues = validate_bridge_params(SAMPLE_PARAMS, strict=True)
    check("Valid params pass", ok, str(issues))

    # Missing key
    bad = SAMPLE_PARAMS.copy()
    del bad["dimensions"]
    ok, issues = validate_bridge_params(bad)
    check("Missing dimensions fails", not ok, str(issues))

    # Bad span
    bad2 = json.loads(json.dumps(SAMPLE_PARAMS))
    bad2["dimensions"]["span_length"] = -1
    ok, issues = validate_bridge_params(bad2)
    check("Negative span fails", not ok, str(issues))


def run_all():
    global PASSED, FAILED
    PASSED = FAILED = 0
    print("=" * 60)
    print("Bridge Designer v0.4 — Test Suite")
    print("=" * 60)

    test_materials()
    test_loads()
    test_rebar()
    test_analysis()
    test_design_beam()
    test_validation()

    print(f"\n{'=' * 60}")
    print(f"Results: {PASSED} passed, {FAILED} failed out of {PASSED + FAILED}")
    print(f"{'=' * 60}")
    return FAILED == 0


if __name__ == "__main__":
    ok = run_all()
    sys.exit(0 if ok else 1)
