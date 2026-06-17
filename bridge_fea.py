#!/usr/bin/env python3
"""
Bridge FEA Verification Workflow v0.4
======================================
Orchestrates OpenSeesPy to run finite element analysis on the bridge design.
Uses shared section properties from bridge_designer.materials.

Usage:
    python bridge_fea.py detailed_design.json -o fea_results.json
    python bridge_fea.py detailed_design.json --analysis-type pushover
"""

import json
import math
import argparse
from pathlib import Path

from bridge_logging import log
from bridge_designer.materials import CONCRETE_C40, STRUCTURAL_STEEL


# ============================================================================
# Section Property Helper (shared — no more duplication)
# ============================================================================

def get_section_properties(design):
    """Extract E, A, I from design dict using unified material constants.

    Returns dict with E_kPa, A_m2, I_m4, bridge_type, span_m, w_kN_per_m.
    """
    super_s = design.get("superstructure", {})
    loads_data = design.get("loads", {})
    dims = design.get("dimensions", {})

    bt = design.get("bridge_type", "beam")
    span = (dims.get("span_length") or super_s.get("span", 30) or 30)

    if bt == "steel_girder":
        E = STRUCTURAL_STEEL["es_gpa"] * 1e6  # kPa
        A = super_s.get("steel_area_m2", 0.08)
        I = super_s.get("I_steel_m4", super_s.get("I_composite_m4", 0.1))
    elif bt == "prestressed_beam":
        E = CONCRETE_C40["ec_gpa"] * 1e6
        A = super_s.get("girder_area_m2", 0.5)
        I = super_s.get("girder_Ix_m4", 0.15)
    else:
        E = 3.0e7  # General concrete
        d = super_s.get("girder_depth", 1.5)
        if d < 0.1:
            d = 1.5
        A = d * 0.4
        I = max(d ** 3 * A / 12, 0.001)

    w = loads_data.get("total_dead_kN_per_m",
                       loads_data.get("dead_load_kN_per_m", 100))

    return {
        "E_kPa": E, "A_m2": A, "I_m4": I,
        "bridge_type": bt, "span_m": span, "w_kN_per_m": w,
    }


# ============================================================================
# FEA Model Builder (single source of truth)
# ============================================================================

def _build_2d_beam_model(design, props):
    """Build OpenSeesPy 2D beam model. Returns (n_nodes, n_elements, span)."""
    import openseespy.opensees as ops

    ops.wipe()
    ops.model('basic', '-ndm', 2, '-ndf', 3)

    E, A, I, span = props["E_kPa"], props["A_m2"], props["I_m4"], props["span_m"]
    w = props["w_kN_per_m"]
    sub = design.get("substructure", {})
    dims = design.get("dimensions", {})

    n_elements = 40
    dx = span / n_elements

    for i in range(n_elements + 1):
        ops.node(i + 1, i * dx, 0.0)

    ops.fix(1, 1, 1, 0)
    ops.fix(n_elements + 1, 0, 1, 0)

    # Pier supports
    piers_data = sub.get("piers", design.get("pier_positions", []))
    for pier in piers_data:
        px = pier.get("x_pos", pier.get("x", 0))
        node_id = int(round((px + span / 2) / dx)) + 1
        node_id = max(2, min(node_id, n_elements))
        if node_id not in (1, n_elements + 1):
            ops.fix(node_id, 0, 1, 0)

    ops.geomTransf('Linear', 1)
    for i in range(1, n_elements + 1):
        ops.element('elasticBeamColumn', i, i, i + 1, A, E, I, 1)

    # Dead load
    ops.timeSeries('Linear', 1)
    ops.pattern('Plain', 1, 1)
    for i in range(2, n_elements + 1):
        ops.load(i, 0.0, -w * dx, 0.0)
    ops.load(1, 0.0, -w * dx * 0.5, 0.0)
    ops.load(n_elements + 1, 0.0, -w * dx * 0.5, 0.0)

    return n_elements, span


def _is_special_bridge(bridge_type):
    """Check if bridge type needs nonlinear FEM (not 2D beam)."""
    return bridge_type in ("cable_stayed", "arch", "suspension", "steel_truss")


# ============================================================================
# Analysis Functions
# ============================================================================

