#!/usr/bin/env python3
"""Structural analysis for beam bridges."""

from .materials import CONCRETE_C40


def analyze_beam_bridge(span, w_dead, w_super, M_ll, V_ll, num_girders,
                         girder_depth, girder_type, concrete=None,
                         span_segments=None):
    """Structural analysis — simple span or continuous beam.

    When span_segments has >1 entries, uses continuous beam coefficients.
    Continuous beams reduce design moments 30-50% vs simple span.
    """
    if concrete is None:
        concrete = CONCRETE_C40

    is_continuous = span_segments and len(span_segments) >= 2
    gamma_dc = 1.25
    gamma_dw = 1.50
    gamma_ll = 1.75

    if is_continuous:
        Lmax = max(span_segments)
        n = len(span_segments)
        c_neg = 1 / 10 if n == 3 else (1 / 9 if n == 2 else 1 / 11)
        M_dc = w_dead * Lmax ** 2 * c_neg
        M_dw = w_super * Lmax ** 2 * c_neg
        M_ll_adj = M_ll * c_neg * 8  # Adjust from simple-span wL²/8 basis
        Mu_total = gamma_dc * M_dc + gamma_dw * M_dw + gamma_ll * M_ll_adj
        Mu_per_girder = Mu_total / num_girders
        V_dc = 1.15 * w_dead * Lmax / 2
        V_dw = 1.15 * w_super * Lmax / 2
        Vu_total = gamma_dc * V_dc + gamma_dw * V_dw + gamma_ll * V_ll
        Vu_per_girder = Vu_total / num_girders
        Ec = concrete["ec_gpa"] * 1e6
        I_girder = max(girder_depth ** 3 * 0.05, 0.01)
        w_ll = 9.3 * max(1, int(8.0 / 3.6)) / num_girders
        deflection = w_ll * Lmax ** 4 / (185 * Ec * I_girder) * 1000
        beam_type = f"continuous ({n} spans)"
    else:
        M_dc = w_dead * span ** 2 / 8
        M_dw = w_super * span ** 2 / 8
        Mu_total = gamma_dc * M_dc + gamma_dw * M_dw + gamma_ll * M_ll
        Mu_per_girder = Mu_total / num_girders
        V_dc = w_dead * span / 2
        V_dw = w_super * span / 2
        Vu_total = gamma_dc * V_dc + gamma_dw * V_dw + gamma_ll * V_ll
        Vu_per_girder = Vu_total / num_girders
        Ec = concrete["ec_gpa"] * 1e6
        I_girder = max(girder_depth ** 3 * 0.05, 0.01)
        w_ll = 9.3 * max(1, int(8.0 / 3.6)) / num_girders
        deflection = 5 * w_ll * span ** 4 / (384 * Ec * I_girder) * 1000
        beam_type = "simple span"

    return {
        "Mu_total_kNm": round(Mu_total, 0),
        "Mu_per_girder_kNm": round(Mu_per_girder, 0),
        "Vu_total_kN": round(Vu_total, 0),
        "Vu_per_girder_kN": round(Vu_per_girder, 0),
        "deflection_mm": round(deflection, 1),
        "beam_type": beam_type,
        "is_continuous": is_continuous,
    }
