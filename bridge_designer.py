#!/usr/bin/env python3
"""
Bridge Engineering Design Engine v0.4
======================================
Takes extracted bridge parameters and produces a structurally designed,
code-compliant bridge specification with detailed components, reinforcement,
and construction quantities.

Design Codes: AASHTO LRFD Bridge Design Specifications (9th Ed, 2020)
              JTG D60-2015 (Chinese highway bridge code)

Usage:
    python bridge_designer.py bridge_params.json -o detailed_design.json
    python bridge_designer.py bridge_params.json --design-code CHN --live-load CL1

This is a backward-compatible wrapper around the modular bridge_designer/ package.
"""

import json
import sys
from pathlib import Path

# Import from the new modular package
from bridge_designer import design_bridge, main as package_main


def main():
    """Thin wrapper — delegates to the package entry point."""
    # The package's __init__.py has an argparse-based main()
    # For backward compatibility, just run it
    package_main()


if __name__ == "__main__":
    main()
