# Bridge Skill — UAV Survey → Bridge Construction Drawings

> AI-powered automated pipeline: drone LiDAR point cloud → engineering design → 3D model → construction drawings. Integrated with ARIS (80+ AI research skills).

## Quick Start

```bash
git clone https://github.com/administere/bridge-skill.git
cd bridge-skill
bash setup-aris.sh                          # Install ARIS research environment
conda run -n bridge_skill ./run_bridge_skill.sh --generate-synthetic
```

No GPU required. No API key needed.

## Pipeline

```
  UAV LiDAR (.las)
       │
  ┌────▼─────────────────────────┐
  │ bridge_pipeline.py            │  RANSAC + DBSCAN + PCA
  │ → bridge_params.json          │  Veg filtering, arch detection
  └──────────────────────────────┘
       │
  ┌────▼─────────────────────────┐
  │ bridge_designer.py            │  11 modules, 7 bridge types
  │ → detailed_design.json        │  AASHTO + JTG design codes
  └──────────────────────────────┘
       │
  ┌────▼─────────────────────────┐
  │ freecad_bridge.py             │  Parametric 3D model
  │ → bridge.FCStd + .step + .stl │
  └──────────────────────────────┘
       │
  ┌────▼─────────────────────────┐
  │ bridge_drawing.py             │  Professional SVG drawings
  │ → 4 drawing sheets            │  GA / Superstructure / Sub / BOM
  └──────────────────────────────┘
```

## Supported Bridge Types

| Span | Type | Design Content |
|------|------|---------------|
| ≤15m | RC T-beam | Section + rebar + deflection |
| 15-35m | RC I-beam | Section + rebar + deflection |
| 35-45m | Prestressed concrete | AASHTO strands + losses + stress check |
| 45-150m | Steel I-girder | Welded plate + stiffener iteration + shear |
| Arch | Parabolic arch | Rib + spandrel columns + thrust verification |

## Testing

```bash
conda run -n bridge_skill python test_bridge_designer.py   # 32 tests — design engine
conda run -n bridge_skill python test_bridge_pipeline.py   # 31 tests — point cloud pipeline
```

## ARIS Research Environment

80 AI research skills for automated literature review, idea discovery, paper writing:

```bash
claude                  # Launch ARIS-powered research session
/research-lit "UAV bridge inspection"     # Literature review
/idea-discovery "automated SHM from LiDAR" # Find novel directions
```

## Environment

- Conda: `bridge_skill` (Python 3.10, open3d, laspy, freecad=0.21.2)
- FreeCAD headless auto-detected; gracefully degrades if unavailable

## Accuracy

| Metric | Synthetic | Realistic UAV |
|--------|:--:|:--:|
| Span | <1% | ~3% |
| Width | <2% | ~10% |
| Pier detection | 100% | 100% |
| ASRPS point accuracy | ~2cm | ✅ |

---

🤖 AI-assisted · ARIS Automated Engineering Environment
