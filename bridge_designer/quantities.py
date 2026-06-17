#!/usr/bin/env python3
"""Bill of Materials computation for bridge designs."""


def compute_bill_of_materials(span, width, girder_type, num_girders, girder_depth,
                               web_thickness, flange_width, flange_thickness,
                               deck_thickness, wearing_surface, curb_width, curb_height,
                               substructure, rebar, deck_rebar):
    """Compute concrete volumes, rebar masses, formwork, etc."""
    concrete = {}
    rebar_kg = {}

    # ── Concrete Volumes ──
    deck_vol = span * width * deck_thickness
    concrete["deck_slab"] = round(deck_vol, 1)

    # Girder concrete
    if girder_type == "I-beam":
        g_area = 2 * flange_width * flange_thickness + \
                 (girder_depth - 2 * flange_thickness) * web_thickness
    elif girder_type == "T-beam":
        g_area = flange_width * 0.20 + (girder_depth - 0.20) * 0.30
    else:
        g_area = girder_depth * 0.5 * 0.8
    girder_vol = g_area * span * num_girders
    concrete["girders"] = round(girder_vol, 1)

    # Curbs
    curb_vol = 2 * curb_width * curb_height * span
    concrete["curbs"] = round(curb_vol, 1)

    # Wearing surface
    asphalt_vol = span * width * wearing_surface
    concrete["asphalt_wearing"] = round(asphalt_vol, 1)

    # Piers
    pier_vol = 0
    for p in substructure.get("piers", []):
        try:
            sec = p.get("section", "1.0x2.0m").replace("m", "").split("x")
            pw, pl = float(sec[0]), float(sec[1])
            pier_vol += pw * pl * p.get("height", 5.0)
        except (ValueError, IndexError):
            pier_vol += 1.0 * 2.0 * p.get("height", 5.0)
    for p in substructure.get("piers", []):
        cap_vol = p.get("cap_width", 2.6) * width * 0.8 * p.get("cap_depth", 0.6)
        pier_vol += cap_vol
    if pier_vol > 0:
        concrete["piers"] = round(pier_vol, 1)

    # Abutments
    abut_vol = 0
    for a in substructure.get("abutments", []):
        abut_vol += 2.0 * a.get("width", width) * a.get("height", 5.0) * 0.6
    if abut_vol > 0:
        concrete["abutments"] = round(abut_vol, 1)

    # ── Rebar Masses ──
    # Girder rebar
    main_bars_str = rebar.get("main_bars", "8-Φ32")
    try:
        n_main = int(main_bars_str.split("-")[0])
        bar_dia = int(main_bars_str.split("Φ")[1])
        bar_area = {36: 7.99, 32: 6.313, 28: 4.834, 25: 3.853,
                     20: 2.466, 16: 1.579, 12: 0.888}.get(bar_dia, 4.0)
        girder_main_kg = n_main * bar_area * span * num_girders * 1.05  # +5% laps
        rebar_kg[f"Φ{bar_dia}"] = round(girder_main_kg, 0)
    except (ValueError, IndexError):
        pass

    # Deck rebar (estimated)
    deck_rebar_kg = deck_vol * 85  # ~85 kg/m³ for deck slab
    for bar_size in ["Φ16", "Φ12"]:
        if bar_size in rebar_kg:
            rebar_kg[bar_size] += round(deck_rebar_kg * 0.5, 0)
    if not rebar_kg:
        rebar_kg["Φ16"] = round(deck_rebar_kg, 0)

    # ── Totals ──
    total_concrete = sum(concrete.values())
    total_rebar = sum(rebar_kg.values())

    # Formwork
    formwork_m2 = round(
        span * width * 1.1  # deck soffit
        + span * girder_depth * 2 * num_girders  # girder sides
        + 2 * curb_height * span * 2  # curbs
        + sum(p.get("height", 5.0) * 2 * (1.0 + 2.0) for p in substructure.get("piers", []))
        , 0)

    return {
        "concrete_m3": concrete,
        "rebar_kg": rebar_kg,
        "total_concrete_m3": round(total_concrete, 1),
        "total_rebar_kg": round(total_rebar, 0),
        "formwork_m2": formwork_m2,
        "asphalt_m3": round(asphalt_vol, 1),
        "bearings_count": substructure.get("bearings_count", 4),
        "expansion_joints_m": round(width + 0.5, 1),
    }


def compute_arch_bom(span, width, num_ribs, rib_width, rib_depth, rise,
                      num_spandrels, spandrel_section, deck_thickness,
                      wearing_surface, curb_width, curb_height,
                      substructure, rebar, deck_rebar):
    """Compute BOM for arch bridges."""
    concrete = {}
    rebar_kg = {}

    # Arch ribs
    h_over_L = rise / span
    arch_len = span * (1 + 8 / 3 * h_over_L ** 2)
    rib_vol = arch_len * rib_width * rib_depth * num_ribs
    concrete["arch_ribs"] = round(rib_vol, 1)

    # Spandrel columns
    try:
        sec = spandrel_section.replace("m", "").split("x")
        col_area = float(sec[0]) * float(sec[1])
    except (ValueError, IndexError):
        col_area = 0.5 * 0.5
    avg_col_h = rise * 0.6
    spandrel_vol = col_area * avg_col_h * num_spandrels
    concrete["spandrel_columns"] = round(spandrel_vol, 1)

    # Deck
    deck_vol = span * width * deck_thickness
    concrete["deck_slab"] = round(deck_vol, 1)

    # Piers/abutments from substructure
    pier_vol = 0
    for p in substructure.get("piers", []):
        try:
            sec = p.get("section", "1.0x2.0m").replace("m", "").split("x")
            pier_vol += float(sec[0]) * float(sec[1]) * p.get("height", 5.0)
        except (ValueError, IndexError):
            pier_vol += 2.0 * p.get("height", 5.0)
    if pier_vol > 0:
        concrete["piers"] = round(pier_vol, 1)

    # Rebar (estimated ratios)
    try:
        main_str = rebar.get("main_bars", "8-Φ25")
        n_bars = int(main_str.split("-")[0])
        dia = int(main_str.split("Φ")[1])
        mass_per_m = {32: 6.313, 25: 3.853, 20: 2.466, 16: 1.579}.get(dia, 3.0)
        rib_rebar_kg = n_bars * mass_per_m * arch_len * num_ribs * 1.05
        rebar_kg[f"Φ{dia}"] = round(rib_rebar_kg, 0)
    except (ValueError, IndexError, AttributeError):
        rebar_kg["Φ25"] = round(rib_vol * 120, 0)

    deck_rebar_kg = deck_vol * 85
    rebar_kg["Φ16"] = round(deck_rebar_kg, 0)

    total_concrete = sum(concrete.values())
    total_rebar = sum(rebar_kg.values())

    return {
        "concrete_m3": concrete,
        "rebar_kg": rebar_kg,
        "total_concrete_m3": round(total_concrete, 1),
        "total_rebar_kg": round(total_rebar, 0),
        "formwork_m2": round(span * width * 1.2 + arch_len * (rib_width + 2 * rib_depth) * num_ribs, 0),
        "asphalt_m3": round(span * width * wearing_surface, 1),
        "bearings_count": substructure.get("bearings_count", 4),
        "expansion_joints_m": round(width + 0.5, 1),
    }
