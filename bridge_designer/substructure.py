#!/usr/bin/env python3
"""Substructure design — piers, abutments, bearings, foundations."""


def design_substructure(piers_data, abutments_data, width, clearance,
                         girder_depth, deck_thickness, abutment_type="seat"):
    """Design bridge substructure elements."""
    result = {"piers": [], "abutments": [], "bearing_type": "laminated_elastomeric"}

    # ── Piers ──
    for p in piers_data:
        pier_h = p.get("height", clearance)
        if pier_h < 1.0:
            pier_h = max(clearance, 3.0)

        # Section sizing by height
        if pier_h < 5:
            section = "1.0x1.5m"
        elif pier_h < 10:
            section = "1.2x2.0m"
        elif pier_h < 20:
            section = "1.5x2.5m"
        else:
            section = "2.0x3.0m"

        # Cap sizing
        cap_w = max(2.0, float(section.split('x')[1].replace('m', '')) + 0.6)
        cap_d = 0.6 if pier_h < 10 else 0.8

        # Foundation
        if pier_h < 5:
            foundation = "spread_footing_3x3x0.8m"
        elif pier_h < 10:
            foundation = "spread_footing_4x4x1.0m"
        else:
            foundation = "pile_group_4xΦ1.0m_x_15m"

        result["piers"].append({
            "height": round(pier_h, 1),
            "section": section,
            "x_pos": p.get("x_pos", p.get("x", 0)),
            "y_pos": p.get("y_pos", p.get("y", 0)),
            "cap_width": round(cap_w, 1),
            "cap_depth": round(cap_d, 1),
            "foundation": foundation,
        })

    # ── Abutments ──
    for a in abutments_data:
        result["abutments"].append({
            "height": round(a.get("height", clearance), 1),
            "width": round(width + 1.0, 1),
            "x_pos": a.get("x_pos", a.get("x", 0)),
            "y_pos": a.get("y_pos", a.get("y", 0)),
            "type": abutment_type,
        })

    # ── Bearings ──
    n_supports = max(2, len(piers_data) + 2)  # piers + 2 abutments
    result["bearings_count"] = n_supports * 2  # 2 bearings per support line
    result["bearing_type"] = "laminated_elastomeric_500x400x96"

    # ── Backfill / wingwalls for abutments ──
    result["abutment_type"] = abutment_type
    result["wingwall_length_m"] = round(clearance * 0.5, 1) if clearance > 0 else 3.0

    return result
