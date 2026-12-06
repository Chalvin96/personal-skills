#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

usage() {
  cat <<'EOF'
Usage: ./setup.sh [--no-npm]

Installs the OpenSpec CLI globally (unless --no-npm is passed), copies the
wayfinder-driven OpenSpec schema to ~/.local/share/openspec/schemas/, and
installs wayfinder-validate into ~/.local/bin/.

Install personal skills globally with:
  npx skills add Chalvin96/personal-skills --global --all
EOF
}

INSTALL_NPM="true"
while [[ $# -gt 0 ]]; do
  case "$1" in
    -h|--help)
      usage
      exit 0
      ;;
    --no-npm)
      INSTALL_NPM="false"
      shift
      ;;
    *)
      usage >&2
      exit 2
      ;;
  esac
done

require() {
  command -v "$1" >/dev/null || {
    echo "Missing required command: $1" >&2
    exit 1
  }
}

if [[ "$INSTALL_NPM" == "true" ]]; then
  require npm
  npm install --global @fission-ai/openspec
fi

SCHEMA_DEST="${XDG_DATA_HOME:-$HOME/.local/share}/openspec/schemas/wayfinder-driven"
mkdir -p "$(dirname "$SCHEMA_DEST")"
rm -rf "$SCHEMA_DEST"
cp -R "$SCRIPT_DIR/schemas/wayfinder-driven" "$SCHEMA_DEST"

BIN_DEST="$HOME/.local/bin"
mkdir -p "$BIN_DEST"
install -m 0755 "$SCRIPT_DIR/scripts/validate-wayfinder-change.py" "$BIN_DEST/wayfinder-validate"

echo "Installed wayfinder-driven schema to $SCHEMA_DEST"
echo "Installed wayfinder-validate to $BIN_DEST/wayfinder-validate"
if [[ ":$PATH:" != *":$BIN_DEST:"* ]]; then
  echo "Note: add $BIN_DEST to your PATH to run wayfinder-validate directly."
fi
