#!/usr/bin/env python3
"""
Bridge Engineering Design Engine — Modular Package
====================================================
Design Codes: AASHTO LRFD Bridge Design Specifications (9th Ed, 2020)
              JTG D60-2015 (Chinese highway bridge code)

Usage:
    from bridge_designer import design_bridge
    design = design_bridge(params, design_code="AASHTO")
"""

from .materials import CONCRETE_C40, STEEL_GRADE_500, STRUCTURAL_STEEL, REBAR_SIZES
from .loads import calculate_beam_loads, calculate_arch_loads
from .analysis import analyze_beam_bridge
from .rebar import design_girder_reinforcement, design_deck_reinforcement, design_arch_reinforcement
from .substructure import design_substructure
from .quantities import compute_bill_of_materials, compute_arch_bom
from .beam_bridge import design_beam_bridge
from .prestressed import design_prestressed_bridge
from .steel import design_steel_girder_bridge, design_steel_truss_bridge
from .arch_cable import design_arch_bridge, design_cable_stayed_bridge

import json
import argparse
from pathlib import Path


def design_bridge(params, design_code="AASHTO"):
    """Main design entry point. Returns complete detailed_design dict."""
    dims = params.get("dimensions", {})
    bridge_type = params.get("bridge_type", "beam")

    print("=" * 60)
    print("Bridge Engineering Design Engine v0.4")
    print(f"  Design Code: {design_code}")
    print(f"  Bridge Type: {bridge_type}")
    span_info = dims.get('span_length', '?')
    width_info = dims.get('deck_width', '?')
    print(f"  Span: {span_info}m, Width: {width_info}m")
    print("=" * 60)

    # Dispatch to type-specific designer
    if bridge_type == "arch":
        design = design_arch_bridge(dims, params, design_code)
    elif bridge_type == "cable_stayed":
        design = design_cable_stayed_bridge(dims, params, design_code)
    elif bridge_type == "steel_truss":
        design = design_steel_truss_bridge(dims, params, design_code)
    elif bridge_type == "steel_girder":
        design = design_steel_girder_bridge(dims, params, design_code)
    elif bridge_type == "prestressed_beam":
        design = design_prestressed_bridge(dims, params, design_code)
    else:
        design = design_beam_bridge(dims, params, design_code)

    # Common post-processing
    if "bridge_type" not in design:
        design["bridge_type"] = bridge_type
    design["design_code"] = "AASHTO LRFD" if design_code == "AASHTO" else "JTG D60-2015"
    design["dimensions"] = dims

    # Terrain-adaptive foundation depths
    terrain = params.get("terrain_profile", [])
    design = _adapt_to_terrain(design, terrain, dims)

    return design


def _adapt_to_terrain(design, terrain, dims):
    """Adjust foundation depths based on terrain profile."""
    if not terrain:
        return design
    try:
        z_vals = [p.get("z", 0) for p in terrain]
        if not z_vals:
            return design
        z_range = max(z_vals) - min(z_vals)
        sub = design.get("substructure", {})
        if z_range > 2.0:
            for pier in sub.get("piers", []):
                if "foundation" in pier and "embedment_note" not in pier:
                    pier["embedment_note"] = f"Terrain variation {z_range:.1f}m — verify bearing"
            design["substructure"] = sub
    except (ValueError, TypeError, KeyError):
        pass
    return design


def main():
    parser = argparse.ArgumentParser(
        description="Bridge Engineering Design Engine"
    )
    parser.add_argument("input", help="Path to bridge_params.json")
    parser.add_argument("--output", "-o", default="detailed_design.json",
                        help="Output JSON path")
    parser.add_argument("--design-code", default="AASHTO",
                        choices=["AASHTO", "CHN"],
                        help="Design code (default: AASHTO)")
    parser.add_argument("--live-load", default="HL93",
                        choices=["HL93", "CL1"],
                        help="Live load model (default: HL93)")
    args = parser.parse_args()

    with open(args.input) as f:
        params = json.load(f)

    design = design_bridge(params, args.design_code)

    with open(args.output, "w") as f:
        json.dump(design, f, indent=2)

    print(f"\nDetailed design saved to: {Path(args.output).absolute()}")


if __name__ == "__main__":
    main()
