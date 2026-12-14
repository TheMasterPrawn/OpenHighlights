#!/usr/bin/env bash
# Prerequisite setup for GPU-accelerated OCR (EasyOCR on ROCm) in
# OpenHighlights. Ported from clipmaker/scripts/setup_rocm.sh (plan.md §10)
# -- same proven steps, same hardware.
#
# Target hardware confirmed on this machine: AMD Radeon RX 9060 XT
# (Navi 44, RDNA4, gfx1200). ROCm 7.2+ has official RDNA4 support, no
# HSA_OVERRIDE_GFX_VERSION hack needed.
#
# This script needs sudo and must be run interactively (it will prompt for
# your password). Run it from anywhere; it locates the project root itself.
#
# Usage: ./scripts/setup_rocm.sh

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
VENV_DIR="$PROJECT_ROOT/.venv"

if [ "$EUID" -eq 0 ]; then
  echo "Do not run this script with sudo -- it escalates internally only for the" >&2
  echo "specific steps that need root (usermod, apt install). Running the whole" >&2
  echo "script as root leaves files under \$VENV_DIR owned by root, which then" >&2
  echo "breaks 'pip install' when you go back to running as your normal user." >&2
  echo "Re-run as: ./scripts/setup_rocm.sh" >&2
  exit 1
fi

# If invoked as `sudo ./setup_rocm.sh`, $USER is "root" -- use the original
# invoking user (whose render/video group membership actually matters) instead.
TARGET_USER="${SUDO_USER:-$USER}"

echo "== OpenHighlights ROCm GPU setup =="

echo
echo "--- 1. Checking for an AMD GPU ---"
LSPCI_OUT="$(lspci)"
if ! grep -iq "AMD/ATI" <<< "$LSPCI_OUT"; then
  echo "No AMD GPU found via lspci. Aborting." >&2
  exit 1
fi
grep -i "AMD/ATI" <<< "$LSPCI_OUT"

echo
echo "--- 2. Adding $TARGET_USER to render/video groups (needed for GPU compute access) ---"
if grep -qw render <<< "$(groups "$TARGET_USER")"; then
  echo "Already in render group."
else
  sudo usermod -aG render,video "$TARGET_USER"
  echo "Added. You must log out/in (or run 'newgrp render' in new shells) for this to take effect."
fi

echo
echo "--- 3. Installing the ROCm userspace stack ---"
if command -v rocminfo >/dev/null 2>&1; then
  echo "rocminfo already present, skipping amdgpu-install."
else
  AMDGPU_INSTALL_DIR_URL="https://repo.radeon.com/amdgpu-install/latest/ubuntu/noble/"
  DEB_NAME="$(curl -fsSL "$AMDGPU_INSTALL_DIR_URL" | grep -oE 'amdgpu-install_[^"]+\.deb' | head -1)"
  if [ -z "$DEB_NAME" ]; then
    echo "Could not find an amdgpu-install .deb at $AMDGPU_INSTALL_DIR_URL -- check the URL is still valid." >&2
    exit 1
  fi
  TMP_DEB="$(mktemp --suffix=.deb)"
  wget -O "$TMP_DEB" "${AMDGPU_INSTALL_DIR_URL}${DEB_NAME}"
  sudo apt install -y "$TMP_DEB"
  rm -f "$TMP_DEB"
  sudo apt update
  sudo amdgpu-install --usecase=rocm --no-dkms
fi

echo
echo "--- 4. Verifying ROCm sees the card ---"
rocminfo | grep -i gfx || {
  echo "WARNING: rocminfo did not report a gfx arch. Check the ROCm install before continuing." >&2
}

echo
echo "--- 5. Installing ROCm-built PyTorch into the project venv ---"
if [ ! -d "$VENV_DIR" ]; then
  echo "No venv found at $VENV_DIR -- create it first with:"
  echo "  python3 -m venv $VENV_DIR && $VENV_DIR/bin/pip install -r $PROJECT_ROOT/requirements.txt"
  exit 1
fi
"$VENV_DIR/bin/pip" install --force-reinstall --index-url https://download.pytorch.org/whl/rocm7.2 torch torchvision

echo
echo "--- 6. Verifying OpenHighlights sees the GPU ---"
(cd "$PROJECT_ROOT" && "$VENV_DIR/bin/python" -m openhighlights.gpu_check)

echo
echo "== Done. If gpu_check reported the GPU as available, OCR will use it =="
echo "   automatically -- no further configuration needed."
