#!/usr/bin/env python3
"""Steel bridge design — plate girder and truss, per AASHTO LRFD."""

import math
from .materials import CONCRETE_C40, STRUCTURAL_STEEL, REBAR_SIZES
from .substructure import design_substructure
from .rebar import design_deck_reinforcement


def design_steel_girder_bridge(dims, params, code="AASHTO"):
    """Design a steel plate girder bridge for spans 45-150m."""
    span = dims["span_length"]
    width = dims["deck_width"]
    clearance = dims.get("clearance_under_bridge", 5.0)
    deck_elev = dims.get("deck_elevation", clearance)
    piers_data = params.get("pier_positions", [])
    abutments_data = params.get("abutment_positions", [])

    steel = STRUCTURAL_STEEL
    concrete = CONCRETE_C40

    print("\n[1/5] Superstructure Design — Steel Plate Girder")
    print("-" * 40)

    # ── Girder Proportions ──
    if span < 50:
        web_depth = round(span / 22, 2)
    elif span < 80:
        web_depth = round(span / 19, 2)
    elif span < 120:
        web_depth = round(span / 18, 2)
    else:
        web_depth = round(span / 17, 2)

    num_girders = max(2, int(width / 3.5))
    girder_spacing = round(width / num_girders, 2)
    deck_thickness = 0.200 if span < 80 else 0.225
    wearing_surface = 0.075
    curb_w = 0.5
    curb_h = 0.3

    # Web plate
    web_t = max(12, min(int(max(0.012, web_depth / 150) * 1000), 25))
    web_t_m = web_t / 1000

    # Flange plates (compact section: bf/2tf <= 0.38*sqrt(E/Fy))
    flange_limit = 0.38 * math.sqrt(steel["es_gpa"] * 1000 / steel["fy_mpa"])
    flange_w = max(0.35, round(web_depth / 5, 2))
    flange_t = max(20, min(int(max(0.020, flange_w / (2 * flange_limit)) * 1000), 80)) / 1000

    total_depth = web_depth + 2 * flange_t
    composite_depth = total_depth + deck_thickness

    print(f"  Span: {span}m → {num_girders} girders @ {girder_spacing}m")
    print(f"  Web: {web_depth*1000:.0f}mm x {web_t:.0f}mm")
    print(f"  Flanges: {flange_w*1000:.0f}mm x {flange_t*1000:.0f}mm")
    print(f"  Span/depth: {span/total_depth:.1f}")

    # ── Section Properties ──
    flange_area = flange_w * flange_t
    web_area = web_depth * web_t_m
    steel_area = 2 * flange_area + web_area

    I_steel = 2 * flange_area * (web_depth / 2 + flange_t / 2)**2 + \
              web_t_m * web_depth**3 / 12
    S_steel_bot = I_steel / (total_depth / 2)

    n_modular = steel["es_gpa"] / (0.043 * math.sqrt(concrete["density_kg_m3"])
                                     * math.sqrt(concrete["fc_mpa"]))
    n_modular = max(6, round(n_modular, 0))
    deck_eff_w = min(girder_spacing, span / 4, 12 * deck_thickness + flange_w)
    deck_transformed = deck_eff_w * deck_thickness / n_modular
    deck_centroid = total_depth + deck_thickness / 2

    y_composite = (steel_area * total_depth / 2 + deck_transformed * deck_centroid) / \
                  (steel_area + deck_transformed)
    I_composite = I_steel + steel_area * (y_composite - total_depth / 2)**2 + \
                  deck_transformed * deck_thickness**2 / 12 + \
                  deck_transformed * (deck_centroid - y_composite)**2
    S_comp_bot = I_composite / y_composite

    print(f"  Steel area: {steel_area*1e6:.0f} mm² | I_composite: {I_composite*1e12:.0f} mm⁴")

    # ── Load Calculations ──
    print("\n[2/5] Load Calculations — Steel Girder")
    print("-" * 40)
    rho_s = steel["density_kg_m3"]
    rho_c = concrete["density_kg_m3"]
    g = 9.81

    w_steel = steel_area * rho_s * g / 1000
    w_deck = girder_spacing * deck_thickness * rho_c * g / 1000
    w_asphalt = girder_spacing * wearing_surface * 2300 * g / 1000
    w_barrier = 2 * 5.0 / num_girders
    w_curb = 2 * curb_w * curb_h * rho_c * g / 1000 / num_girders
    w_total_dl = w_steel + w_deck + w_asphalt + w_barrier + w_curb

    design_lanes = max(1, int(width / 3.6))
    impact = min(0.33, 1.2 - 0.005 * span)
    dist_factor = 1.2 / num_girders
    lane_load = 9.3
    M_lane = lane_load * span**2 / 8
    M_truck = 325 * span / 4
    M_ll = (M_lane + M_truck) * design_lanes * (1 + impact) * dist_factor
    V_ll = (lane_load * span / 2 + 325) * design_lanes * (1 + impact) * dist_factor

    M_dc = (w_steel + w_deck) * span**2 / 8
    M_dw = (w_asphalt + w_barrier + w_curb) * span**2 / 8

    print(f"  Steel self-wt: {w_steel:.1f} | Total DL: {w_total_dl:.1f} kN/m")
    print(f"  Live load M: {M_ll:.0f} kN·m")

    # ── Strength Checks ──
    print("\n[3/5] Strength Checks")
    print("-" * 40)
    fy_mpa = steel["fy_mpa"]
    E_mpa = steel["es_gpa"] * 1000

    M_u = 1.25 * M_dc + 1.50 * M_dw + 1.75 * M_ll
    V_u_req = 1.25 * (w_steel + w_deck) * span / 2 + \
              1.50 * (w_asphalt + w_barrier + w_curb) * span / 2 + 1.75 * V_ll

    Mn_composite_kNm = fy_mpa * S_comp_bot * 1000
    phi_Mn = 1.0 * Mn_composite_kNm

    # Web shear with stiffener iteration
    Aw = web_depth * web_t_m * 1e6
    D = web_depth * 1000
    D_tw = D / web_t
    stiffener_spacing_m = None
    Cv = 1.0

    for d0_D, kv_source in [(None, 5.0), (3.0, 5.0 + 5.0 / 9.0),
                              (2.0, 5.0 + 5.0 / 4.0), (1.5, 5.0 + 5.0 / 2.25),
                              (1.0, 5.0 + 5.0), (0.8, 5.0 + 5.0 / 0.64)]:
        kv = kv_source
        limit_1 = 1.12 * math.sqrt(kv * E_mpa / fy_mpa)
        limit_2 = 1.40 * math.sqrt(kv * E_mpa / fy_mpa)

        if D_tw <= limit_1:
            Cv = 1.0
        elif D_tw <= limit_2:
            Cv = limit_1 / D_tw
        else:
            Cv = 1.51 * E_mpa * kv / (fy_mpa * D_tw**2)

        Vn = 0.58 * fy_mpa * Aw * Cv / 1000
        if Vn >= V_u_req:
            if d0_D is not None:
                stiffener_spacing_m = round(d0_D * web_depth, 1)
            break

    phi_Vn = 1.0 * Vn
    flexure_ok = phi_Mn >= M_u
    shear_ok = phi_Vn >= V_u_req

    print(f"  Flexure: φMn={phi_Mn:.0f} vs Mu={M_u:.0f} kN·m → {'OK' if flexure_ok else 'CHECK'}")
    print(f"  Shear: φVn={phi_Vn:.0f} vs Vu={V_u_req:.0f} kN → {'OK' if shear_ok else 'CHECK'}")
    print(f"  Web D/tw={D_tw:.0f} (Cv={Cv:.2f})")

    # ── Serviceability ──
    print("\n[4/5] Serviceability")
    print("-" * 40)
    E = steel["es_gpa"] * 1e6
    delta_ll = 5 * (lane_load * design_lanes * dist_factor) * span**4 / \
               (384 * E * I_composite) * 1000
    delta_limit = span * 1000 / 800
    deflection_ok = delta_ll <= delta_limit
    stiffeners_needed = stiffener_spacing_m is not None
    stiffener_report = f"@ {stiffener_spacing_m}m" if stiffeners_needed else "not required"
    print(f"  Deflection: {delta_ll:.1f}mm / {delta_limit:.1f}mm → {'OK' if deflection_ok else 'CHECK'}")
    print(f"  Stiffeners: {stiffener_report}")

    # ── Bill of Materials ──
    print("\n[5/5] Bill of Materials")
    print("-" * 40)
    steel_mass = steel_area * span * num_girders * rho_s / 1000
    steel_mass_total = steel_mass * 1.10
    deck_concrete = span * width * deck_thickness
    print(f"  Steel: {steel_mass_total:.1f} tonnes | Concrete: {deck_concrete:.1f} m³")

    return {
        "bridge_type": "steel_girder",
        "design_code": "",
        "superstructure": {
            "girder_type": "Steel Plate I-Girder (ASTM A709 Gr.50)",
            "num_girders": num_girders,
            "girder_spacing": girder_spacing,
            "web_depth_m": web_depth,
            "web_thickness_mm": web_t,
            "flange_width_m": flange_w,
            "flange_thickness_mm": round(flange_t * 1000, 0),
            "total_steel_depth_m": round(total_depth, 2),
            "composite_depth_m": round(composite_depth, 2),
            "deck_thickness": deck_thickness,
            "wearing_surface": wearing_surface,
            "curb_width": curb_w,
            "curb_height": curb_h,
            "steel_area_m2": round(steel_area, 4),
            "I_steel_m4": round(I_steel, 6),
            "I_composite_m4": round(I_composite, 6),
        },
        "substructure": design_substructure(piers_data, abutments_data, width,
                                              clearance, total_depth, deck_thickness,
                                              abutment_type="steel_girder_seat"),
        "reinforcement": {
            "steel_grade": "ASTM A709 Gr.50 (fy=345 MPa)",
            "girder_fabrication": "welded plate girder",
            "web_stiffeners": stiffener_report,
            "stiffener_spacing_m": stiffener_spacing_m,
            "deck_rebar": "16mm @ 150mm top and bottom",
            "shear_studs": "22mm dia @ 300mm (3 per row)",
        },
        "quantities": {
            "structural_steel_tonnes": round(steel_mass_total, 1),
            "concrete_m3": {"deck_slab": round(deck_concrete, 1)},
            "rebar_kg": round(deck_concrete * 80, 0),
            "bearings_count": num_girders * 2,
            "expansion_joints_m": round(width + 0.5, 1),
            "painting_area_m2": round(span * (2 * web_depth + 4 * flange_w) * num_girders, 0),
        },
        "loads": {
            "steel_self_wt_kN_per_m": round(w_steel, 1),
            "total_dead_kN_per_m": round(w_total_dl, 1),
            "live_load_moment_kNm": round(M_ll, 0),
        },
        "analysis": {
            "flexure_phi_Mn_kNm": round(phi_Mn, 0),
            "factored_Mu_kNm": round(M_u, 0),
            "flexure_ok": flexure_ok,
            "shear_phi_Vn_kN": round(phi_Vn, 0),
            "shear_ok": shear_ok,
            "deflection_mm": round(delta_ll, 1),
            "deflection_ok": deflection_ok,
            "web_D_tw": round(D_tw, 0),
        },
    }


