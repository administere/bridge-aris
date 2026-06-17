#!/usr/bin/env python3
"""Beam/girder bridge superstructure design — AASHTO LRFD / JTG D60."""

from .materials import CONCRETE_C40, STEEL_GRADE_500
from .loads import calculate_beam_loads
from .analysis import analyze_beam_bridge
from .rebar import design_girder_reinforcement, design_deck_reinforcement
from .substructure import design_substructure
from .quantities import compute_bill_of_materials


def design_beam_bridge(dims, params, code="AASHTO"):
    """Design a beam/girder bridge superstructure and substructure."""
    span = dims["span_length"]
    width = dims["deck_width"]
    clearance = dims.get("clearance_under_bridge", 5.0)
    deck_elev = dims.get("deck_elevation", clearance)
    piers_data = params.get("pier_positions", [])
    abutments_data = params.get("abutment_positions", [])

    print("\n[1/6] Superstructure Design — Beam Bridge")
    print("-" * 40)

    # ── Girder Selection (auto-routing by span) ──
    if span < 15:
        girder_type = "T-beam"
        girder_depth = round(span / 16, 2)
        num_girders = max(3, int(width / 2.5))
    elif span < 35:
        girder_type = "I-beam"
        girder_depth = round(span / 18, 2)
        num_girders = max(3, int(width / 3.0))
    elif span <= 45:
        from .prestressed import design_prestressed_bridge
        return design_prestressed_bridge(dims, params, code)
    elif span <= 150:
        from .steel import design_steel_girder_bridge
        return design_steel_girder_bridge(dims, params, code)
    elif span <= 400:
        from .arch_cable import design_cable_stayed_bridge
        return design_cable_stayed_bridge(dims, params, code)
    else:
        print(f"\n  ⚠ {span}m exceeds cable-stayed range (>400m)")
        from .arch_cable import design_cable_stayed_bridge
        return design_cable_stayed_bridge(dims, params, code)

    girder_spacing = round(width / num_girders, 2)

    # Girder cross-section
    if girder_type == "I-beam":
        flange_width = round(girder_depth * 0.5, 2)
        flange_thickness = round(girder_depth * 0.12, 2)
        web_thickness = round(girder_depth * 0.08, 2)
    elif girder_type == "T-beam":
        flange_width = round(girder_spacing * 0.8, 2)
        flange_thickness = 0.20
        web_thickness = 0.30
    else:
        flange_width = round(girder_spacing * 0.85, 2)
        flange_thickness = 0.25
        web_thickness = 0.35

    deck_thickness = 0.225
    wearing_surface = 0.075
    curb_width = 0.5
    curb_height = 0.3

    print(f"  Girder type: {girder_type}, {num_girders} girders @ {girder_spacing}m")
    print(f"  Girder depth: {girder_depth}m (span/{span/girder_depth:.1f})")
    print(f"  Deck slab: {deck_thickness*1000:.0f}mm + {wearing_surface*1000:.0f}mm asphalt")

    # ── Load Calculations ──
    print("\n[2/6] Load Calculations")
    print("-" * 40)
    loads = calculate_beam_loads(span, width, girder_type, num_girders, girder_depth,
                                  deck_thickness, wearing_surface, curb_width, curb_height,
                                  code=code)
    w_dead = loads["dead_load_kN_per_m"]
    w_super = loads["superimposed_dead_kN_per_m"]
    M_ll = loads["live_load_moment_kNm"]
    V_ll = loads["live_load_shear_kN"]
    print(f"  Dead load: {w_dead:.1f} kN/m | Super: {w_super:.1f} kN/m")
    print(f"  Live load M: {M_ll:.0f} kN·m | V: {V_ll:.0f} kN")

    # ── Structural Analysis ──
    print("\n[3/6] Structural Analysis")
    print("-" * 40)
    analysis = analyze_beam_bridge(span, w_dead, w_super, M_ll, V_ll, num_girders,
                                    girder_depth, girder_type,
                                    span_segments=dims.get("span_segments"))
    Mu = analysis["Mu_total_kNm"]
    Vu = analysis["Vu_total_kN"]
    deflection = analysis["deflection_mm"]
    defl_limit = span * 1000 / 800
    print(f"  Mu: {Mu:.0f} kN·m | Vu: {Vu:.0f} kN (per girder)")
    print(f"  Deflection: {deflection:.1f}mm / {defl_limit:.1f}mm → "
          f"{'OK' if deflection < defl_limit else 'FAIL'}")

    # ── Reinforcement Design ──
    print("\n[4/6] Reinforcement Design")
    print("-" * 40)
    rebar = design_girder_reinforcement(
        Mu_kNm=Mu, Vu_kN=Vu,
        bw_m=web_thickness, d_m=girder_depth - 0.08, code=code)
    deck_rebar = design_deck_reinforcement(deck_thickness, girder_spacing,
                                            cover_mm=CONCRETE_C40["cover_mm"])
    print(f"  Girder: {rebar['main_bars']} | Stirrups: {rebar['stirrups']}")
    print(f"  Deck: top {deck_rebar['top_transverse']} | bottom {deck_rebar['bottom_transverse']}")

    # ── Substructure Design ──
    print("\n[5/6] Substructure Design")
    print("-" * 40)
    substructure = design_substructure(piers_data, abutments_data, width, clearance,
                                        girder_depth, deck_thickness)
    print(f"  Piers: {len(substructure['piers'])} | Abutments: {len(substructure['abutments'])}")
    print(f"  Bearings: {substructure['bearings_count']} × {substructure['bearing_type']}")

    # ── Bill of Materials ──
    print("\n[6/6] Bill of Materials")
    print("-" * 40)
    bom = compute_bill_of_materials(span, width, girder_type, num_girders, girder_depth,
                                     web_thickness, flange_width, flange_thickness,
                                     deck_thickness, wearing_surface, curb_width, curb_height,
                                     substructure, rebar, deck_rebar)
    print(f"  Total concrete: {bom['total_concrete_m3']:.1f} m³")
    print(f"  Total rebar: {bom['total_rebar_kg']:.0f} kg ({bom['total_rebar_kg']/1000:.1f}t)")

    return {
        "bridge_type": "beam",
        "design_code": "",
        "superstructure": {
            "girder_type": girder_type, "num_girders": num_girders,
            "girder_depth": girder_depth, "girder_spacing": girder_spacing,
            "flange_width": flange_width, "flange_thickness": flange_thickness,
            "web_thickness": web_thickness,
            "deck_thickness": deck_thickness, "wearing_surface": wearing_surface,
            "curb_width": curb_width, "curb_height": curb_height,
        },
        "substructure": substructure,
        "reinforcement": {"girder": rebar, "deck": deck_rebar},
        "quantities": bom,
        "loads": loads,
        "analysis": {
            "Mu_per_girder_kNm": round(Mu, 0),
            "Vu_per_girder_kN": round(Vu, 0),
            "max_deflection_mm": round(deflection, 1),
            "deflection_limit_mm": round(defl_limit, 1),
            "deflection_ok": deflection < defl_limit,
            "beam_type": analysis.get("beam_type", "simple span"),
            "is_continuous": analysis.get("is_continuous", False),
        },
    }
