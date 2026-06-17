#!/usr/bin/env bash
# ============================================================================
# Bridge Skill v0.4 — 无人机勘测 → 可施工桥梁工程图纸
# ============================================================================
# 用法:
#   ./run_bridge_skill.sh <pointcloud.las> [output_dir]
#   ./run_bridge_skill.sh --generate-synthetic [--span 30] [--width 8]
#   ./run_bridge_skill.sh --generate-synthetic --bridge-type arch
#
# 管道步骤:
#   1. (可选) 生成合成 / 真实感仿真点云
#   2. 点云处理 → bridge_params.json (地形剖面 / 植被过滤)
#   3. 工程结构设计 → detailed_design.json (配筋 / 荷载 / 材料清单)
#   4. FreeCAD 参数化建模 → bridge.FCStd / .step / .stl (可选)
#   5. 专业施工图生成 → 总体布置 / 主梁 / 下部 / 材料表
#
# 依赖: conda 环境 'bridge_skill' (open3d, laspy, freecad 可选)
# ============================================================================

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONDA_ENV="${BRIDGE_CONDA_ENV:-bridge_skill}"
# 查找 freecadcmd: 环境变量 > conda 环境 > 系统 PATH
if [[ -n "${FREECAD_CMD:-}" ]]; then
    : # 使用显式路径
elif [[ -x "$HOME/miniconda3/envs/${CONDA_ENV}/bin/freecadcmd" ]]; then
    FREECAD_CMD="$HOME/miniconda3/envs/${CONDA_ENV}/bin/freecadcmd"
elif command -v freecadcmd &>/dev/null; then
    FREECAD_CMD="freecadcmd"
else
    FREECAD_CMD=""  # 稍后检查
fi

# 颜色
RED='\033[0;31m'
GREEN='\033[0;32m'
CYAN='\033[0;36m'
NC='\033[0m'

log()  { echo -e "${CYAN}[桥梁管道]${NC} $*"; }
ok()   { echo -e "${GREEN}[✓]${NC} $*"; }
err()  { echo -e "${RED}[✗]${NC} $*"; exit 1; }

usage() {
    cat <<EOF
╔══════════════════════════════════════════════════════════════════╗
║  Bridge Skill v0.4 — 无人机勘测 → 可施工桥梁工程图纸              ║
╠══════════════════════════════════════════════════════════════════╣
║  管道流程:                                                       ║
║    点云 → 参数提取 → 工程设计 → 3D建模 → 施工图纸                 ║
╚══════════════════════════════════════════════════════════════════╝

用法:
  $0 <点云.las> [输出目录]
  $0 --generate-synthetic [选项]

选项:
  --generate-synthetic     生成合成桥梁点云
  --realistic              生成真实感 UAV 仿真点云
  --span N                 桥梁跨径 (米, 默认: 30)
  --width N                桥面宽度 (米, 默认: 8)
  --pier-height N          桥墩高度 (米, 默认: 5)
  --bridge-type TYPE       桥型: beam | arch | truss | auto (默认: auto)
  --design-code CODE       设计规范: AASHTO | CHN (默认: AASHTO)
  --live-load MODEL        活载模型: HL93 | CL1 (默认: HL93)
  --output-dir DIR         输出目录 (默认: ./bridge_output)
  --analyze                启用 OpenSeesPy 结构有限元分析
  --no-class-filter        禁用 LAS 分类植被过滤
  --help                   显示本帮助

输出:
  bridge_output/
  ├── bridge.las                  点云 (合成模式)
  ├── bridge_params.json          提取的结构参数
  ├── detailed_design.json        工程设计 (配筋+材料清单+荷载)
  ├── bridge.FCStd                FreeCAD 3D 模型
  ├── bridge.step                 STEP 交换格式
  ├── bridge.stl                  STL 网格
  └── drawings/
      ├── GA_drawing.svg          总体布置图
      ├── Superstructure_drawing.svg  主梁+桥面板构造图
      ├── Substructure_drawing.svg    桥墩+桥台构造图
      └── BOM_table.svg           材料清单

示例:
  # 一键演示
  $0 --generate-synthetic

  # 真实感 UAV 仿真
  $0 --generate-synthetic --realistic

  # 拱桥 (40m 跨)
  $0 --generate-synthetic --bridge-type arch --span 40

  # 处理真实无人机点云
  $0 survey_data.las ./my_bridge

  # 含结构分析
  $0 --generate-synthetic --analyze

  # 中国规范
  $0 --generate-synthetic --design-code CHN --live-load CL1
EOF
    exit 0
}