def design_steel_truss_bridge(dims, params, code="AASHTO"):
    """Design a steel truss bridge for spans 40-150m (Pratt configuration)."""
    span = dims["span_length"]
    width = dims["deck_width"]
    clearance = dims.get("clearance_under_bridge", 5.0)

    print("\n[1/5] Superstructure Design — Steel Truss")
    print("-" * 40)

    truss_height = span / 8
    n_panels = max(6, int(span / 6))
    panel_length = span / n_panels

    top_chord_section = f"H-{max(200, int(truss_height*1000/15))}x{max(200, int(truss_height*1000/15))}"
    bot_chord_section = f"W-{max(200, int(truss_height*1000/20))}x{max(150, int(truss_height*1000/25))}"
    diagonal_section = f"2L-{max(100, int(truss_height*1000/25))}x{max(100, int(truss_height*1000/25))}x10"

    deck_thickness = 0.200
    deck_w_knm = width * deck_thickness * 25 * 9.81 / 1000 + 8.0
    truss_self_wt = 3.0 * width
    total_dl = deck_w_knm + truss_self_wt

    design_lanes = max(1, int(width / 3.6))
    impact = min(0.33, 1.2 - 0.005 * span)
    lane_load = 9.3
    M_ll = (lane_load * span**2 / 8 + 325 * span / 4) * design_lanes * (1 + impact)

    M_total = total_dl * span**2 / 8 + M_ll
    chord_force = M_total / truss_height
    V_max = total_dl * span / 2 + (lane_load * span / 2 + 325) * design_lanes * (1 + impact)
    diagonal_angle = math.atan(truss_height / panel_length)
    diagonal_force = V_max / math.sin(diagonal_angle)

    chord_steel = STRUCTURAL_STEEL
    chord_area_req = chord_force / (0.6 * chord_steel["fy_mpa"] * 1000) * 1e6
    chord_weight_kg_per_m = chord_area_req * 7850 / 1e6
    chord_total_kg = chord_weight_kg_per_m * span * 4

    diag_area_req = diagonal_force / (0.6 * chord_steel["fy_mpa"] * 1000) * 1e6
    diag_total_kg = diag_area_req * 7850 / 1e6 * truss_height / math.sin(diagonal_angle) * n_panels * 2

    total_steel_tonnes = (chord_total_kg + diag_total_kg) / 1000 * 1.15

    print(f"  Truss: Pratt, h={truss_height:.1f}m, {n_panels} panels @ {panel_length:.1f}m")
    print(f"  Chord force: {chord_force:.0f} kN | Diagonal: {diagonal_force:.0f} kN")
    print(f"  Steel: {total_steel_tonnes:.1f} tonnes | Span/depth: {span/truss_height:.1f}")

    deck_conc = span * width * deck_thickness
    print(f"  Concrete deck: {deck_conc:.0f} m³")

    return {
        "bridge_type": "steel_truss",
        "design_code": "",
        "superstructure": {
            "girder_type": "Steel Pratt Truss",
            "truss_height_m": round(truss_height, 1),
            "n_panels": n_panels,
            "panel_length_m": round(panel_length, 1),
            "top_chord": top_chord_section,
            "bottom_chord": bot_chord_section,
            "diagonals": diagonal_section,
            "deck_thickness": deck_thickness,
        },
        "substructure": design_substructure(
            params.get("pier_positions", []),
            params.get("abutment_positions", []),
            width, clearance, truss_height, deck_thickness),
        "reinforcement": {
            "chord_type": "Built-up H-section",
            "diagonal_type": "Double angle",
            "connections": "Gusset plates, HS bolts",
            "deck_rebar": "16mm @ 150mm",
        },
        "quantities": {
            "structural_steel_tonnes": round(total_steel_tonnes, 1),
            "concrete_m3": {"deck_slab": round(deck_conc, 0)},
            "total_concrete_m3": round(deck_conc, 0),
        },
        "loads": {
            "total_dead_kN_per_m": round(total_dl, 1),
            "chord_force_max_kN": round(chord_force, 0),
            "diagonal_force_max_kN": round(diagonal_force, 0),
        },
        "analysis": {
            "chord_area_req_mm2": round(chord_area_req, 0),
            "diag_area_req_mm2": round(diag_area_req, 0),
            "span_depth_ratio": round(span / truss_height, 1),
        },
    }
