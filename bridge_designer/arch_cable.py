#!/usr/bin/env python3
"""Arch and cable-stayed bridge design."""

import math
from .materials import CONCRETE_C40, STEEL_GRADE_500, STRUCTURAL_STEEL, REBAR_SIZES
from .loads import calculate_arch_loads
from .rebar import design_deck_reinforcement, design_arch_reinforcement
from .substructure import design_substructure
from .quantities import compute_arch_bom


def design_arch_bridge(dims, params, code="AASHTO"):
    """Design an arch bridge with parabolic arch rib and spandrel columns."""
    span = dims["span_length"]
    width = dims["deck_width"]
    clearance = dims.get("clearance_under_bridge", 5.0)
    deck_elev = dims.get("deck_elevation", clearance)

    print("\n[1/6] Superstructure Design — Arch Bridge")
    print("-" * 40)

    # Arch geometry
    rise = round(span * 0.2, 2)
    rib_width = 1.2
    rib_depth = max(0.6, round(span / 60, 2))
    num_ribs = max(2, int(width / 4.0))
    num_spandrels = max(4, int(span / 5))
    spandrel_spacing = span / num_spandrels
    spandrel_section = "0.5x0.5m"

    deck_thickness = 0.25
    wearing_surface = 0.075
    curb_width = 0.5
    curb_height = 0.3

    print(f"  Rise: {rise}m (rise/span={rise/span:.2f})")
    print(f"  Rib: {rib_width}x{rib_depth}m, {num_ribs} ribs")
    print(f"  Spandrel columns: {num_spandrels} @ {spandrel_spacing:.1f}m")

    # ── Load Calculations ──
    print("\n[2/6] Load Calculations")
    print("-" * 40)
    loads = calculate_arch_loads(span, width, num_ribs, rib_width, rib_depth,
                                  deck_thickness, wearing_surface, curb_width, curb_height,
                                  rise, num_spandrels, code=code)
    print(f"  Dead load: {loads['dead_load_kN_per_m']:.1f} kN/m")
    print(f"  Arch thrust: {loads['arch_thrust_kN']:.0f} kN")

    # ── Structural Analysis ──
    print("\n[3/6] Structural Analysis")
    print("-" * 40)
    H = loads["arch_thrust_kN"]
    rib_area = rib_width * rib_depth
    fc = CONCRETE_C40["fc_mpa_service"] * 1000
    compressive_stress = H / (num_ribs * rib_area)
    compressive_ok = compressive_stress < fc * 0.3
    print(f"  Compressive stress: {compressive_stress:.0f} kPa / {fc*0.3:.0f} kPa → "
          f"{'OK' if compressive_ok else 'FAIL'}")

    # ── Reinforcement Design ──
    print("\n[4/6] Reinforcement Design")
    print("-" * 40)
    rebar = design_arch_reinforcement(rib_width, rib_depth, H, num_ribs, code=code)
    deck_rebar = design_deck_reinforcement(deck_thickness, 2.5)
    print(f"  Arch rib: {rebar['main_bars']} | Stirrups: {rebar['stirrups']}")
    print(f"  Deck: {deck_rebar['top_transverse']}")

    # ── Substructure ──
    print("\n[5/6] Substructure Design")
    print("-" * 40)
    piers_data = params.get("pier_positions", [])
    abutments_data = params.get("abutment_positions", [])
    substructure = design_substructure(piers_data, abutments_data, width, clearance,
                                        0.8, deck_thickness, abutment_type="arch_seat")

    # ── Bill of Materials ──
    print("\n[6/6] Bill of Materials")
    print("-" * 40)
    bom = compute_arch_bom(span, width, num_ribs, rib_width, rib_depth, rise,
                            num_spandrels, spandrel_section, deck_thickness,
                            wearing_surface, curb_width, curb_height,
                            substructure, rebar, deck_rebar)
    print(f"  Total concrete: {bom['total_concrete_m3']:.1f} m³")
    print(f"  Total rebar: {bom['total_rebar_kg']:.0f} kg ({bom['total_rebar_kg']/1000:.1f}t)")

    return {
        "bridge_type": "arch",
        "design_code": "",
        "superstructure": {
            "girder_type": "arch_rib",
            "num_ribs": num_ribs,
            "rib_width": rib_width,
            "rib_depth": rib_depth,
            "rise": rise,
            "span": span,
            "num_spandrels": num_spandrels,
            "spandrel_spacing": round(spandrel_spacing, 2),
            "spandrel_section": spandrel_section,
            "deck_thickness": deck_thickness,
            "wearing_surface": wearing_surface,
            "curb_width": curb_width,
            "curb_height": curb_height,
        },
        "substructure": substructure,
        "reinforcement": {"arch_rib": rebar, "deck": deck_rebar},
        "quantities": bom,
        "loads": loads,
        "analysis": {
            "compressive_stress_kPa": round(compressive_stress, 0),
            "allowable_stress_kPa": round(fc * 0.3, 0),
            "compression_ok": compressive_ok,
        },
    }


