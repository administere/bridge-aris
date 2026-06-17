#!/usr/bin/env bash
# ============================================================
#  Bridge Skill — ARIS 自动化工程环境一键安装
# ============================================================
#  用法: bash setup-aris.sh
# ============================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ARIS_REPO="${ARIS_REPO:-$HOME/Auto-claude-code-research-in-sleep}"

echo "=============================================="
echo "  Bridge Skill · ARIS 环境安装"
echo "=============================================="

# ---- Step 1: ARIS ----
if [ -d "$ARIS_REPO" ]; then
    echo "[1/3] ARIS 已存在，跳过克隆"
else
    echo "[1/3] 克隆 ARIS..."
    git clone https://github.com/wanshuiyin/Auto-claude-code-research-in-sleep.git "$ARIS_REPO"
fi

# ---- Step 2: Skills ----
echo "[2/3] 安装 ARIS skills..."
mkdir -p "$SCRIPT_DIR/.claude/skills"
echo "y" | bash "$ARIS_REPO/tools/install_aris.sh" "$SCRIPT_DIR"
echo "       ✅ $(ls "$SCRIPT_DIR/.claude/skills/" | wc -l) 个 skills"

# ---- Step 3: Config ----
echo "[3/3] 配置..."
mkdir -p "$SCRIPT_DIR/.claude"
if [ ! -f "$SCRIPT_DIR/.claude/settings.json" ]; then
    cat > "$SCRIPT_DIR/.claude/settings.json" <<'JSON'
{
  "description": "Bridge Skill — UAV survey to construction drawing pipeline",
  "env": {
    "ARIS_REVIEWER_PROVIDER": "manual"
  }
}
JSON
fi
echo "       ✅ 完成"

echo ""
echo "=============================================="
echo "  ✅ 安装完成"
echo="=============================================="
echo "  启动: cd $SCRIPT_DIR && claude"
echo "  运行: conda run -n bridge_skill ./run_bridge_skill.sh --generate-synthetic"
