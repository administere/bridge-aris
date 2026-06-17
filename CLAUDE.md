# Bridge Skill v0.4 — UAV Survey → Constructable Bridge Drawings

ARIS-powered automated pipeline from drone LiDAR point clouds to engineering construction drawings.

## Quick Start

```bash
bash setup-aris.sh                    # One-time: install ARIS skills
conda run -n bridge_skill ./run_bridge_skill.sh --generate-synthetic
claude                                # Launch with AI research skills
```

## Pipeline

```
UAV LiDAR (.las) → bridge_pipeline.py → bridge_designer.py → freecad_bridge.py → bridge_drawing.py
                         ↓                      ↓                   ↓                    ↓
                   bridge_params.json    detailed_design.json   bridge.FCStd        4 SVG drawings
                                                                 .step/.stl        (GA/SS/Sub/BOM)
```

## Architecture

### Point Cloud Processing (`bridge_pipeline.py`)
- Voxel downsampling (0.1m) → multi-plane RANSAC → DBSCAN clustering → PCA axis extraction
- Vegetation filtering (LAS Class 3/4/5)
- Arch curvature detection (2nd-order polynomial fit)
- Z-based fallback pier search
- Terrain profile extraction (40 samples along centerline)
- Multi-span computation

### Engineering Design (`bridge_designer/` — 11 modules)
- 7 bridge types: T-beam, I-beam, box girder, prestressed, steel girder, steel truss, arch
- Design codes: AASHTO LRFD 9th Ed + JTG D60-2015
- Auto-routing by span length
- Modules: materials, loads, analysis, rebar, prestressed, steel, arch_cable, beam_bridge, quantities, substructure

### 3D Modeling (`freecad_bridge.py`)
- Parametric FreeCAD model generation (freecadcmd headless)
- Output: .FCStd + .step + .stl

### Construction Drawings (`bridge_drawing.py`)
- 4 sheets: GA-01, SS-01, SS-02, BOM-01
- SVG format with professional drafting conventions

## Testing

```bash
conda run -n bridge_skill python test_bridge_designer.py   # 32 tests
conda run -n bridge_skill python test_bridge_pipeline.py   # 31 tests
```

## Environment

- Conda env: `bridge_skill` (Python 3.10, open3d, laspy, freecad=0.21.2)
- FreeCAD headless auto-detected; gracefully degrades if unavailable

## ARIS Integration

80 research skills available inside `claude`. Common commands:
- `/research-lit "UAV bridge inspection point cloud"` — literature review
- `/idea-discovery "automated structural assessment from LiDAR"` — find novel directions
- `/code-review` — review code changes
- `/paper-writing "report"` — generate paper from findings
