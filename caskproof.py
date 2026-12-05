#!/usr/bin/env python3
"""CaskProof — dilution water calculator and bottling proof log.

Standard library only, one file. Every number is reported on both scales:
%ABV and US proof (2 x ABV).

  caskproof.py calc --vol 750 --abv 62 --target 40
  caskproof.py log add --product 'Rye Batch 12' --batch 12 --vol 750 --abv 62 --target 40
  caskproof.py log list
  caskproof.py log export --out proof_log.csv
  caskproof.py table --range 38:42

Exit codes: 0 success, 1 I/O failure, 2 usage/validation error.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path

TOOL = "CaskProof"
VERSION = "1.0.0"
PROG = "caskproof.py"

US_PROOF_FACTOR = 2.0
DENSITY_TEMPERATURE = "20 °C"
DENSITY_STEP_PERCENT = 1
MAX_TABLE_ABV = 95
MAX_VOLUME_ML = 10_000_000.0
MAX_ABV_PERCENT = 95.0
DEFAULT_LOG_PATH = Path("~/.caskproof/log.jsonl")
DEFAULT_EXPORT_NAME = "caskproof_proof_log.csv"
PROOF_LEGEND = "US proof = 2 × %ABV"
RULE = "─" * 72
ROW_LABEL_WIDTH = 16

# Bundled ethanol–water density table: (ABV % v/v at 20 °C, density g/mL).
# 0–95 %ABV in 1-point steps, no external data file, no network.
DENSITY_ROWS: tuple = (
    (0, 0.99823), (1, 0.99683), (2, 0.99542), (3, 0.99401),
    (4, 0.99260), (5, 0.99118), (6, 0.98976), (7, 0.98849),
    (8, 0.98728), (9, 0.98607), (10, 0.98485), (11, 0.98363),
    (12, 0.98241), (13, 0.98125), (14, 0.98015), (15, 0.97905),
    (16, 0.97795), (17, 0.97684), (18, 0.97573), (19, 0.97464),
    (20, 0.97356), (21, 0.97248), (22, 0.97140), (23, 0.97032),
    (24, 0.96923), (25, 0.96806), (26, 0.96680), (27, 0.96553),
    (28, 0.96426), (29, 0.96298), (30, 0.96171), (31, 0.96044),
    (32, 0.95919), (33, 0.95793), (34, 0.95667), (35, 0.95541),
    (36, 0.95414), (37, 0.95265), (38, 0.95109), (39, 0.94952),
    (40, 0.94795), (41, 0.94637), (42, 0.94476), (43, 0.94300),
    (44, 0.94123), (45, 0.93946), (46, 0.93767), (47, 0.93588),
    (48, 0.93400), (49, 0.93205), (50, 0.93009), (51, 0.92812),
    (52, 0.92614), (53, 0.92413), (54, 0.92205), (55, 0.91995),
    (56, 0.91784), (57, 0.91573), (58, 0.91356), (59, 0.91109),
    (60, 0.90860), (61, 0.90609), (62, 0.90357), (63, 0.90112),
    (64, 0.89903), (65, 0.89693), (66, 0.89482), (67, 0.89270),
    (68, 0.89049), (69, 0.88803), (70, 0.88555), (71, 0.88306),
    (72, 0.88055), (73, 0.87799), (74, 0.87540), (75, 0.87279),
    (76, 0.87016), (77, 0.86750), (78, 0.86460), (79, 0.86168),
    (80, 0.85873), (81, 0.85575), (82, 0.85299), (83, 0.85027),
    (84, 0.84754), (85, 0.84478), (86, 0.84185), (87, 0.83876),
    (88, 0.83563), (89, 0.83248), (90, 0.82920), (91, 0.82581),
    (92, 0.82237), (93, 0.81890), (94, 0.81516), (95, 0.81130),
)

DENSITY_BY_ABV: dict = dict(DENSITY_ROWS)

ACCENT_RGB = (0x36, 0x8E, 0x57)

CSV_HEADER = (
    "seq", "created_at", "product", "batch", "abv_percent", "us_proof",
    "source_abv_percent", "source_us_proof", "volume_ml", "water_added_ml",
    "final_volume_ml", "density_g_ml", "note",
)


class UsageError(Exception):
    """A flag was missing, unparseable or out of range (exit code 2)."""


class MissingFlags(UsageError):
    """Required flags are absent — print the synopsis and a worked example."""

    def __init__(self, message: str, usage: str, example: str) -> None:
        super().__init__(message)
        self.usage = usage
        self.example = example


class IOFailure(Exception):
    """Reading or writing the log or the CSV failed (exit code 1)."""


# Formatting helpers — one source of truth for both scales


def proof(abv_percent: float) -> float:
    """US proof is exactly twice the %ABV."""
    return US_PROOF_FACTOR * abv_percent


def fmt_strength(abv_percent: float) -> str:
    """`62.00 %ABV / 124.0 proof` — the only place a strength is rendered."""
    return f"{abv_percent:.2f} %ABV / {proof(abv_percent):.1f} proof"


def fmt_ml(value: float) -> str:
    return f"{value:.1f} mL"


def fmt_g(value: float) -> str:
    return f"{value:.1f} g"


def fmt_density(value: float) -> str:
    return f"{value:.4f} g/mL"


def kv(label: str, value: str) -> str:
    return f"{label:<{ROW_LABEL_WIDTH}}: {value}"


def fit(text: str, width: int) -> str:
    """Truncate a free-text cell so rows keep their aligned columns."""
    if len(text) <= width:
        return text
    return text[: width - 1] + "…"


def accent(text: str, enabled: bool) -> str:
    if not enabled:
        return text
    red, green, blue = ACCENT_RGB
    return f"\033[38;2;{red};{green};{blue}m{text}\033[0m"


def color_enabled(mode: str, stream) -> bool:
    if mode == "always":
        return True
    if mode == "never":
        return False
    if os.environ.get("NO_COLOR"):
        return False
    return bool(getattr(stream, "isatty", lambda: False)())


# Bundled density table


def density_at(abv_percent: float) -> float:
    """Density in g/mL at 20 °C, linearly interpolated between table rows."""
    if abv_percent < 0 or abv_percent > MAX_TABLE_ABV:
        raise ValueError(f"ABV {abv_percent} is outside the bundled table (0–95)")
    low = int(abv_percent)
    high = min(low + 1, MAX_TABLE_ABV)
    density_low = DENSITY_BY_ABV[low]
    if high == low:
        return density_low
    density_high = DENSITY_BY_ABV[high]
    return density_low + (density_high - density_low) * (abv_percent - low)


def table_slice(start_abv: int, end_abv: int) -> list:
    return [row for row in DENSITY_ROWS if start_abv <= row[0] <= end_abv]


def bracket_rows(abv_percent: float) -> tuple:
    """The one or two table rows that bracket a (possibly fractional) ABV."""
    low = int(abv_percent)
    return (low, min(low + 1, MAX_TABLE_ABV))


# Dilution arithmetic


@dataclass(frozen=True)
class DilutionResult:
    volume_ml: float
    source_abv_percent: float
    source_us_proof: float
    target_abv_percent: float
    target_us_proof: float
    water_to_add_ml: float
    water_to_add_g: float
    final_volume_ml: float
    spirit_density_g_ml: float
    water_density_g_ml: float


def compute_dilution(volume_ml: float, source_abv: float, target_abv: float) -> DilutionResult:
    """Volume balance: V_water = V0 x (ABV0 / ABV1 - 1)."""
    water_ml = volume_ml * ((source_abv / target_abv) - 1.0)
    if abs(water_ml) < 1e-9:
        water_ml = 0.0
    water_density = density_at(0.0)
    return DilutionResult(
        volume_ml=volume_ml,
        source_abv_percent=source_abv,
        source_us_proof=proof(source_abv),
        target_abv_percent=target_abv,
        target_us_proof=proof(target_abv),
        water_to_add_ml=water_ml,
        water_to_add_g=water_ml * water_density,
        final_volume_ml=volume_ml + water_ml,
        spirit_density_g_ml=density_at(source_abv),
        water_density_g_ml=water_density,
    )


# The one validation gate — every command parses its numbers through here


def as_number(raw: str) -> float | None:
    """Parse a decimal number, rejecting blanks, commas and non-finite values."""
    text = raw.strip()
    if not text or "," in text:
        return None
    try:
        value = float(text)
    except ValueError:
        return None
    if value != value or value in (float("inf"), float("-inf")):
        return None
    return value


def validate_calc_inputs(
    volume_raw: str, abv_raw: str, target_raw: str
) -> tuple[float, float, float]:
    volume = as_number(volume_raw)
    if volume is None or volume <= 0 or volume > MAX_VOLUME_ML:
        raise UsageError(
            f"--vol must be a number between 1 and {int(MAX_VOLUME_ML)} (got '{volume_raw}')"
        )
    abv = as_number(abv_raw)
    if abv is None or abv <= 0 or abv > MAX_ABV_PERCENT:
        raise UsageError(f"--abv must be > 0 and ≤ {int(MAX_ABV_PERCENT)} (got {abv_raw})")
    target = as_number(target_raw)
    if target is None or target <= 0 or target > MAX_ABV_PERCENT:
        raise UsageError(f"--target must be > 0 and ≤ {int(MAX_ABV_PERCENT)} (got {target_raw})")
    if target > abv:
        raise UsageError(
            f"--target {target:.2f} %ABV is above the source {abv:.2f} %ABV — "
            "water cannot raise proof"
        )
    return volume, abv, target


def validate_product(raw: str | None) -> str:
    product = (raw or "").strip()
    if not product:
        raise UsageError("--product must not be empty (e.g. --product 'Rye Batch 12')")
    return product


def validate_since(raw: str | None) -> date | None:
    if raw is None:
        return None
    try:
        return date.fromisoformat(raw.strip())
    except ValueError:
        raise UsageError(f"--since must be a date in YYYY-MM-DD format (got '{raw}')") from None


def validate_table_abv(raw: str, flag: str) -> float:
    value = as_number(raw)
    if value is None or value < 0 or value > MAX_TABLE_ABV:
        raise UsageError(f"{flag} must be a number between 0 and {MAX_TABLE_ABV} (got '{raw}')")
    return value


def parse_range(raw: str) -> tuple[int, int]:
    parts = raw.strip().split(":")
    shape = (
        f"--range must be START:END in whole %ABV points between 0 and {MAX_TABLE_ABV} "
        f"(got '{raw}')"
    )
    if len(parts) != 2:
        raise UsageError(shape)
    start_raw, end_raw = (part.strip() for part in parts)
    if not start_raw.isdigit() or not end_raw.isdigit():
        raise UsageError(shape)
    start, end = int(start_raw), int(end_raw)
    if start > end:
        raise UsageError(f"--range start {start} is above its end {end} (got '{raw}')")
    return start, end


# Proof log storage (append-only JSON Lines)


@dataclass(frozen=True)
class LogEntry:
    seq: int
    created_at: str
    product: str
    batch: str
    abv_percent: float
    us_proof: float
    source_abv_percent: float
    source_us_proof: float
    volume_ml: float
    water_added_ml: float
    final_volume_ml: float
    density_g_ml: float
    note: str

    def as_record(self) -> dict:
        return {
            "seq": self.seq,
            "created_at": self.created_at,
            "product": self.product,
            "batch": self.batch,
            "abv_percent": round(self.abv_percent, 4),
            "us_proof": round(self.us_proof, 4),
            "source_abv_percent": round(self.source_abv_percent, 4),
            "source_us_proof": round(self.source_us_proof, 4),
            "volume_ml": round(self.volume_ml, 4),
            "water_added_ml": round(self.water_added_ml, 4),
            "final_volume_ml": round(self.final_volume_ml, 4),
            "density_g_ml": round(self.density_g_ml, 5),
            "note": self.note,
        }

    @classmethod
    def from_record(cls, record, path: Path, lineno: int) -> "LogEntry":
        if not isinstance(record, dict):
            raise IOFailure(f"{path}: line {lineno} is not a JSON object")
        try:
            return cls(
                seq=int(record["seq"]),
                created_at=str(record["created_at"]),
                product=str(record.get("product", "")),
                batch=str(record.get("batch", "")),
                abv_percent=float(record["abv_percent"]),
                us_proof=float(record["us_proof"]),
                source_abv_percent=float(record.get("source_abv_percent", record["abv_percent"])),
                source_us_proof=float(record.get("source_us_proof", record["us_proof"])),
                volume_ml=float(record["volume_ml"]),
                water_added_ml=float(record.get("water_added_ml", 0.0)),
                final_volume_ml=float(record.get("final_volume_ml", record["volume_ml"])),
                density_g_ml=float(record.get("density_g_ml", 0.0)),
                note=str(record.get("note", "")),
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise IOFailure(f"{path}: line {lineno} has a missing or bad field ({exc})") from exc


def resolve_log_path(raw: str | None) -> Path:
    if raw:
        return Path(raw).expanduser()
    return DEFAULT_LOG_PATH.expanduser()


def read_entries(path: Path) -> list:
    try:
        raw = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return []
    except OSError as exc:
        raise IOFailure(f"could not read {path}: {exc.strerror or exc}") from exc
    entries = []
    for lineno, line in enumerate(raw.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError as exc:
            raise IOFailure(f"{path}: line {lineno} is not valid JSON ({exc.msg})") from exc
        entries.append(LogEntry.from_record(record, path, lineno))
    entries.sort(key=lambda entry: entry.seq)
    return entries


def append_entry(path: Path, entry: LogEntry) -> None:
    payload = json.dumps(entry.as_record(), ensure_ascii=False) + "\n"
    try:
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        # 0o600 on create: the proof log is the operator's private record.
        handle = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        with os.fdopen(handle, "a", encoding="utf-8") as stream:
            stream.write(payload)
    except OSError as exc:
        raise IOFailure(f"could not write {path}: {exc.strerror or exc}") from exc


def next_seq(entries: list) -> int:
    return max((entry.seq for entry in entries), default=0) + 1


def entry_date(entry: LogEntry) -> date:
    try:
        return date.fromisoformat(entry.created_at)
    except ValueError:
        raise IOFailure(
            f"log entry #{entry.seq} has a bad date '{entry.created_at}' (expected YYYY-MM-DD)"
        ) from None


def filter_entries(entries: list, product: str | None, since: date | None) -> list:
    selected = entries
    if product:
        needle = product.strip().lower()
        selected = [entry for entry in selected if needle in entry.product.lower()]
    if since is not None:
        selected = [entry for entry in selected if entry_date(entry) >= since]
    return selected


def absolute(path: Path) -> Path:
    try:
        return path.resolve()
    except OSError:
        return path.absolute()


# Rendering


def render_calc(result: DilutionResult, colored: bool = False) -> str:
    lines = [
        accent(f"{TOOL} · dilution report", colored),
        RULE,
        kv("Source volume", fmt_ml(result.volume_ml)),
        kv("Source strength", fmt_strength(result.source_abv_percent)),
        kv("Target strength", fmt_strength(result.target_abv_percent)),
        kv(
            "Water to add",
            f"{fmt_ml(result.water_to_add_ml)}  "
            f"({fmt_g(result.water_to_add_g)} at {DENSITY_TEMPERATURE})",
        ),
        kv("Final volume", fmt_ml(result.final_volume_ml)),
        kv(
            "Spirit density",
            f"{fmt_density(result.spirit_density_g_ml)} at {DENSITY_TEMPERATURE} "
            f"(table: {DENSITY_STEP_PERCENT}-point steps, {len(DENSITY_ROWS)} rows)",
        ),
        kv("Water density", f"{fmt_density(result.water_density_g_ml)} at {DENSITY_TEMPERATURE}"),
        kv("Volume balance", "V_water = V0 × (ABV0 / ABV1 − 1)"),
        kv(
            "Arithmetic",
            f"{result.volume_ml:.1f} × ({result.source_abv_percent:.2f} / "
            f"{result.target_abv_percent:.2f} − 1) = {fmt_ml(result.water_to_add_ml)}",
        ),
    ]
    if result.water_to_add_ml == 0.0:
        lines.append(kv("Note", "target equals the source strength — no water to add"))
    lines.extend([RULE, PROOF_LEGEND])
    return "\n".join(lines)


def calc_record(result: DilutionResult) -> dict:
    return {
        "volume_ml": round(result.volume_ml, 3),
        "source_abv_percent": round(result.source_abv_percent, 3),
        "source_us_proof": round(result.source_us_proof, 3),
        "target_abv_percent": round(result.target_abv_percent, 3),
        "target_us_proof": round(result.target_us_proof, 3),
        "water_to_add_ml": round(result.water_to_add_ml, 3),
        "water_to_add_g": round(result.water_to_add_g, 3),
        "final_volume_ml": round(result.final_volume_ml, 3),
        "spirit_density_g_ml": result.spirit_density_g_ml,
        "water_density_g_ml": result.water_density_g_ml,
        "density_temperature": DENSITY_TEMPERATURE,
    }


def render_confirmation(entry: LogEntry, path: Path, colored: bool = False) -> str:
    batch = f" (batch {entry.batch})" if entry.batch else ""
    water_g = entry.water_added_ml * density_at(0.0)
    lines = [
        accent(f"{TOOL} · entry logged", colored),
        RULE,
        f"Logged #{entry.seq} — {entry.product}{batch}",
        kv("Entry date", entry.created_at),
        kv("Source", fmt_strength(entry.source_abv_percent)),
        kv("Target", fmt_strength(entry.abv_percent)),
        kv("Water added", f"{fmt_ml(entry.water_added_ml)} water ({fmt_g(water_g)} at {DENSITY_TEMPERATURE})"),
        kv("Final volume", fmt_ml(entry.final_volume_ml)),
        kv("Spirit density", f"{fmt_density(entry.density_g_ml)} at {DENSITY_TEMPERATURE}"),
        kv("Log file", str(absolute(path))),
    ]
    lines.extend([RULE, PROOF_LEGEND])
    return "\n".join(lines)


def render_log_list(entries: list, colored: bool = False) -> str:
    lines = [
        accent(
            f"{TOOL} · proof log — {len(entries)} {'entry' if len(entries) == 1 else 'entries'} "
            "(newest first)",
            colored,
        ),
        RULE,
        f"{'#':>3}  {'date':<10}  {'product':<18}  {'batch':<7}  {'ABV / proof':<25}  {'water':>9}",
    ]
    for entry in sorted(entries, key=lambda item: item.seq, reverse=True):
        lines.append(
            f"{entry.seq:>3}  {entry.created_at:<10}  {fit(entry.product, 18):<18}  "
            f"{fit(entry.batch or '—', 7):<7}  {fmt_strength(entry.abv_percent):<25}  "
            f"{fmt_ml(entry.water_added_ml):>9}"
        )
        if entry.note:
            lines.append(f"     note: {entry.note}")
    lines.extend([RULE, PROOF_LEGEND])
    return "\n".join(lines)


def render_table(rows: list, abv_query: float | None, colored: bool = False) -> str:
    lines = [
        accent(f"{TOOL} · density table", colored),
        RULE,
        f"{len(DENSITY_ROWS)} rows · {DENSITY_TEMPERATURE} · "
        f"{DENSITY_STEP_PERCENT}-point ABV steps",
        "",
        f"{'ABV %':>5}  {'density g/mL':>12}",
    ]
    for abv, density in rows:
        lines.append(f"{abv:>5}  {density:>12.5f}")
    if abv_query is not None:
        lines.append("")
        lines.append(f"interpolated at {abv_query:.2f} %ABV: {density_at(abv_query):.5f} g/mL")
    lines.extend(["", PROOF_LEGEND])
    return "\n".join(lines)


EMPTY_LOG_HINT = (
    "No entries yet — add one with: "
    "caskproof.py log add --product ... --abv 62 --target 40 --vol 750"
)
EMPTY_LOG_EXAMPLE = (
    "Example: caskproof.py log add --product 'Rye Batch 12' --batch 12 "
    "--vol 750 --abv 62 --target 40 --note 'barrel 3'"
)


def render_empty_log(entries: list, product: str | None, since: str | None) -> str:
    """Empty log and no-match-filters are different states with different fixes."""
    if not entries:
        return f"{EMPTY_LOG_HINT}\n{EMPTY_LOG_EXAMPLE}"
    filters = []
    if product:
        filters.append(f"--product '{product}'")
    if since:
        filters.append(f"--since {since}")
    scope = " and ".join(filters) if filters else "those filters"
    return (
        f"No entries match {scope} — the log holds {len(entries)} "
        f"{'entry' if len(entries) == 1 else 'entries'}\n"
        f"Run `caskproof.py log list` to see all of them."
    )


# CSV export

FORMULA_PREFIXES = ("=", "+", "@", "\t", "\r")


def csv_safe(value: str) -> str:
    """Stop a spreadsheet from evaluating free text as a formula."""
    if value and value[0] in FORMULA_PREFIXES:
        return "'" + value
    return value


def entry_csv_row(entry: LogEntry) -> tuple:
    return (
        str(entry.seq),
        entry.created_at,
        csv_safe(entry.product),
        csv_safe(entry.batch),
        f"{entry.abv_percent:.2f}",
        f"{entry.us_proof:.1f}",
        f"{entry.source_abv_percent:.2f}",
        f"{entry.source_us_proof:.1f}",
        f"{entry.volume_ml:.1f}",
        f"{entry.water_added_ml:.1f}",
        f"{entry.final_volume_ml:.1f}",
        f"{entry.density_g_ml:.5f}",
        csv_safe(entry.note),
    )


def write_csv(path: Path, entries: list) -> None:
    try:
        with open(path, "w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream, quoting=csv.QUOTE_MINIMAL, lineterminator="\r\n")
            writer.writerow(CSV_HEADER)
            for entry in entries:
                writer.writerow(entry_csv_row(entry))
    except OSError as exc:
        raise IOFailure(f"could not write {path}: {exc.strerror or exc}") from exc


# Commands


def cmd_calc(args) -> int:
    if args.vol is None or args.abv is None or args.target is None:
        missing = [
            flag
            for flag, value in (("--vol", args.vol), ("--abv", args.abv), ("--target", args.target))
            if value is None
        ]
        raise MissingFlags(
            "calc needs " + ", ".join(missing),
            usage="usage: caskproof.py calc --vol <mL> --abv <pct> --target <pct>",
            example="Example: caskproof.py calc --vol 750 --abv 62 --target 40",
        )
    volume, abv, target = validate_calc_inputs(args.vol, args.abv, args.target)
    result = compute_dilution(volume, abv, target)
    if args.json:
        print(json.dumps(calc_record(result), indent=2))
    else:
        print(render_calc(result, color_enabled(args.color, sys.stdout)))
    return 0


def cmd_log_add(args) -> int:
    missing = [
        flag
        for flag, value in (
            ("--product", args.product),
            ("--vol", args.vol),
            ("--abv", args.abv),
            ("--target", args.target),
        )
        if value is None
    ]
    if missing:
        raise MissingFlags(
            "log add needs " + ", ".join(missing),
            usage=(
                "usage: caskproof.py log add --product <name> --vol <mL> --abv <pct> "
                "--target <pct> [--batch <id>] [--note <text>]"
            ),
            example=EMPTY_LOG_EXAMPLE,
        )
    product = validate_product(args.product)
    volume, abv, target = validate_calc_inputs(args.vol, args.abv, args.target)
    result = compute_dilution(volume, abv, target)

    path = resolve_log_path(args.log)
    entries = read_entries(path)
    entry = LogEntry(
        seq=next_seq(entries),
        created_at=date.today().isoformat(),
        product=product,
        batch=(args.batch or "").strip(),
        abv_percent=result.target_abv_percent,
        us_proof=result.target_us_proof,
        source_abv_percent=result.source_abv_percent,
        source_us_proof=result.source_us_proof,
        volume_ml=result.volume_ml,
        water_added_ml=result.water_to_add_ml,
        final_volume_ml=result.final_volume_ml,
        density_g_ml=result.spirit_density_g_ml,
        note=(args.note or "").strip(),
    )
    append_entry(path, entry)
    if args.json:
        record = entry.as_record()
        record["log_path"] = str(absolute(path))
        print(json.dumps(record, indent=2))
    else:
        print(render_confirmation(entry, path, color_enabled(args.color, sys.stdout)))
    return 0


def cmd_log_list(args) -> int:
    since = validate_since(args.since)
    path = resolve_log_path(args.log)
    entries = read_entries(path)
    selected = filter_entries(entries, args.product, since)
    if not selected:
        print(render_empty_log(entries, args.product, args.since))
        return 0
    if args.json:
        newest_first = sorted(selected, key=lambda entry: entry.seq, reverse=True)
        print(json.dumps([entry.as_record() for entry in newest_first], indent=2))
    else:
        print(render_log_list(selected, color_enabled(args.color, sys.stdout)))
    return 0


def cmd_log_export(args) -> int:
    since = validate_since(args.since)
    path = resolve_log_path(args.log)
    entries = read_entries(path)
    if not entries:
        print(
            "No entries to export — add one with: "
            "caskproof.py log add --product ... --abv 62 --target 40 --vol 750"
        )
        print(EMPTY_LOG_EXAMPLE)
        return 0
    selected = filter_entries(entries, args.product, since)
    if not selected:
        print(
            f"No entries match those filters — the log holds {len(entries)} entries, "
            "nothing written."
        )
        return 0
    out = Path(args.out).expanduser() if args.out else Path(DEFAULT_EXPORT_NAME)
    write_csv(out, selected)
    rows = f"{len(selected)} {'row' if len(selected) == 1 else 'rows'} written"
    print(f"Wrote {absolute(out)} — {rows}")
    print(PROOF_LEGEND)
    return 0


def cmd_table(args) -> int:
    abv_query = None
    if args.abv is not None and args.range is not None:
        raise UsageError("use either --abv or --range, not both")
    if args.abv is not None:
        abv_query = validate_table_abv(args.abv, "--abv")
        low, high = bracket_rows(abv_query)
        rows = table_slice(low, high)
    elif args.range is not None:
        start, end = parse_range(args.range)
        rows = table_slice(max(start, 0), min(end, MAX_TABLE_ABV))
        if not rows:
            raise UsageError("no table rows in that range — valid ABV is 0–95")
    else:
        rows = list(DENSITY_ROWS)
    if args.json:
        print(
            json.dumps(
                {
                    "density_temperature": DENSITY_TEMPERATURE,
                    "step_percent": DENSITY_STEP_PERCENT,
                    "row_count": len(DENSITY_ROWS),
                    "rows": [
                        {"abv_percent": abv, "density_g_ml": density} for abv, density in rows
                    ],
                    "interpolated": (
                        None
                        if abv_query is None
                        else {"abv_percent": abv_query, "density_g_ml": density_at(abv_query)}
                    ),
                },
                indent=2,
            )
        )
    else:
        print(render_table(rows, abv_query, color_enabled(args.color, sys.stdout)))
    return 0


def cmd_log_usage(args) -> int:
    raise MissingFlags(
        "log needs a subcommand",
        usage=(
            "usage: caskproof.py log {add,list,export} ...\n"
            "  log add     append a bottling proof entry\n"
            "  log list    print entries newest first\n"
            "  log export  write the entries to a CSV"
        ),
        example=(
            "Example: caskproof.py log add --product 'Rye Batch 12' --batch 12 "
            "--vol 750 --abv 62 --target 40"
        ),
    )


# Command surface

HELP_EPILOG = """\
exit codes:
  0  success
  1  I/O failure (unwritable log or CSV destination)
  2  usage or validation error

