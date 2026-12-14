#!/usr/bin/env bash
# Vendor-detecting setup entry point (plan.md §10).
#
# Detects the installed GPU via lspci and dispatches to the matching
# setup script. Run this instead of picking setup_rocm.sh/setup_cuda.sh
# yourself.
#
# Usage: ./scripts/setup.sh

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

LSPCI_OUT="$(lspci)"
HAS_AMD=false
HAS_NVIDIA=false
grep -iq "AMD/ATI" <<< "$LSPCI_OUT" && HAS_AMD=true
grep -iq "NVIDIA" <<< "$LSPCI_OUT" && HAS_NVIDIA=true

if [ "$HAS_AMD" = true ] && [ "$HAS_NVIDIA" = true ]; then
  echo "Both an AMD and an NVIDIA GPU were detected. Run the setup script for" >&2
  echo "whichever one you want OCR acceleration on explicitly:" >&2
  echo "  ./scripts/setup_rocm.sh   (AMD)" >&2
  echo "  ./scripts/setup_cuda.sh   (NVIDIA)" >&2
  exit 1
elif [ "$HAS_AMD" = true ]; then
  echo "AMD GPU detected -- running the ROCm setup path."
  exec "$SCRIPT_DIR/setup_rocm.sh"
elif [ "$HAS_NVIDIA" = true ]; then
  echo "NVIDIA GPU detected -- running the CUDA setup path."
  exec "$SCRIPT_DIR/setup_cuda.sh"
else
  echo "No AMD or NVIDIA GPU found via lspci." >&2
  echo "OpenHighlights can still run OCR on CPU -- just install requirements.txt" >&2
  echo "into a venv directly; no GPU setup script is needed:" >&2
  echo "  python3 -m venv .venv && .venv/bin/pip install -r requirements.txt" >&2
  exit 1
fi
