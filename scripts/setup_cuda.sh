#!/usr/bin/env bash
# Prerequisite setup for GPU-accelerated OCR (EasyOCR on CUDA) in
# OpenHighlights. Ported from clipmaker/scripts/setup_cuda.sh (plan.md §10)
# -- same proven steps, same hardware.
#
# Target hardware: NVIDIA GeForce RTX 5060 Ti 16GB (Blackwell). Needs a
# reasonably current NVIDIA driver; the pip torch wheel bundles its own CUDA
# runtime, so no system CUDA toolkit install is required.
#
# This script needs sudo only for the driver install step, and must be run
# interactively (it will prompt for your password). Run it from anywhere;
# it locates the project root itself.
#
# Usage: ./scripts/setup_cuda.sh

set -euo pipefail

if [ "$EUID" -eq 0 ]; then
  echo "Do not run this script with sudo -- it escalates internally only for the" >&2
  echo "driver-install step. Running the whole script as root leaves files under" >&2
  echo "\$VENV_DIR owned by root, which then breaks 'pip install' as your normal" >&2
  echo "user. Re-run as: ./scripts/setup_cuda.sh" >&2
  exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
VENV_DIR="$PROJECT_ROOT/.venv"

echo "== OpenHighlights CUDA GPU setup =="

echo
echo "--- 1. Checking for an NVIDIA GPU ---"
LSPCI_OUT="$(lspci)"
if ! grep -iq "NVIDIA" <<< "$LSPCI_OUT"; then
  echo "No NVIDIA GPU found via lspci. Aborting." >&2
  exit 1
fi
grep -i "NVIDIA" <<< "$LSPCI_OUT"

echo
echo "--- 2. Checking the NVIDIA driver ---"
if command -v nvidia-smi >/dev/null 2>&1 && nvidia-smi >/dev/null 2>&1; then
  echo "Driver already installed and working:"
  nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv,noheader
else
  echo "No working NVIDIA driver found -- installing via ubuntu-drivers."
  sudo apt update
  sudo ubuntu-drivers install
  echo
  echo "A reboot is required before the new driver is active (and before Secure"
  echo "Boot MOK enrollment, if prompted at boot, is completed). Reboot, then"
  echo "re-run this script to continue."
  exit 0
fi

echo
echo "--- 3. Installing a matching CUDA-enabled PyTorch into the project venv ---"
if [ ! -d "$VENV_DIR" ]; then
  echo "No venv found at $VENV_DIR -- create it first with:"
  echo "  python3 -m venv $VENV_DIR && $VENV_DIR/bin/pip install -r $PROJECT_ROOT/requirements.txt"
  exit 1
fi

# Resolve the newest cuXXX build tag PyTorch currently publishes, rather than
# hardcoding one -- the latest tag at script-authoring time will eventually
# stop being published (this bit clipmaker with a hardcoded ROCm download URL).
CU_TAG="cu$(curl -fsSL https://download.pytorch.org/whl/torch/ | grep -oE 'cu[0-9]+' | sed 's/^cu//' | sort -n | tail -1)"
if [ -z "$CU_TAG" ]; then
  echo "Could not determine a CUDA build tag from https://download.pytorch.org/whl/torch/" >&2
  exit 1
fi
echo "Using PyTorch CUDA build: $CU_TAG"
"$VENV_DIR/bin/pip" install --force-reinstall --index-url "https://download.pytorch.org/whl/$CU_TAG" torch torchvision

echo
echo "--- 4. Verifying OpenHighlights sees the GPU ---"
(cd "$PROJECT_ROOT" && "$VENV_DIR/bin/python" -m openhighlights.gpu_check)

echo
echo "== Done. If gpu_check reported the GPU as available, OCR will use it =="
echo "   automatically -- no further configuration needed."
