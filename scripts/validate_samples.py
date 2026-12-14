"""Detection accuracy check against labelled test fixtures (plan.md §9).

Pattern ported from clipmaker/scripts/validate_samples.py: run detection
against labelled screenshots/recordings in tests/, report recall and false
positives against spec.md §15's acceptance targets (>=95% recall, <1 false
trigger/hour).

Status: not yet implemented -- depends on detector.detect_in_frame (plan.md
Phase 1 step 6) and labelled fixtures under tests/screenshots and
tests/recordings, neither of which exist yet.

Usage (once implemented): python scripts/validate_samples.py --device cpu
"""
from __future__ import annotations

import argparse
import sys


def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Validate detection against labelled test fixtures.")
    p.add_argument("--device", choices=["auto", "gpu", "cpu"], default="auto", help="OCR inference device")
    p.add_argument("--verbose", action="store_true", help="Print every matched/missed sample")
    return p


def main(argv: list[str] | None = None) -> int:
    build_arg_parser().parse_args(argv)
    print(
        "validate_samples.py is not yet implemented -- see plan.md §9. "
        "It needs detector.detect_in_frame and labelled fixtures under tests/ first.",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