def design_cable_stayed_bridge(dims, params, code="AASHTO"):
    """Preliminary design of cable-stayed bridge for spans 150-400m."""
    span = dims["span_length"]
    width = dims["deck_width"]
    clearance = dims.get("clearance_under_bridge", 15.0)

    print("\n[1/5] Cable-Stayed Bridge — Preliminary Design")
    print("-" * 40)

    main_span = span * 0.65
    back_span = span - main_span
    pylon_height = round(main_span / 4.5, 1)
    pylon_w = max(2.0, width / 8)
    pylon_d = max(3.0, pylon_height / 15)
    pylon_wall = 0.4
    n_cables_per_side = max(6, int(main_span / 15))
    cable_spacing = main_span / n_cables_per_side

    deck_thickness = 0.250
    deck_w_knm = width * deck_thickness * 25 * 9.81 / 1000 + 9.0

    cable_load = deck_w_knm * cable_spacing
    max_angle = math.atan(pylon_height / main_span)
    min_angle = math.atan(pylon_height / (cable_spacing * 2))
    avg_angle = (max_angle + min_angle) / 2
    cable_force = cable_load / math.sin(avg_angle)
    cable_stress = 835.0
    cable_area = cable_force * 1000 / cable_stress

    total_cable_len = 0
    for i in range(1, n_cables_per_side + 1):
        total_cable_len += math.sqrt((i * cable_spacing)**2 + pylon_height**2) * 2
    cable_steel_t = total_cable_len * cable_area * 7850 / 1e9

    # Deck check
    I_deck = width * deck_thickness**3 / 12
    delta_deck = 5 * deck_w_knm * cable_spacing**4 / (384 * 3.0e7 * I_deck) * 1000
    delta_limit = cable_spacing * 1000 / 800

    # Pylon check
    pylon_area = 2 * (pylon_w + pylon_d) * pylon_wall
    pylon_stress = deck_w_knm * main_span / pylon_area / 1000
    pylon_ok = pylon_stress < 0.3 * 40

    print(f"  Main span: {main_span:.0f}m | Pylon: {pylon_height}m above deck")
    print(f"  Cables: {n_cables_per_side} pairs/side @ {cable_spacing:.0f}m")
    print(f"  Cable force: {cable_force:.0f} kN, area: {cable_area:.0f} mm²")
    print(f"  Deck deflection: {delta_deck:.1f}mm vs {delta_limit:.0f}mm → "
          f"{'OK' if delta_deck < delta_limit else 'CHECK'}")
    print(f"  Pylon stress: {pylon_stress:.1f}MPa → {'OK' if pylon_ok else 'CHECK'}")
    print(f"  Cable steel: {cable_steel_t:.1f} tonnes")
    print(f"  ⚠ PRELIMINARY ONLY — final design requires nonlinear FEM")

    deck_conc = span * width * deck_thickness
    pylon_conc = pylon_height * pylon_area * 2
    total_conc = deck_conc + pylon_conc

    return {
        "bridge_type": "cable_stayed",
        "design_code": "",
        "superstructure": {
            "girder_type": "Cable-Stayed (Fan Pattern)",
            "main_span_m": round(main_span, 0),
            "back_span_m": round(back_span, 0),
            "pylon_height_m": pylon_height,
            "pylon_section": f"{pylon_w:.1f}x{pylon_d:.1f}m hollow",
            "n_cables_per_side": n_cables_per_side,
            "cable_spacing_m": round(cable_spacing, 1),
            "cable_type": "Grade 1860 parallel strand",
            "deck_thickness": deck_thickness,
            "deck_width": width,
        },
        "substructure": {
            "pylon_foundation": f"caisson/pile group, depth > {pylon_height*0.3:.0f}m",
            "abutments": [
                {"type": "anchorage", "note": "Back span end anchor"},
                {"type": "expansion", "note": "Main span expansion joint"},
            ],
        },
        "reinforcement": {
            "stay_cables": f"{n_cables_per_side*2} cables, {cable_area:.0f}mm² each",
            "note": "PRELIMINARY — requires nonlinear FEM",
        },
        "quantities": {
            "concrete_m3": {"deck": round(deck_conc, 0), "pylons": round(pylon_conc, 0)},
            "cable_steel_tonnes": round(cable_steel_t, 1),
            "total_concrete_m3": round(total_conc, 0),
        },
        "loads": {
            "deck_load_kN_per_m": round(deck_w_knm, 1),
            "cable_force_max_kN": round(cable_force, 0),
            "pylon_axial_kN": round(deck_w_knm * main_span, 0),
        },
        "analysis": {
            "deck_deflection_mm": round(delta_deck, 1),
            "deck_deflection_ok": delta_deck < delta_limit,
            "pylon_stress_mpa": round(pylon_stress, 1),
            "pylon_ok": pylon_ok,
            "note": "PRELIMINARY DESIGN ONLY — requires nonlinear FEM for final design",
        },
    }