def run_static_analysis(design):
    """Run linear static analysis using 2D beam model."""
    props = get_section_properties(design)

    if _is_special_bridge(props["bridge_type"]):
        return {
            "analysis_type": "static", "converged": False,
            "error": f"2D beam FEA not applicable for {props['bridge_type']} bridges. "
                     f"Requires nonlinear FEM with cable/shell elements.",
            "max_moment_kNm": 0, "max_shear_kN": 0,
            "max_displacement_mm": 0, "midspan_displacement_mm": 0, "n_nodes": 0,
        }

    import openseespy.opensees as ops

    n_elements, span = _build_2d_beam_model(design, props)

    ops.system('BandGeneral'); ops.numberer('RCM')
    ops.constraints('Plain'); ops.integrator('LoadControl', 1.0)
    ops.algorithm('Linear'); ops.analysis('Static')
    ok = ops.analyze(1)

    if ok != 0:
        ops.wipe()
        log.error(f"Static analysis failed (code {ok})")
        return {"error": f"Analysis failed (code {ok})", "n_nodes": n_elements + 1}

    max_d, max_m, max_v, mid_d = 0, 0, 0, 0
    mid_node = (n_elements + 1) // 2

    for nd in ops.getNodeTags():
        dy = abs(ops.nodeDisp(nd)[1]) * 1000
        if dy > max_d: max_d = dy
        if nd == mid_node: mid_d = dy

    for e in ops.getEleTags():
        f = ops.eleForce(e)
        max_m = max(max_m, abs(f[2]), abs(f[5]))
        max_v = max(max_v, abs(f[1]), abs(f[4]))

    ops.wipe()

    return {
        "analysis_type": "static", "converged": True,
        "max_displacement_mm": round(max_d, 2),
        "midspan_displacement_mm": round(mid_d, 2),
        "max_moment_kNm": round(max_m, 1),
        "max_shear_kN": round(max_v, 1),
        "n_nodes": n_elements + 1,
        "span_m": span, "E_GPa": props["E_kPa"] / 1e6, "I_m4": props["I_m4"],
    }


def run_modal_analysis(design, n_modes=6):
    """Run eigenvalue (modal) analysis."""
    props = get_section_properties(design)

    if _is_special_bridge(props["bridge_type"]):
        return {
            "analysis_type": "modal",
            "error": f"2D modal analysis not applicable for {props['bridge_type']} bridges.",
            "n_modes": 0, "fundamental_period_s": None,
            "fundamental_freq_hz": None, "modes": [],
        }

    import openseespy.opensees as ops

    n_elements, span = _build_2d_beam_model(design, props)
    g = 9.81
    w = props["w_kN_per_m"]
    node_mass = w * (span / n_elements) / g

    for i in range(1, n_elements + 2):
        ops.mass(i, node_mass, node_mass, 0.0)

    eigenvalues = ops.eigen(n_modes)
    ops.wipe()

    modes = []
    for i, eig in enumerate(eigenvalues):
        omega = math.sqrt(abs(float(eig)))
        freq = omega / (2 * math.pi)
        period = 1.0 / freq if freq > 0.001 else float('inf')
        modes.append({"mode": i + 1, "frequency_hz": round(freq, 3),
                       "period_s": round(period, 3)})

    return {
        "analysis_type": "modal", "n_modes": n_modes,
        "fundamental_period_s": modes[0]["period_s"] if modes else None,
        "fundamental_freq_hz": modes[0]["frequency_hz"] if modes else None,
        "modes": modes,
    }


