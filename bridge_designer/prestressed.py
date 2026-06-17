#!/usr/bin/env python3
"""Prestressed concrete I-girder bridge design — AASHTO LRFD."""

import math
from .materials import CONCRETE_C40, STEEL_GRADE_500, STRUCTURAL_STEEL, \
                        AASHTO_SECTIONS, STRAND_1860, REBAR_SIZES
from .substructure import design_substructure
from .rebar import design_deck_reinforcement


def design_prestressed_bridge(dims, params, code="AASHTO"):
    """Design a prestressed concrete I-girder bridge for spans 35-80m."""
    span = dims["span_length"]
    width = dims["deck_width"]
    clearance = dims.get("clearance_under_bridge", 5.0)
    deck_elev = dims.get("deck_elevation", clearance)
    piers_data = params.get("pier_positions", [])
    abutments_data = params.get("abutment_positions", [])

    print("\n[1/5] Superstructure Design — Prestressed Concrete")
    print("-" * 40)

    # ── Section Selection ──
    girder_spacing = round(width / max(3, int(width / 3.0)), 2)
    num_girders = max(3, int(width / 3.0))

    if span > 50:
        candidates = {k: v for k, v in AASHTO_SECTIONS.items() if k.startswith("BT")}
        if not candidates:
            candidates = {k: v for k, v in AASHTO_SECTIONS.items() if "VI" in k}
    elif span > 40:
        candidates = {k: v for k, v in AASHTO_SECTIONS.items()
                     if k.startswith("BT") or "V" in k or "VI" in k}
    else:
        candidates = AASHTO_SECTIONS

    target_depth = span / 22
    best_section = list(candidates.keys())[0]
    best_depth = candidates[best_section][0]
    for name, props in candidates.items():
        if abs(props[0] - target_depth) < abs(best_depth - target_depth):
            best_section = name
            best_depth = props[0]

    depth, area, Ix, yb, yt, web_w, tf_w = AASHTO_SECTIONS[best_section]
    deck_thickness = 0.200
    wearing_surface = 0.075
    curb_w = 0.5
    curb_h = 0.3

    deck_eff_w = min(girder_spacing, 12 * deck_thickness + web_w, span / 4)
    composite_depth = depth + deck_thickness

    print(f"  Section: AASHTO {best_section} (depth={depth}m, area={area:.3f}m², I={Ix:.4f}m⁴)")
    print(f"  Girders: {num_girders} @ {girder_spacing}m")
    print(f"  Composite depth: {composite_depth:.2f}m")

    # ── Loads ──
    print("\n[2/5] Load Calculations — Prestressed Girder")
    print("-" * 40)
    concrete = CONCRETE_C40
    rho_c = concrete["density_kg_m3"]
    g = 9.81

    girder_w = area * rho_c * g / 1000
    haunch_h = 0.025
    deck_w = deck_eff_w * deck_thickness * rho_c * g / 1000
    haunch_w = web_w * haunch_h * rho_c * g / 1000
    asphalt_w = width * wearing_surface * 2300 * g / 1000 / num_girders
    barrier_w = 2 * 5.0 / num_girders
    curb_w_girder = 2 * curb_w * curb_h * rho_c * g / 1000 / num_girders

    w_girder = girder_w
    w_deck = deck_w + haunch_w
    w_super = asphalt_w + barrier_w + curb_w_girder
    w_total = w_girder + w_deck + w_super

    design_lanes = max(1, int(width / 3.6))
    impact = min(0.33, 1.2 - 0.005 * span)
    dist_factor = 1.2 / num_girders
    lane_load = 9.3
    truck_load = 325
    M_lane = lane_load * span ** 2 / 8
    M_truck = truck_load * span / 4
    M_ll = (M_lane + M_truck) * design_lanes * (1 + impact) * dist_factor

    M_girder = w_girder * span ** 2 / 8
    M_deck = w_deck * span ** 2 / 8
    M_super = w_super * span ** 2 / 8

    print(f"  Girder self-wt: {w_girder:.1f} kN/m | Total DL: {w_total:.1f} kN/m")
    print(f"  Live load M: {M_ll:.0f} kN·m (per girder)")

    # ── Strand Design ──
    print("\n[3/5] Strand Pattern Design")
    print("-" * 40)
    strand = STRAND_1860
    fpu = strand["fpu_mpa"]
    fpi = strand["fpi_mpa"]
    fpe_est = 0.60 * fpu
    Aps_strand = strand["area_mm2"]

    cover_bottom = 0.06
    e_max = yb - cover_bottom
    r2 = Ix / area
    kt = r2 / yt
    kb = r2 / yb
    Sb = Ix / yb
    St = Ix / yt

    M_service_III = M_girder + M_deck + M_super + 0.8 * M_ll
    M_strength_I = 1.25 * (M_girder + M_deck) + 1.5 * M_super + 1.75 * M_ll

    if e_max > 0:
        Pe_req_kN = M_service_III / (Sb / area + e_max)
    else:
        Pe_req_kN = M_service_III * area / Sb

    Aps_req_mm2 = Pe_req_kN * 1000 / fpe_est
    n_strands = max(4, math.ceil(Aps_req_mm2 / Aps_strand))
    n_strands = (n_strands + 1) // 2 * 2

    bottom_flange_area_mm2 = web_w * 0.5 * depth * 1e6
    max_strands = int(bottom_flange_area_mm2 / (strand["diameter_mm"] * 2)**2)
    max_strands = max(20, min(max_strands, 80))
    if n_strands > max_strands:
        print(f"  ⚠ Strand count {n_strands} > max ({max_strands}), capped")
        n_strands = max_strands

    Pe_provided_kN = n_strands * Aps_strand * fpe_est / 1000
    n_harped = max(2, n_strands // 4)
    n_straight = n_strands - n_harped

    print(f"  Required Pe: {Pe_req_kN:.0f} kN → Provided: {Pe_provided_kN:.0f} kN")
    print(f"  Strands: {n_strands} ({n_straight} straight + {n_harped} harped)")
    print(f"  Eccentricity: {e_max*1000:.0f}mm")

    # ── Prestress Losses (simplified AASHTO method) ──
    print("\n[4/5] Prestress Losses")
    print("-" * 40)
    Ep = 196500
    Eci = concrete["ec_gpa"] * 1000
    f_cgp_mpa = (Pe_provided_kN / (area * 1e6) * 1e3
                 + Pe_provided_kN * e_max**2 / (Ix * 1e6) * 1e3
                 - M_girder * e_max / (Ix * 1e6) * 1e3)
    loss_es = min(Ep / Eci * f_cgp_mpa, 0.05 * fpi)
    loss_es_pct = loss_es / fpi * 100

    M_sd = M_deck + M_super
    f_cds_mpa = M_sd * e_max / (Ix * 1e6) * 1e3
    loss_cr = max(0, 12 * f_cgp_mpa - 7 * f_cds_mpa)
    loss_cr = min(loss_cr, 0.15 * fpi)
    loss_cr_pct = loss_cr / fpi * 100

    H = 70
    loss_sh = max(0, 117 - 1.03 * H)
    loss_sh_pct = loss_sh / fpi * 100

    loss_re_base = 5.0 * 6.895
    loss_re = max(0, loss_re_base - 0.15 * (loss_sh + loss_cr + loss_es))
    loss_re = min(loss_re, 0.05 * fpi)

    total_loss = loss_es + loss_cr + loss_sh + loss_re
    total_loss_pct = total_loss / fpi * 100
    fpe_actual = max(0.55 * fpu, fpi - total_loss)
    Pe_final_kN = n_strands * Aps_strand * fpe_actual / 1000

    print(f"  ES: {loss_es:.0f} ({loss_es_pct:.1f}%) | CR: {loss_cr:.0f} ({loss_cr_pct:.1f}%)")
    print(f"  SH: {loss_sh:.0f} ({loss_sh_pct:.1f}%) | RE: {loss_re:.0f}")
    print(f"  Total loss: {total_loss:.0f} MPa ({total_loss_pct:.1f}%)")
    print(f"  Final effective fpe: {fpe_actual:.0f} MPa")

    # ── Stress Checks ──
    print("\n[5/5] Service Stress Checks")
    print("-" * 40)
    fc_mpa = concrete["fc_mpa"]
    fci_mpa = fc_mpa * 0.75

    P_i = n_strands * Aps_strand * fpi / 1000
    ft_transfer_mpa = (-P_i / area / 1e6 * 1e3 + P_i * e_max / St / 1e6 * 1e3
                       - M_girder / St / 1e6 * 1e3)
    fb_transfer_mpa = (-P_i / area / 1e6 * 1e3 - P_i * e_max / Sb / 1e6 * 1e3
                       + M_girder / Sb / 1e6 * 1e3)

    ft_allow_transfer = 0.25 * math.sqrt(fci_mpa)
    fc_allow_transfer = 0.60 * fci_mpa
    transfer_top_ok = ft_transfer_mpa <= ft_allow_transfer
    transfer_bot_ok = abs(fb_transfer_mpa) <= fc_allow_transfer

    M_total_service = M_girder + M_deck + M_super + M_ll
    ft_service_mpa = (-Pe_final_kN / area / 1e6 * 1e3
                      + Pe_final_kN * e_max / St / 1e6 * 1e3
                      - M_total_service / St / 1e6 * 1e3)
    fb_service_mpa = (-Pe_final_kN / area / 1e6 * 1e3
                      - Pe_final_kN * e_max / Sb / 1e6 * 1e3
                      + M_total_service / Sb / 1e6 * 1e3)
    ft_allow_service = 0.5 * math.sqrt(fc_mpa)
    service_top_ok = ft_service_mpa <= ft_allow_service
    service_bot_ok = fb_service_mpa <= ft_allow_service

    print(f"  Transfer top: {ft_transfer_mpa:.1f} MPa → {'OK' if transfer_top_ok else 'CHECK'}")
    print(f"  Transfer bot: {fb_transfer_mpa:.1f} MPa → {'OK' if transfer_bot_ok else 'CHECK'}")
    print(f"  Service top: {ft_service_mpa:.1f} MPa → {'OK' if service_top_ok else 'CHECK'}")
    print(f"  Service bot: {fb_service_mpa:.1f} MPa → {'OK' if service_bot_ok else 'CHECK'}")

    # ── Ultimate Moment Capacity ──
    dp = composite_depth - (cover_bottom + 0.05)
    dp_mm = dp * 1000
    Aps_total = n_strands * Aps_strand
    k = 0.28
    deck_eff_width_mm = deck_eff_w * 1000
    beta1 = 0.85 if fc_mpa <= 28 else max(0.65, 0.85 - (fc_mpa - 28) / 7 * 0.05)
    c = (Aps_total * fpu) / (0.85 * fc_mpa * deck_eff_width_mm * beta1
                              + k * Aps_total * fpu / dp_mm)
    fps = min(fpu * (1 - k * c / dp_mm), fpu)
    a = Aps_total * fps / (0.85 * fc_mpa * deck_eff_width_mm)
    if a > deck_thickness * 1000:
        a = Aps_total * fps / (0.85 * fc_mpa * web_w * 1000)

    Mn = Aps_total * fps * (dp_mm - a / 2) / 1e6
    phi_Mn = 1.0 * Mn
    capacity_ok = phi_Mn >= M_strength_I
    ratio = phi_Mn / M_strength_I if M_strength_I > 0 else 0

    print(f"  Ultimate: φMn={phi_Mn:.0f} vs Mu={M_strength_I:.0f} kN·m → "
          f"{'OK' if capacity_ok else f'NG ({ratio:.2f}x)'}")

    # ── Camber ──
    Ec = concrete["ec_gpa"] * 1e6
    camber_prestress = Pe_final_kN * e_max * span**2 / (8 * Ec * Ix) * 1000
    camber_self_wt = 5 * w_girder * span**4 / (384 * Ec * Ix) * 1000
    camber_net = camber_prestress - camber_self_wt
    print(f"  Camber: net ↑{camber_net:.1f}mm")

    # ── Bill of Materials ──
    girder_concrete = area * span * num_girders
    deck_concrete = span * width * deck_thickness
    total_concrete = girder_concrete + deck_concrete
    strand_length = span * 1.05
    strand_mass = n_strands * strand_length * Aps_strand * 7850 / 1e6
    mild_rebar_kg = total_concrete * 40

    return {
        "bridge_type": "prestressed_beam",
        "design_code": "",
        "superstructure": {
            "girder_type": f"AASHTO {best_section}",
            "num_girders": num_girders,
            "girder_depth": depth,
            "girder_spacing": girder_spacing,
            "girder_area_m2": round(area, 3),
            "girder_Ix_m4": round(Ix, 4),
            "deck_thickness": deck_thickness,
            "wearing_surface": wearing_surface,
            "composite_depth": round(composite_depth, 2),
            "curb_width": curb_w,
            "curb_height": curb_h,
        },
        "prestressing": {
            "strand_diameter_mm": strand["diameter_mm"],
            "strand_grade": "1860 MPa (270 ksi) low-relaxation",
            "n_strands": n_strands,
            "n_straight": n_straight,
            "n_harped": n_harped,
            "jack_stress_mpa": fpi,
            "effective_stress_mpa": round(fpe_actual, 0),
            "eccentricity_midspan_mm": round(e_max * 1000, 0),
            "total_loss_pct": round(total_loss_pct, 1),
            "loss_breakdown": {
                "elastic_shortening_mpa": round(loss_es, 0),
                "creep_mpa": round(loss_cr, 0),
                "shrinkage_mpa": round(loss_sh, 0),
                "relaxation_mpa": round(loss_re, 0),
            },
        },
        "substructure": design_substructure(piers_data, abutments_data, width,
                                              clearance, depth, deck_thickness),
        "reinforcement": {
            "prestressing_strands": f"{n_strands}-Φ{strand['diameter_mm']}mm Grade 1860",
            "mild_rebar": "per AASHTO LRFD Art. 5.10",
            "shear_reinf": "Φ12@150 (typical web)",
        },
        "quantities": {
            "concrete_m3": {
                "prestressed_girders": round(girder_concrete, 1),
                "deck_slab": round(deck_concrete, 1),
            },
            "prestressing_steel_kg": round(strand_mass, 0),
            "mild_rebar_kg": round(mild_rebar_kg, 0),
            "total_concrete_m3": round(total_concrete, 1),
            "total_rebar_kg": round(strand_mass + mild_rebar_kg, 0),
            "formwork_m2": round(span * width * 1.2 + span * depth * 2 * num_girders * 0.6, 0),
            "bearings_count": max(4, num_girders * 2),
            "expansion_joints_m": round(width + 0.5, 1),
        },
        "loads": {
            "girder_self_wt_kN_per_m": round(w_girder, 1),
            "total_dead_kN_per_m": round(w_total, 1),
            "live_load_moment_kNm": round(M_ll, 0),
        },
        "analysis": {
            "stress_check_transfer": "OK" if (transfer_top_ok and transfer_bot_ok) else "CHECK",
            "stress_check_service": "OK" if (service_top_ok and service_bot_ok) else "CHECK",
            "ultimate_capacity_kNm": round(phi_Mn, 0),
            "ultimate_demand_kNm": round(M_strength_I, 0),
            "capacity_ok": capacity_ok,
            "camber_net_mm": round(camber_net, 1),
            "total_loss_pct": round(total_loss_pct, 1),
        },
    }
