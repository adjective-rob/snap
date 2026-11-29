#!/bin/bash
# setup-mcp.sh — Register the Snap MCP server with your AI coding tools.
# Run this after `make build` to connect Snap to your agents.

set -e

SNAP_DIR="$(cd "$(dirname "$0")" && pwd)"
PYTHON="$SNAP_DIR/mcp-server/.venv/bin/python"
SERVER="$SNAP_DIR/mcp-server/server.py"

# Colors
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

echo ""
echo -e "${BLUE}Snap MCP Setup${NC}"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

# Verify the server works
if [ ! -f "$PYTHON" ]; then
    echo -e "${YELLOW}Python venv not found. Run 'make build' first.${NC}"
    exit 1
fi

if ! "$PYTHON" -c "from server import mcp" 2>/dev/null; then
    echo -e "${YELLOW}MCP server failed to import. Run 'cd mcp-server && uv pip install -e .' first.${NC}"
    exit 1
fi

echo -e "${GREEN}✓${NC} MCP server verified"
echo ""

# ── Config merging ───────────────────────────────────────────
# Add the snap server to a client's JSON config. Paths and file contents reach
# Python as data (argv and file reads), never pasted into its source. Anything
# that is not a JSON object is reported and left untouched, and the file is
# replaced in one step so an interrupted run cannot truncate it.
merge_config() {
    "$PYTHON" - "$1" "$PYTHON" "$SERVER" <<'PY'
import json, os, sys, tempfile

config, python, server = sys.argv[1:]
path = os.path.realpath(config)  # keep symlinked dotfiles symlinked

text = ""
if os.path.exists(path):
    with open(path, encoding="utf-8") as f:
        text = f.read()
try:
    data = json.loads(text) if text.strip() else {}
except ValueError as e:
    sys.exit(f"error: {config} is not valid JSON ({e}). Left unchanged; fix it and re-run.")
if not isinstance(data, dict) or not isinstance(data.get("mcpServers", {}), dict):
    sys.exit(f"error: {config} is not in the expected format. Left unchanged.")
data.setdefault("mcpServers", {})["snap"] = {"command": python, "args": [server]}

fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path))  # created 0600
try:
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    if os.path.exists(path):
        os.chmod(tmp, os.stat(path).st_mode & 0o777)
    os.replace(tmp, path)
except BaseException:
    os.unlink(tmp)
    raise
PY
}

# ── Claude Code ──────────────────────────────────────────────
setup_claude_code() {
    if command -v claude &>/dev/null; then
        claude mcp remove snap 2>/dev/null || true
        claude mcp add --transport stdio snap -- "$PYTHON" "$SERVER"
        echo -e "${GREEN}✓${NC} Claude Code — registered"
    else
        echo -e "${YELLOW}⊘${NC} Claude Code — not installed, skipping"
    fi
}

# ── Claude Desktop ───────────────────────────────────────────
setup_claude_desktop() {
    local config=""
    # Linux
    if [ -d "$HOME/.config/Claude" ]; then
        config="$HOME/.config/Claude/claude_desktop_config.json"
    fi
    # macOS
    if [ -d "$HOME/Library/Application Support/Claude" ]; then
        config="$HOME/Library/Application Support/Claude/claude_desktop_config.json"
    fi

    if [ -z "$config" ]; then
        echo -e "${YELLOW}⊘${NC} Claude Desktop — not installed, skipping"
        return
    fi

    merge_config "$config"
    echo -e "${GREEN}✓${NC} Claude Desktop — configured at $config"
}

# ── Cursor ───────────────────────────────────────────────────
setup_cursor() {
    local config="$HOME/.cursor/mcp.json"
    local dir="$HOME/.cursor"

    if [ ! -d "$dir" ]; then
        echo -e "${YELLOW}⊘${NC} Cursor — not installed, skipping"
        return
    fi

    merge_config "$config"
    echo -e "${GREEN}✓${NC} Cursor — configured at $config"
}

# ── Windsurf ─────────────────────────────────────────────────
setup_windsurf() {
    local config="$HOME/.codeium/windsurf/mcp_config.json"
    local dir="$HOME/.codeium/windsurf"

    if [ ! -d "$dir" ]; then
        echo -e "${YELLOW}⊘${NC} Windsurf — not installed, skipping"
        return
    fi

    merge_config "$config"
    echo -e "${GREEN}✓${NC} Windsurf — configured at $config"
}

# ── Run setup ────────────────────────────────────────────────
echo "Detecting installed tools..."
echo ""

setup_claude_code
setup_claude_desktop
setup_cursor
setup_windsurf

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""
echo "Done. Take a snap (Ctrl+Shift+S) and ask your agent:"
echo ""
echo -e "  ${BLUE}\"check my latest snap annotation\"${NC}"
echo ""
echo "Manual registration for other MCP clients:"
echo ""
echo "  command: $PYTHON"
echo "  args:    $SERVER"
echo ""