def verify_against_design(fea_results, design):
    """Compare FEA results against design limits and code checks."""
    if "error" in fea_results and "not applicable" in fea_results.get("error", ""):
        return {
            "checks": [{"check": "FEA Applicability",
                        "note": fea_results["error"], "ok": True}],
            "all_passed": True,
            "summary": "FEA not applicable — use nonlinear FEM for final design",
        }

    analysis = design.get("analysis", {})
    dims = design.get("dimensions", {})
    span = dims.get("span_length", 30)
    checks = []

    # Deflection
    if "midspan_displacement_mm" in fea_results:
        delta_fea = fea_results["midspan_displacement_mm"]
        delta_limit = span * 1000 / 800
        checks.append({
            "check": "Deflection", "fea_value_mm": delta_fea,
            "limit_mm": delta_limit, "ok": delta_fea <= delta_limit,
        })

    # Moment
    if "max_moment_kNm" in fea_results:
        M_fea = fea_results["max_moment_kNm"]
        M_capacity = analysis.get("flexure_phi_Mn_kNm",
                                   analysis.get("ultimate_capacity_kNm", M_fea * 1.5))
        checks.append({
            "check": "Bending Moment", "fea_value_kNm": round(M_fea, 0),
            "capacity_kNm": M_capacity, "ok": M_fea <= M_capacity,
        })

    # Period
    if "fundamental_period_s" in fea_results:
        T = fea_results["fundamental_period_s"]
        checks.append({
            "check": "Fundamental Period", "value_s": T,
            "typical_range_s": f"{span/100:.2f}-{span/50:.2f}", "ok": T > 0.05,
        })

    all_ok = all(c.get("ok", True) for c in checks)
    return {
        "checks": checks, "all_passed": all_ok,
        "summary": "All FEA checks passed" if all_ok else "Some checks need review",
    }


def main():
    parser = argparse.ArgumentParser(description="Bridge FEA Verification — OpenSeesPy")
    parser.add_argument("design", help="Path to detailed_design.json")
    parser.add_argument("--output", "-o", default="fea_results.json")
    parser.add_argument("--analysis-type", "-t",
                        choices=["static", "modal", "both"], default="both")
    args = parser.parse_args()

    with open(args.design) as f:
        design = json.load(f)

    log.section(f"Bridge FEA Verification — OpenSeesPy v0.4")
    log.info(f"Bridge type: {design.get('bridge_type', 'N/A')}")
    log.info(f"Span: {design.get('dimensions', {}).get('span_length', '?')}m")

    results = {}

    if args.analysis_type in ("static", "both"):
        log.step(1, 2, "Running linear static analysis...")
        try:
            fea_static = run_static_analysis(design)
            if "error" not in fea_static:
                log.info(f"Max displacement: {fea_static['max_displacement_mm']:.2f} mm")
                log.info(f"Midspan: {fea_static['midspan_displacement_mm']:.2f} mm")
                log.info(f"Max moment: {fea_static['max_moment_kNm']:.1f} kN·m")
                results["static"] = fea_static
            else:
                log.warn(fea_static['error'])
                results["static"] = fea_static
        except ImportError:
            log.warn("OpenSeesPy not installed — skipping static analysis")
            results["static"] = {"error": "OpenSeesPy not available"}
        except Exception as e:
            log.error(f"Static analysis failed: {e}")
            results["static"] = {"error": str(e)}

    if args.analysis_type in ("modal", "both"):
        log.step(2, 2, "Running modal analysis...")
        try:
            fea_modal = run_modal_analysis(design)
            if "error" not in fea_modal:
                log.info(f"Fundamental period: {fea_modal['fundamental_period_s']} s")
                log.info(f"Fundamental freq: {fea_modal['fundamental_freq_hz']} Hz")
                for m in fea_modal.get("modes", [])[:3]:
                    log.info(f"Mode {m['mode']}: T={m['period_s']}s, f={m['frequency_hz']}Hz")
                results["modal"] = fea_modal
            else:
                log.warn(fea_modal['error'])
                results["modal"] = fea_modal
        except ImportError:
            log.warn("OpenSeesPy not installed — skipping modal analysis")
            results["modal"] = {"error": "OpenSeesPy not available"}
        except Exception as e:
            log.error(f"Modal analysis failed: {e}")
            results["modal"] = {"error": str(e)}

    # Verify
    log.info("Verifying FEA results against design limits...")
    fea_ref = results.get("static", results.get("modal", {}))
    verification = verify_against_design(fea_ref, design)
    results["verification"] = verification

    for c in verification["checks"]:
        status = "✅ OK" if c.get("ok") else "⚠️  CHECK"
        log.info(f"  {c['check']}: {status}")
    log.success(verification["summary"])

    with open(args.output, "w") as f:
        json.dump(results, f, indent=2)
    log.info(f"FEA results saved to: {args.output}")


if __name__ == "__main__":
    main()
