#!/usr/bin/env bash
# Backend'i Python kurulumu gerektirmeyen tek bir klasöre derler: desktop/build/backend/
set -euo pipefail

DESKTOP_DIR="$(cd "$(dirname "$0")/.." && pwd)"
BACKEND_DIR="$DESKTOP_DIR/../backend"
OUT_DIR="$DESKTOP_DIR/build/backend"
WORK_DIR="$DESKTOP_DIR/build/pyinstaller"
PYINSTALLER_VERSION="6.*"

cd "$BACKEND_DIR"
uv run --with "pyinstaller==$PYINSTALLER_VERSION" pyinstaller \
  --noconfirm \
  --clean \
  --onedir \
  --name copilot-backend \
  --distpath "$OUT_DIR" \
  --workpath "$WORK_DIR" \
  --specpath "$WORK_DIR" \
  --paths "$BACKEND_DIR" \
  --collect-submodules app \
  --collect-submodules uvicorn \
  packaging/entry.py

echo "Backend derlendi: $OUT_DIR/copilot-backend"