examples:
  caskproof.py calc --vol 750 --abv 62 --target 40
  caskproof.py log add --product 'Rye Batch 12' --batch 12 --vol 750 --abv 62 --target 40
  caskproof.py log list --product Rye
  caskproof.py log export --out proof_log.csv
  caskproof.py table --range 38:42

US proof = 2 × %ABV. Density figures come from the bundled ethanol–water
table at 20 °C in 1-point ABV steps; non-integer ABV is linearly interpolated.
"""


RAW = argparse.RawDescriptionHelpFormatter

CALC_EPILOG = (
    "example:\n  caskproof.py calc --vol 750 --abv 62 --target 40\n\nUS proof = 2 × %ABV"
)
LIST_EPILOG = (
    "examples:\n  caskproof.py log list\n"
    "  caskproof.py log list --product Rye --since 2025-01-01"
)
EXPORT_EPILOG = (
    "examples:\n  caskproof.py log export\n"
    "  caskproof.py log export --out proof_log.csv --since 2025-01-01"
)
TABLE_EPILOG = "examples:\n  caskproof.py table --abv 40\n  caskproof.py table --range 38:42"


def add_color_option(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--color",
        choices=("auto", "always", "never"),
        default=argparse.SUPPRESS,
        help="accent colour on a TTY (default: auto; NO_COLOR is honoured)",
    )


def add_log_option(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--log", metavar="PATH", default=None, help="proof log path (default: ~/.caskproof/log.jsonl)"
    )


def add_filter_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--product", metavar="TEXT", help="only rows whose product contains TEXT")
    parser.add_argument("--since", metavar="YYYY-MM-DD", help="only rows dated on or after DATE")


def add_dilution_options(parser: argparse.ArgumentParser, target_help: str) -> None:
    parser.add_argument("--vol", metavar="ML", help="starting volume in mL (1–10000000)")
    parser.add_argument("--abv", metavar="PCT", help="starting strength in %%ABV (0 < abv ≤ 95)")
    parser.add_argument("--target", metavar="PCT", help=target_help)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=PROG,
        description=(
            f"{TOOL} — dilution water calculator and bottling proof log. Every strength "
            "is reported as both %ABV and US proof (2 × ABV)."
        ),
        epilog=HELP_EPILOG,
        formatter_class=RAW,
    )
    parser.add_argument("--version", action="version", version=f"{TOOL} {VERSION}")
    parser.add_argument(
        "--color",
        choices=("auto", "always", "never"),
        default="auto",
        help="accent colour on a TTY (default: auto; NO_COLOR is honoured)",
    )
    sub = parser.add_subparsers(dest="command", metavar="COMMAND", title="commands")

    calc = sub.add_parser(
        "calc",
        help="water to add for a target strength",
        description=(
            "Compute the water to add, the final volume and the spirit density used for a "
            "source volume and strength. Density comes from the bundled table at 20 °C."
        ),
        epilog=CALC_EPILOG,
        formatter_class=RAW,
    )
    add_color_option(calc)
    add_dilution_options(calc, "target strength in %%ABV (0 < target ≤ --abv)")
    calc.add_argument("--json", action="store_true", help="emit the result as JSON")
    calc.set_defaults(handler=cmd_calc)

    log = sub.add_parser(
        "log",
        help="append, list or export bottling proof entries",
        description="Append-only proof log (JSON Lines) plus RFC-4180 CSV export.",
        epilog=EMPTY_LOG_EXAMPLE,
        formatter_class=RAW,
    )
    log.set_defaults(handler=cmd_log_usage)
    log_sub = log.add_subparsers(dest="log_command", metavar="SUBCOMMAND", title="subcommands")

    log_add = log_sub.add_parser(
        "add",
        help="append a bottling proof entry",
        description="Append one dated proof entry, deriving the water added from the calculator.",
        epilog=f"example:\n  {EMPTY_LOG_EXAMPLE}\n\nUS proof = 2 × %ABV",
        formatter_class=RAW,
    )
    add_color_option(log_add)
    add_log_option(log_add)
    log_add.add_argument("--product", metavar="NAME", help="product name, e.g. 'Rye Batch 12'")
    log_add.add_argument("--batch", metavar="ID", help="batch identifier, e.g. 12")
    add_dilution_options(log_add, "bottling strength in %%ABV (0 < target ≤ --abv)")
    log_add.add_argument("--note", metavar="TEXT", help="free-text note (commas and quotes are safe)")
    log_add.add_argument("--json", action="store_true", help="emit the entry as JSON")
    log_add.set_defaults(handler=cmd_log_add)

    log_list = log_sub.add_parser(
        "list",
        help="print entries newest first",
        description="Print one aligned row per entry, newest first, with optional filters.",
        epilog=LIST_EPILOG,
        formatter_class=RAW,
    )
    add_color_option(log_list)
    add_log_option(log_list)
    add_filter_options(log_list)
    log_list.add_argument("--json", action="store_true", help="emit the entries as JSON")
    log_list.set_defaults(handler=cmd_log_list)

    log_export = log_sub.add_parser(
        "export",
        help="write the entries to an RFC-4180 CSV",
        description="Write the proof log to CSV with separate abv_percent and us_proof columns.",
        epilog=EXPORT_EPILOG,
        formatter_class=RAW,
    )
    add_log_option(log_export)
    add_filter_options(log_export)
    log_export.add_argument("--out", metavar="PATH", help=f"output file (default: ./{DEFAULT_EXPORT_NAME})")
    log_export.set_defaults(handler=cmd_log_export)

    table = sub.add_parser(
        "table",
        help="browse the bundled density table",
        description=(
            f"Print the bundled ethanol–water density table ({len(DENSITY_ROWS)} rows, "
            f"{DENSITY_TEMPERATURE}, {DENSITY_STEP_PERCENT}-point ABV steps)."
        ),
        epilog=TABLE_EPILOG,
        formatter_class=RAW,
    )
    add_color_option(table)
    table.add_argument("--abv", metavar="PCT", help="one ABV (0–95): bracketing rows + interpolation")
    table.add_argument("--range", metavar="START:END", help="contiguous whole-point slice, e.g. 38:42")
    table.add_argument("--json", action="store_true", help="emit the rows as JSON")
    table.set_defaults(handler=cmd_table)

    return parser


def configure_output() -> None:
    """Force UTF-8 so the box-drawing rule and °C print under any locale."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            reconfigure(encoding="utf-8", errors="replace")
        except ValueError:
            continue


def main(argv: list | None = None) -> int:
    configure_output()
    parser = build_parser()
    args = parser.parse_args(argv)
    handler = getattr(args, "handler", None)
    if handler is None:
        parser.print_help()
        return 0
    hint = " ".join(part for part in (args.command, getattr(args, "log_command", None)) if part)
    try:
        return handler(args)
    except MissingFlags as exc:
        print(exc.usage, file=sys.stderr)
        print(f"{TOOL}: {exc}", file=sys.stderr)
        print(exc.example, file=sys.stderr)
        print(f"Run `{PROG} --help` for the full command surface.", file=sys.stderr)
        return 2
    except UsageError as exc:
        print(f"error: {exc}", file=sys.stderr)
        print(f"hint: run `{PROG} {hint} --help` for accepted ranges and an example.", file=sys.stderr)
        return 2
    except IOFailure as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    try:
        exit_code = main()
        sys.stdout.flush()
    except BrokenPipeError:  # e.g. `caskproof.py table | head`
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        exit_code = 0
    except KeyboardInterrupt:
        exit_code = 130
    sys.exit(exit_code)
