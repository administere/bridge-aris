#!/usr/bin/env python3
"""Reinforcement design per AASHTO LRFD / JTG D60."""

import math
from .materials import CONCRETE_C40, STEEL_GRADE_500, REBAR_SIZES


def design_girder_reinforcement(Mu_kNm, Vu_kN, bw_m, d_m, fc_mpa=None, fy_mpa=None, code="AASHTO"):
    """Design flexural and shear reinforcement for a concrete girder."""
    if fc_mpa is None:
        fc_mpa = CONCRETE_C40["fc_mpa"]
    if fy_mpa is None:
        fy_mpa = STEEL_GRADE_500["fy_mpa"]

    Mu = Mu_kNm * 1e6  # N·mm
    Vu = Vu_kN * 1e3   # N
    bw = bw_m * 1000   # mm
    d = d_m * 1000     # mm
    phi_f, phi_s = 0.9, 0.75

    # ── Flexural Reinforcement (iterative) ──
    As_trial = Mu / (phi_f * fy_mpa * 0.9 * d)
    for _ in range(5):
        a = As_trial * fy_mpa / (0.85 * fc_mpa * bw)
        As_req = Mu / (phi_f * fy_mpa * (d - a / 2))
        As_trial = As_req

    As_req_mm2 = As_req

    for bar_dia in [36, 32, 28, 25]:
        bar_area = REBAR_SIZES[bar_dia]["area_mm2"]
        n_bars = math.ceil(As_req_mm2 / bar_area)
        if n_bars >= 4:
            break
    if n_bars < 4:
        bar_dia = 25
        n_bars = max(4, math.ceil(As_req_mm2 / REBAR_SIZES[25]["area_mm2"]))

    main_bars = f"{n_bars}-Φ{bar_dia}"
    As_provided = n_bars * REBAR_SIZES[bar_dia]["area_mm2"]

    # ── Shear Reinforcement ──
    Vc = 0.17 * math.sqrt(fc_mpa) * bw * d

    if Vu <= phi_s * Vc / 2:
        stirrup_spacing = min(0.75 * d, 600)
        stirrup_bar = 10
    else:
        Vs_req = Vu / phi_s - Vc
        stirrup_bar = 12 if Vs_req < 500e3 else 16
        Av = 2 * REBAR_SIZES[stirrup_bar]["area_mm2"]
        s_req = Av * fy_mpa * d / Vs_req
        s_max = min(0.5 * d, 300) if Vs_req > 0.33 * math.sqrt(fc_mpa) * bw * d \
                else min(0.75 * d, 600)
        stirrup_spacing = min(s_req, s_max)

    stirrup_spacing = max(100, min(int(stirrup_spacing / 10) * 10, 600))
    stirrups = f"Φ{stirrup_bar}@{stirrup_spacing}"

    return {
        "main_bars": main_bars, "stirrups": stirrups,
        "As_req_mm2": round(As_req_mm2, 0),
        "As_provided_mm2": round(As_provided, 0),
        "bar_diameter": bar_dia, "num_bars": n_bars,
    }


def design_deck_reinforcement(deck_thickness_m, girder_spacing_m, fc_mpa=None, fy_mpa=None,
                               cover_mm=None):
    """Design reinforcement for a concrete bridge deck slab."""
    if fc_mpa is None:
        fc_mpa = CONCRETE_C40["fc_mpa"]
    if fy_mpa is None:
        fy_mpa = STEEL_GRADE_500["fy_mpa"]
    if cover_mm is None:
        cover_mm = CONCRETE_C40["cover_mm"]

    t = deck_thickness_m * 1000
    S = girder_spacing_m * 1000
    d = t - cover_mm - 8
    As_req = 0.002 * 1000 * d

    spacing, bar_dia = 300, 12
    for trial_dia in [16, 12]:
        bar_area = REBAR_SIZES[trial_dia]["area_mm2"]
        n_per_meter = As_req / bar_area
        spacing = int(1000 / n_per_meter)
        if 100 <= spacing <= 300:
            bar_dia = trial_dia
            break
    if spacing > 300:
        spacing, bar_dia = 150, 16
    elif spacing < 100:
        spacing, bar_dia = 150, 16

    spacing = max(100, min(int(spacing / 10) * 10, 300))
    top_bar_dia = bar_dia if bar_dia > 12 else 12

    long_ratio = max(0.3, 220 / math.sqrt(S)) if S > 0 else 0.3

    return {
        "top_transverse": f"Φ{top_bar_dia}@{spacing}",
        "bottom_transverse": f"Φ{bar_dia}@{spacing}",
        "bottom_longitudinal": f"Φ12@200",
        "cover_mm": cover_mm, "deck_thickness_mm": t,
    }


def design_arch_reinforcement(rib_width, rib_depth, arch_thrust_kN, num_ribs,
                               concrete=None, steel=None, code="AASHTO"):
    """Design reinforcement for arch ribs (compression + bending)."""
    if concrete is None:
        concrete = CONCRETE_C40
    if steel is None:
        steel = STEEL_GRADE_500

    thrust_per_rib = arch_thrust_kN / num_ribs
    Ag = rib_width * rib_depth  # m²
    fc_kPa = concrete["fc_mpa"] * 1000
    fy = steel["fy_mpa"] * 1000

    As_min = 0.01 * Ag * 1e6  # mm² (1% min for compression members)
    phi = 0.75
    Pn_max = 0.85 * fc_kPa * Ag

    if thrust_per_rib < phi * Pn_max * 0.1:
        As_req = As_min
    else:
        excess = max(0, thrust_per_rib - phi * Pn_max * 0.1)
        As_req = As_min + excess / (phi * fy) * 1000

    n_bars = math.ceil(As_req / REBAR_SIZES[25]["area_mm2"])
    n_bars = max(8, n_bars)
    bar_dia = 25
    if n_bars > 20:
        bar_dia = 32
        n_bars = max(8, math.ceil(As_req / REBAR_SIZES[32]["area_mm2"]))

    main_bars = f"{n_bars}-Φ{bar_dia}"
    stirrups = f"Φ12@{min(300, int(rib_width * 1000 / 3))}"

    return {
        "main_bars": main_bars, "stirrups": stirrups,
        "As_req_mm2": round(As_req, 0),
        "As_provided_mm2": round(n_bars * REBAR_SIZES[bar_dia]["area_mm2"], 0),
        "bar_diameter": bar_dia, "num_bars": n_bars,
    }
