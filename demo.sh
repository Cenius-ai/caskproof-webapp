#!/usr/bin/env bash
# CaskProof end-to-end demo: calc -> log add -> log list -> table -> CSV export.
# Non-interactive and self-contained. Run with: bash demo.sh
set -euo pipefail
cd "$(dirname "$0")"

PY="${PYTHON:-python3}"
DEMO_DIR=".caskproof-demo"
LOG="$DEMO_DIR/log.jsonl"

rm -rf "$DEMO_DIR"
mkdir -p "$DEMO_DIR"

section() { printf '\n\033[38;2;54;142;87m── %s ──\033[0m\n' "$1"; }

section "1. help — the full command surface"
"$PY" caskproof.py --help

section "2. calc — 750 mL at 62 %ABV down to 40 %ABV"
"$PY" caskproof.py calc --vol 750 --abv 62 --target 40

section "3. calc — target already equal to the source (zero water)"
"$PY" caskproof.py calc --vol 750 --abv 40 --target 40

section "4. log add — three bottling runs"
"$PY" caskproof.py log add --log "$LOG" --product 'Rye Batch 12' --batch 12 \
    --vol 750 --abv 62 --target 40 --note 'barrel 3, charred'
"$PY" caskproof.py log add --log "$LOG" --product 'Single Malt 8yr' --batch 4 \
    --vol 500 --abv 58.5 --target 45.5 --note 'cut with spring water'
"$PY" caskproof.py log add --log "$LOG" --product 'Peated Reserve' --batch B-7 \
    --vol 1000 --abv 63 --target 50 --note 'long finish, brine'

section "5. log list — newest first, both scales side by side"
"$PY" caskproof.py log list --log "$LOG"

section "6. log list --product Rye — filtered"
"$PY" caskproof.py log list --log "$LOG" --product Rye

section "7. table --range 38:42 — the bundled density data"
"$PY" caskproof.py table --range 38:42

section "8. table --abv 40.5 — interpolated between two rows"
"$PY" caskproof.py table --abv 40.5

section "9. log export — RFC-4180 CSV with abv_percent and us_proof"
"$PY" caskproof.py log export --log "$LOG" --out "$DEMO_DIR/proof_log.csv"

section "10. the exported CSV"
cat "$DEMO_DIR/proof_log.csv"

section "11. validation — a bad strength is refused with exit code 2"
"$PY" caskproof.py calc --vol 750 --abv 140 --target 40 || printf 'exit code: %s\n' "$?"

printf '\n\033[38;2;54;142;87m── demo complete ──\033[0m\n'
printf 'Proof log: %s\nCSV: %s\n' "$LOG" "$DEMO_DIR/proof_log.csv"
printf 'Nothing outside %s was touched (no ~/.caskproof writes).\n' "$DEMO_DIR"