# ── 参数解析 ──────────────────────────────────────────────────────────
GENERATE_SYNTHETIC=false
REALISTIC=false
SPAN=30
WIDTH=8
PIER_HEIGHT=5
BRIDGE_TYPE="auto"
DESIGN_CODE="AASHTO"
LIVE_LOAD="HL93"
OUTPUT_DIR=""
DO_ANALYZE=false
INPUT_LAS=""
NO_CLASS_FILTER=""

while [[ $# -gt 0 ]]; do
    case "$1" in
        --generate-synthetic) GENERATE_SYNTHETIC=true; shift ;;
        --realistic) REALISTIC=true; shift ;;
        --span) SPAN="$2"; shift 2 ;;
        --width) WIDTH="$2"; shift 2 ;;
        --pier-height) PIER_HEIGHT="$2"; shift 2 ;;
        --bridge-type) BRIDGE_TYPE="$2"; shift 2 ;;
        --design-code) DESIGN_CODE="$2"; shift 2 ;;
        --live-load) LIVE_LOAD="$2"; shift 2 ;;
        --output-dir) OUTPUT_DIR="$2"; shift 2 ;;
        --analyze) DO_ANALYZE=true; shift ;;
        --no-class-filter) NO_CLASS_FILTER="--no-class-filter"; shift ;;
        --help|-h) usage ;;
        -*)
            echo "未知选项: $1"
            usage
            ;;
        *)
            INPUT_LAS="$1"
            shift
            ;;
    esac
done

# ── 环境验证 ──────────────────────────────────────────────────────────
if ! command -v conda &>/dev/null; then
    err "未找到 conda，请先安装 Miniconda"
fi

if ! conda env list 2>/dev/null | grep -q "$CONDA_ENV"; then
    err "Conda 环境 '$CONDA_ENV' 不存在。请运行: conda create -n bridge_skill python=3.10"
fi

# FreeCAD 可选 — 缺失时跳过
if [[ -z "${FREECAD_CMD:-}" ]] || ! command -v "$FREECAD_CMD" &>/dev/null; then
    log "未找到 FreeCAD — 将跳过 3D 建模步骤"
    FREECAD_AVAILABLE=false
else
    FREECAD_AVAILABLE=true
fi

# ── 输出目录 ──────────────────────────────────────────────────────────
if [[ -z "$OUTPUT_DIR" ]]; then
    if [[ -n "$INPUT_LAS" ]]; then
        BASENAME=$(basename "$INPUT_LAS" .las)
        OUTPUT_DIR="./${BASENAME}_output"
    else
        OUTPUT_DIR="./bridge_output"
    fi
fi
mkdir -p "$OUTPUT_DIR"
mkdir -p "$OUTPUT_DIR/drawings"
log "输出目录: $OUTPUT_DIR"

# ═══════════════════════════════════════════════════════════════════════
# 第1步: 生成合成数据 (可选)
# ═══════════════════════════════════════════════════════════════════════
if $GENERATE_SYNTHETIC; then
    INPUT_LAS="$OUTPUT_DIR/bridge.las"

    if $REALISTIC; then
        log "第1/5步: 生成真实感 UAV 仿真点云..."
        INPUT_LAS="$OUTPUT_DIR/bridge_realistic.las"
        conda run -n "$CONDA_ENV" python "$SCRIPT_DIR/generate_realistic_data.py" \
            --span "$SPAN" --width "$WIDTH" --pier-height "$PIER_HEIGHT" \
            --output "$INPUT_LAS" --density medium
    else
        log "第1/5步: 生成合成桥梁点云..."
        conda run -n "$CONDA_ENV" python "$SCRIPT_DIR/generate_synthetic_data.py" \
            --span "$SPAN" --width "$WIDTH" --pier-height "$PIER_HEIGHT" \
            --output "$INPUT_LAS"
    fi
    ok "点云已生成: $INPUT_LAS"
else
    if [[ -z "$INPUT_LAS" ]]; then
        err "未指定输入点云。请使用 --generate-synthetic 或提供 .las 文件路径"
    fi
    log "第1/5步: 使用输入点云: $INPUT_LAS"
fi

