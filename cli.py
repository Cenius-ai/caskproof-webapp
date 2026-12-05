#!/usr/bin/env python3
"""Alias entry point: `python3 cli.py ...` behaves exactly like `python3 caskproof.py ...`.

The tool itself is caskproof.py (one file, standard library only). This shim
exists so plain `cli.py` discovery finds the same command surface.
"""

import sys

import caskproof

if __name__ == "__main__":
    sys.exit(caskproof.main())
