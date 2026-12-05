#!/usr/bin/env bash
# CaskProof setup. Installs nothing (standard library only), verifies the
# interpreter and the bundled table, then EXITS. Start the tool with
# `python3 caskproof.py ...` — this script never runs a long-lived process.
set -euo pipefail
cd "$(dirname "$0")"

PY="${PYTHON:-python3}"

if ! command -v "$PY" >/dev/null 2>&1; then
    echo "error: $PY was not found on PATH. CaskProof needs Python 3.9 or newer." >&2
    exit 1
fi

if ! "$PY" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)'; then
    echo "error: $("$PY" -V 2>&1) is too old — CaskProof needs Python 3.9 or newer." >&2
    exit 1
fi

# No third-party dependencies: requirements.txt declares none, so there is
# nothing to install and no package manager to call.

# Byte-compile and import: a broken file must fail here, not at first use.
"$PY" -m py_compile caskproof.py
"$PY" - <<'CHECK'
import caskproof

assert len(caskproof.DENSITY_ROWS) == 96, "bundled density table is incomplete"
assert abs(caskproof.density_at(40) - 0.948) <= 0.005, "density lookup is off"
assert caskproof.proof(40) == 80.0, "US proof helper is wrong"
print("CaskProof %s verified: 96-row density table at 20 °C, %s" % (
    caskproof.VERSION,
    "proof = 2 x ABV",
))
CHECK

echo "Setup complete. Try: python3 caskproof.py --help"
echo "Demo:            bash demo.sh"