# ═══════════════════════════════════════════════════════════════════════
# 第2步: 点云处理 → bridge_params.json
# ═══════════════════════════════════════════════════════════════════════
log "第2/5步: 点云处理 → 提取桥梁结构参数..."

PARAMS_JSON="$OUTPUT_DIR/bridge_params.json"
conda run -n "$CONDA_ENV" python "$SCRIPT_DIR/bridge_pipeline.py" \
    "$INPUT_LAS" --output "$PARAMS_JSON" --bridge-type "$BRIDGE_TYPE" \
    $NO_CLASS_FILTER
ok "参数已提取: $PARAMS_JSON"

# 显示关键结果
conda run -n "$CONDA_ENV" python -c "
import json
with open('$PARAMS_JSON') as f:
    p = json.load(f)
d = p['dimensions']
t = p.get('terrain_profile', [])
ss = p.get('span_segments', [])
print(f'  桥型: {p[\"bridge_type\"]} | 跨径: {d[\"span_length\"]}m | 桥宽: {d[\"deck_width\"]}m')
print(f'  净空: {d[\"clearance_under_bridge\"]}m | 桥墩: {d[\"num_piers\"]} | 跨段: {d.get(\"num_spans\", 1)}')
if t:
    print(f'  地形剖面: {len(t)} 采样点, 高程范围: [{min(p[\"z\"] for p in t):.2f}, {max(p[\"z\"] for p in t):.2f}]m')
if ss:
    print(f'  跨段长度: {ss}')
"

# ═══════════════════════════════════════════════════════════════════════
# 第3步: 工程结构设计 → detailed_design.json
# ═══════════════════════════════════════════════════════════════════════
log "第3/5步: 工程结构设计 → 配筋计算 + 材料清单..."

DESIGN_JSON="$OUTPUT_DIR/detailed_design.json"
conda run -n "$CONDA_ENV" python "$SCRIPT_DIR/bridge_designer.py" \
    "$PARAMS_JSON" --output "$DESIGN_JSON" \
    --design-code "$DESIGN_CODE" --live-load "$LIVE_LOAD"
ok "工程设计完成: $DESIGN_JSON"

# 显示设计摘要
conda run -n "$CONDA_ENV" python -c "
import json
with open('$DESIGN_JSON') as f:
    d = json.load(f)
sup = d.get('superstructure', {})
qty = d.get('quantities', {})
ana = d.get('analysis', {})
print(f'  设计规范: {d.get(\"design_code\", \"N/A\")}')
print(f'  主梁类型: {sup.get(\"girder_type\", \"N/A\")} | {sup.get(\"num_girders\", \"?\")} 片 @ {sup.get(\"girder_spacing\", \"?\")}m')
print(f'  桥面板: {sup.get(\"deck_thickness\", 0)*1000:.0f}mm + {sup.get(\"wearing_surface\", 0)*1000:.0f}mm 沥青')
reinf = d.get('reinforcement', {}).get('girder', {})
if reinf:
    print(f'  主筋: {reinf.get(\"main_bars\", \"N/A\")} | 箍筋: {reinf.get(\"stirrups\", \"N/A\")}')
print(f'  混凝土总量: {qty.get(\"total_concrete_m3\", \"N/A\")} m³ | 钢筋总量: {qty.get(\"total_rebar_kg\", 0)/1000:.1f} 吨')
if 'deflection_ok' in ana:
    print(f'  挠度: {ana.get(\"max_deflection_mm\", \"?\")}mm (验算: {\"通过\" if ana.get(\"deflection_ok\") else \"不通过\"})')
"

# ═══════════════════════════════════════════════════════════════════════
# 第4步: FreeCAD 3D 建模 (可选)
# ═══════════════════════════════════════════════════════════════════════
if $FREECAD_AVAILABLE; then
    log "第4/5步: 构建 FreeCAD 3D 模型..."

    FREECAD_CONFIG="$OUTPUT_DIR/freecad_config.json"
    cat > "$FREECAD_CONFIG" <<JSONEOF
{
  "params": "$DESIGN_JSON",
  "output": "$OUTPUT_DIR/bridge.FCStd",
  "drawing": "$OUTPUT_DIR/drawings/FreeCAD_drawing.svg",
  "analyze": $DO_ANALYZE
}
JSONEOF

    FREECAD_RUNNER="$OUTPUT_DIR/_run_freecad.py"
    cat > "$FREECAD_RUNNER" <<'PYEOF'
