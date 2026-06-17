#!/usr/bin/env python3
"""Load calculations per AASHTO LRFD / JTG D60."""

from .materials import CONCRETE_C40


def calculate_beam_loads(span, width, girder_type, num_girders, girder_depth,
                          deck_thickness, wearing_surface, curb_width, curb_height,
                          concrete=None, code="AASHTO"):
    """Calculate dead, superimposed dead, and live loads for a beam bridge."""
    if concrete is None:
        concrete = CONCRETE_C40

    # ── Dead Load (structural self-weight) ──
    deck_area = width * deck_thickness
    deck_w = deck_area * concrete["density_kg_m3"] * 9.81 / 1000  # kN/m

    # Girder cross-sectional area by type
    if girder_type == "I-beam":
        flange_w = girder_depth * 0.5
        flange_t = girder_depth * 0.12
        web_t = girder_depth * 0.08
        girder_area = 2 * flange_w * flange_t + (girder_depth - 2 * flange_t) * web_t
    elif girder_type == "T-beam":
        flange_w = width / num_girders * 0.8
        flange_t = 0.20
        web_t = 0.30
        girder_area = flange_w * flange_t + (girder_depth - flange_t) * web_t
    else:  # Box girder
        girder_area = girder_depth * (width / num_girders) * 0.6

    girder_w = girder_area * num_girders * concrete["density_kg_m3"] * 9.81 / 1000

    # Curbs
    curb_area = 2 * curb_width * curb_height
    curb_w = curb_area * concrete["density_kg_m3"] * 9.81 / 1000

    dead_load = deck_w + girder_w + curb_w

    # ── Superimposed Dead Load ──
    asphalt_w = width * wearing_surface * 2300 * 9.81 / 1000
    barrier_w = 2 * 5.0  # 5 kN/m each side

    superimposed_dead = asphalt_w + barrier_w

    # ── Live Load ──
    if code == "CHN":
        lane_load = 10.5
        truck_load = 550
        design_lanes = max(1, int(width / 3.5))
        impact_factor = 0.33 if span <= 5 else 0.25
    else:
        lane_load = 9.3
        truck_load = 325
        design_lanes = max(1, int(width / 3.6))
        impact_factor = min(0.33, 1.2 - 0.005 * span)

    M_lane = lane_load * span ** 2 / 8
    M_truck = truck_load * span / 4
    dist_factor = 1.2 / num_girders

    M_ll = (M_lane + M_truck) * design_lanes * (1 + impact_factor) * dist_factor
    V_ll = (lane_load * span / 2 + truck_load) * design_lanes * (1 + impact_factor) * dist_factor

    return {
        "dead_load_kN_per_m": round(dead_load, 1),
        "superimposed_dead_kN_per_m": round(superimposed_dead, 1),
        "design_lanes": design_lanes,
        "impact_factor": round(impact_factor, 3),
        "live_load_moment_kNm": round(M_ll, 0),
        "live_load_shear_kN": round(V_ll, 0),
        "girder_area_m2": round(girder_area, 3),
        "deck_area_m2": round(deck_area, 2),
    }


def calculate_arch_loads(span, width, num_ribs, rib_width, rib_depth,
                          deck_thickness, wearing_surface, curb_width, curb_height,
                          rise, num_spandrels, concrete=None, code="AASHTO"):
    """Calculate loads for an arch bridge."""
    if concrete is None:
        concrete = CONCRETE_C40

    rho = concrete["density_kg_m3"]

    # Deck dead load
    deck_w = width * deck_thickness * rho * 9.81 / 1000
    asphalt_w = width * wearing_surface * 2300 * 9.81 / 1000
    curb_w = 2 * curb_width * curb_height * rho * 9.81 / 1000
    barrier_w = 2 * 5.0

    # Arch rib self-weight (parabolic arc length ≈ L * (1 + 8/3*(h/L)²))
    h_over_L = rise / span
    arch_length = span * (1 + 8 / 3 * h_over_L ** 2)
    rib_w = arch_length * rib_width * rib_depth * num_ribs * rho * 9.81 / 1000 / span

    # Spandrel columns (average)
    avg_spandrel_h = rise * 0.4
    spandrel_w = num_spandrels * 0.5 * 0.5 * avg_spandrel_h * rho * 9.81 / 1000 / span

    dead_load = deck_w + asphalt_w + curb_w + barrier_w + rib_w + spandrel_w

    # Arch thrust: H = w*L²/(8*h) for parabolic arch under uniform load
    total_w = dead_load + 20  # + approximate live load
    arch_thrust = total_w * span ** 2 / (8 * rise)

    # Live load
    lane_load = 9.3
    truck_load = 325
    design_lanes = max(1, int(width / 3.6))
    M_lane = lane_load * span ** 2 / 8
    M_truck = truck_load * span / 4
    M_ll = (M_lane + M_truck) * design_lanes * (1 + 0.25)

    return {
        "dead_load_kN_per_m": round(dead_load, 1),
        "arch_thrust_kN": round(arch_thrust, 0),
        "live_load_moment_kNm": round(M_ll, 0),
        "arch_length_m": round(arch_length, 1),
        "design_lanes": design_lanes,
    }
