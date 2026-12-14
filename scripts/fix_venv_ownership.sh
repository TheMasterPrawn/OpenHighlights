#!/usr/bin/env bash
# One-off repair for a .venv left partially root-owned by an earlier
# `sudo ./scripts/setup_rocm.sh` run (sudo should only wrap individual
# steps, not the whole script -- see the guard now in setup_rocm.sh).
# Ported from clipmaker/scripts/fix_venv_ownership.sh (plan.md §10).
#
# Restores venv ownership to the invoking user, reinstalls a matching
# ROCm-built torch + torchvision pair, and verifies the GPU is visible.
#
# This needs sudo and must be run interactively (it will prompt for your
# password). Run it from anywhere; it locates the project root itself.
#
# Usage: ./scripts/fix_venv_ownership.sh

set -euo pipefail

if [ "$EUID" -eq 0 ]; then
  echo "Do not run this script with sudo -- it escalates internally only for the" >&2
  echo "chown step. Re-run as: ./scripts/fix_venv_ownership.sh" >&2
  exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
VENV_DIR="$PROJECT_ROOT/.venv"

echo "--- 1. Restoring $VENV_DIR ownership to $USER ---"
sudo chown -R "$USER:$USER" "$VENV_DIR"

echo
echo "--- 2. Reinstalling matching ROCm torch + torchvision ---"
"$VENV_DIR/bin/pip" install --force-reinstall --index-url https://download.pytorch.org/whl/rocm7.2 torch torchvision

echo
echo "--- 3. Verifying OpenHighlights sees the GPU ---"
(cd "$PROJECT_ROOT" && "$VENV_DIR/bin/python" -m openhighlights.gpu_check)

echo
echo "== Done. =="