import sys, json
sys.path.insert(0, ".")

with open("freecad_config.json") as f:
    config = json.load(f)

from freecad_bridge import load_params, create_bridge_model, create_techdraw_views

params = load_params(config["params"])
doc, objects = create_bridge_model(params)
doc.saveAs(config.get("output", "bridge.FCStd"))

import Part, Mesh
bridge = doc.getObject("Bridge") or doc.getObject("BridgeCompound")
if bridge:
    Part.export([bridge], config.get("output", "bridge.FCStd").replace(".FCStd", ".step"))
    Mesh.export([bridge], config.get("output", "bridge.FCStd").replace(".FCStd", ".stl"))

if config.get("drawing"):
    create_techdraw_views(doc, params, config["drawing"])

print(f"[freecad] 模型已保存: {config.get('output', 'bridge.FCStd')}")
PYEOF

    cp "$SCRIPT_DIR/freecad_bridge.py" "$OUTPUT_DIR/freecad_bridge.py"
    if "$FREECAD_CMD" "$FREECAD_RUNNER" 2>&1; then
        if [[ -f "$OUTPUT_DIR/bridge.FCStd" ]]; then
            ok "FreeCAD 模型: $OUTPUT_DIR/bridge.FCStd"
            ok "STEP 导出: $OUTPUT_DIR/bridge.step"
            ok "STL 导出: $OUTPUT_DIR/bridge.stl"
        fi
    else
        log "FreeCAD 无头模式运行遇到问题"
        log "可手动打开: freecad $OUTPUT_DIR/bridge.FCStd"
    fi
else
    log "第4/5步: 跳过 FreeCAD 建模 (不可用)"
fi

# ═══════════════════════════════════════════════════════════════════════
# 第5步: 专业施工图生成
# ═══════════════════════════════════════════════════════════════════════
log "第5/5步: 生成专业施工图纸..."

DRAWINGS_DIR="$OUTPUT_DIR/drawings"
conda run -n "$CONDA_ENV" python "$SCRIPT_DIR/bridge_drawing.py" \
    "$DESIGN_JSON" --output-dir "$DRAWINGS_DIR" --all

# 统计生成的文件
DRAWING_COUNT=$(ls -1 "$DRAWINGS_DIR"/*.svg 2>/dev/null | wc -l)
if [[ $DRAWING_COUNT -gt 0 ]]; then
    ok "已生成 $DRAWING_COUNT 张施工图纸:"
    for f in "$DRAWINGS_DIR"/*.svg; do
        echo "       $(basename "$f")"
    done
else
    err "图纸生成失败！"
fi

# ═══════════════════════════════════════════════════════════════════════
# 输出汇总
# ═══════════════════════════════════════════════════════════════════════

echo ""
echo "╔══════════════════════════════════════════════════════════════════╗"
echo "║      Bridge Skill v0.4 — 管道执行完毕                            ║"
echo "╠══════════════════════════════════════════════════════════════════╣"
printf "║  %-60s ║\n" "输出目录: $OUTPUT_DIR"
printf "║  %-60s ║\n" "  📊 bridge_params.json      — 提取的结构参数"
printf "║  %-60s ║\n" "  🔧 detailed_design.json    — 工程设计 + 材料清单"
printf "║  %-60s ║\n" "  🏗️  bridge.FCStd            — FreeCAD 3D 模型"
printf "║  %-60s ║\n" "  📐 bridge.step / .stl      — CAD 交换格式"
printf "║  %-60s ║\n" "  📄 drawings/               — 专业施工图纸:"
printf "║  %-60s ║\n" "      GA_drawing.svg          — 总体布置图 (平面+立面+横断)"
printf "║  %-60s ║\n" "      Superstructure_drawing  — 主梁+桥面板构造图"
printf "║  %-60s ║\n" "      Substructure_drawing    — 桥墩+桥台构造图"
printf "║  %-60s ║\n" "      BOM_table.svg           — 材料清单+规格表"
echo "╚══════════════════════════════════════════════════════════════════╝"
echo ""
echo "查看图纸: xdg-open $DRAWINGS_DIR/GA_drawing.svg"
echo "查看模型: freecad $OUTPUT_DIR/bridge.FCStd"
echo "查看输出: ls -lh $OUTPUT_DIR/"
