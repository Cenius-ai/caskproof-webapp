"""Smoke tests for CaskProof.

Run with either runner, no dependencies required:

    python -m unittest discover -s tests
    python -m pytest
"""

import csv
import json
import os
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "caskproof.py"

sys.path.insert(0, str(ROOT))

import caskproof  # noqa: E402  (import after the path fix above)


def run(*args, cwd=None):
    """Run the real CLI the way a user would, capturing both streams."""
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        cwd=cwd,
        check=False,
    )


class DensityTableTests(unittest.TestCase):
    def test_table_covers_zero_to_95_in_one_point_steps(self):
        self.assertEqual(len(caskproof.DENSITY_ROWS), 96)
        self.assertEqual([row[0] for row in caskproof.DENSITY_ROWS], list(range(96)))

    def test_density_of_pure_water(self):
        self.assertAlmostEqual(caskproof.density_at(0), 0.998, delta=0.002)

    def test_density_at_40_abv(self):
        self.assertAlmostEqual(caskproof.density_at(40), 0.948, delta=0.005)

    def test_interpolation_lands_strictly_between_rows(self):
        low = caskproof.density_at(40)
        high = caskproof.density_at(41)
        middle = caskproof.density_at(40.5)
        self.assertGreater(middle, high)
        self.assertLess(middle, low)

    def test_table_is_monotone(self):
        densities = [row[1] for row in caskproof.DENSITY_ROWS]
        self.assertTrue(all(a > b for a, b in zip(densities, densities[1:])))

    def test_out_of_range_abv_is_refused(self):
        with self.assertRaises(ValueError):
            caskproof.density_at(96)

    def test_proof_is_exactly_twice_abv(self):
        self.assertEqual(caskproof.proof(62), 124.0)
        self.assertEqual(caskproof.fmt_strength(62), "62.00 %ABV / 124.0 proof")


class CalculatorTests(unittest.TestCase):
    def test_acceptance_dilution(self):
        result = run("calc", "--vol", "750", "--abv", "62", "--target", "40")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("412.5 mL", result.stdout)
        self.assertIn("1162.5 mL", result.stdout)
        self.assertIn("411.8 g at 20 °C", result.stdout)
        self.assertIn("V_water = V0 × (ABV0 / ABV1 − 1)", result.stdout)
        self.assertIn("density", result.stdout)

    def test_dual_scale_readout_and_single_legend(self):
        result = run("calc", "--vol", "750", "--abv", "62", "--target", "40")
        self.assertIn("62.00 %ABV / 124.0 proof", result.stdout)
        self.assertIn("40.00 %ABV / 80.0 proof", result.stdout)
        self.assertEqual(result.stdout.count("US proof = 2 × %ABV"), 1)

    def test_target_equal_to_source_needs_no_water(self):
        result = run("calc", "--vol", "750", "--abv", "40", "--target", "40")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("0.0 mL", result.stdout)

    def test_json_mode_matches_the_human_block(self):
        result = run("calc", "--vol", "750", "--abv", "62", "--target", "40", "--json")
        payload = json.loads(result.stdout)
        self.assertEqual(payload["water_to_add_ml"], 412.5)
        self.assertEqual(payload["final_volume_ml"], 1162.5)
        self.assertEqual(payload["source_us_proof"], 124.0)
        self.assertEqual(payload["target_us_proof"], 80.0)

    def test_abv_out_of_range_exits_two(self):
        result = run("calc", "--vol", "750", "--abv", "140", "--target", "40")
        self.assertEqual(result.returncode, 2)
        self.assertIn("--abv must be > 0 and ≤ 95 (got 140)", result.stderr)
        self.assertNotIn("dilution report", result.stdout)

    def test_target_above_source_exits_two(self):
        result = run("calc", "--vol", "750", "--abv", "62", "--target", "70")
        self.assertEqual(result.returncode, 2)
        self.assertIn("above the source", result.stderr)
        self.assertIn("water cannot raise proof", result.stderr)

    def test_non_numeric_volume_exits_two(self):
        result = run("calc", "--vol", "abc", "--abv", "62", "--target", "40")
        self.assertEqual(result.returncode, 2)
        self.assertIn("--vol must be a number between 1 and 10000000 (got 'abc')", result.stderr)

    def test_thousands_separator_is_rejected(self):
        result = run("calc", "--vol", "1,000", "--abv", "62", "--target", "40")
        self.assertEqual(result.returncode, 2)
        self.assertIn("--vol must be a number", result.stderr)

    def test_no_flags_prints_synopsis_and_example(self):
        result = run("calc")
        self.assertEqual(result.returncode, 2)
        self.assertIn("usage: caskproof.py calc", result.stderr)
        self.assertIn("caskproof.py calc --vol 750 --abv 62 --target 40", result.stderr)

    def test_help_lists_every_command(self):
        result = run("--help")
        self.assertEqual(result.returncode, 0)
        for command in ("calc", "log", "table"):
            self.assertIn(command, result.stdout)
        self.assertIn("0  success", result.stdout)
        self.assertIn("2  usage or validation error", result.stdout)

    def test_unknown_command_exits_two(self):
        result = run("bogus")
        self.assertEqual(result.returncode, 2)
        self.assertIn("bogus", result.stderr)


class ProofLogTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.log = str(self.tmp / "log.jsonl")

    def tearDown(self):
        self._tmp.cleanup()

    def add(self, product, vol="750", abv="62", target="40", batch=None, note=None):
        args = ["log", "add", "--log", self.log, "--product", product,
                "--vol", vol, "--abv", abv, "--target", target]
        if batch is not None:
            args += ["--batch", batch]
        if note is not None:
            args += ["--note", note]
        return run(*args)

    def test_add_reports_both_scales_and_appears_in_list(self):
        added = self.add("Rye Batch 12", batch="12", note="barrel 3")
        self.assertEqual(added.returncode, 0, added.stderr)
        for expected in ("Logged #1", "62.00 %ABV / 124.0 proof",
                         "40.00 %ABV / 80.0 proof", "412.5 mL water"):
            self.assertIn(expected, added.stdout)

        listed = run("log", "list", "--log", self.log)
        self.assertEqual(listed.returncode, 0, listed.stderr)
        self.assertIn("Rye Batch 12", listed.stdout)
        self.assertIn("40.00 %ABV / 80.0 proof", listed.stdout)

    def test_second_entry_gets_the_next_seq(self):
        self.add("Rye Batch 12")
        second = self.add("Single Malt 8yr", vol="500", abv="58.5", target="45.5")
        self.assertIn("Logged #2", second.stdout)

    def test_invalid_add_does_not_touch_the_log(self):
        self.add("Rye Batch 12")
        rejected = self.add("Bad", abv="140")
        self.assertEqual(rejected.returncode, 2)
        self.assertIn("--abv must be > 0 and ≤ 95 (got 140)", rejected.stderr)
        listed = run("log", "list", "--log", self.log)
        self.assertIn("1 entry", listed.stdout)
        self.assertNotIn("Bad", listed.stdout)

    def test_log_file_is_private(self):
        self.add("Rye Batch 12")
        mode = oct(os.stat(self.log).st_mode & 0o777)
        self.assertEqual(mode, "0o600")

    def test_list_is_newest_first_with_filters(self):
        self.add("Rye Batch 12")
        self.add("Peated Reserve", vol="1000", abv="63", target="50")
        listed = run("log", "list", "--log", self.log)
        self.assertLess(listed.stdout.index("Peated Reserve"), listed.stdout.index("Rye Batch 12"))

        filtered = run("log", "list", "--log", self.log, "--product", "Rye")
        self.assertIn("Rye Batch 12", filtered.stdout)
        self.assertNotIn("Peated Reserve", filtered.stdout)

    def test_since_filter(self):
        self.add("Rye Batch 12")
        today = run("log", "list", "--log", self.log).stdout
        self.assertIn("Rye Batch 12", today)
        future = run("log", "list", "--log", self.log, "--since", "2999-01-01")
        self.assertNotIn("Rye Batch 12", future.stdout)
        self.assertIn("No entries match", future.stdout)
        self.assertEqual(future.returncode, 0)

    def test_malformed_since_exits_two(self):
        result = run("log", "list", "--log", self.log, "--since", "06/14/2025")
        self.assertEqual(result.returncode, 2)
        self.assertIn("YYYY-MM-DD", result.stderr)

    def test_empty_log_states(self):
        listed = run("log", "list", "--log", self.log)
        self.assertEqual(listed.returncode, 0)
        self.assertIn("No entries yet — add one with:", listed.stdout)
        exported = run("log", "export", "--log", self.log, "--out", str(self.tmp / "out.csv"))
        self.assertEqual(exported.returncode, 0)
        self.assertIn("No entries to export", exported.stdout)
        self.assertFalse((self.tmp / "out.csv").exists())

    def test_export_round_trip_is_rfc4180(self):
        self.add("Rye Batch 12", batch="12", note='barrel 3, "charred"')
        self.add("Single Malt 8yr", vol="500", abv="58.5", target="45.5", batch="4",
                 note="cut with spring water")
        self.add("Peated Reserve", vol="1000", abv="63", target="50", batch="B-7")

        out = self.tmp / "proof_log.csv"
        exported = run("log", "export", "--log", self.log, "--out", str(out))
        self.assertEqual(exported.returncode, 0, exported.stderr)
        self.assertIn("3 rows written", exported.stdout)
        self.assertIn(str(out), exported.stdout)
        self.assertIn("US proof = 2 × %ABV", exported.stdout)

        raw = out.read_text(encoding="utf-8")
        self.assertIn('"barrel 3, ""charred"""', raw)

        with open(out, newline="", encoding="utf-8") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(len(rows), 3)
        for column in ("abv_percent", "us_proof"):
            self.assertIn(column, rows[0])
        for row in rows:
            self.assertAlmostEqual(float(row["us_proof"]), 2 * float(row["abv_percent"]), delta=0.05)
        notes = {row["product"]: row["note"] for row in rows}
        self.assertEqual(notes["Rye Batch 12"], 'barrel 3, "charred"')

    def test_export_default_filename_is_in_the_working_directory(self):
        self.add("Rye Batch 12")
        workdir = self.tmp / "cwd"
        workdir.mkdir()
        exported = run("log", "export", "--log", self.log, cwd=str(workdir))
        self.assertEqual(exported.returncode, 0, exported.stderr)
        target = workdir / "caskproof_proof_log.csv"
        self.assertTrue(target.exists())
        self.assertIn(str(target), exported.stdout)

    def test_export_to_unwritable_directory_exits_one(self):
        self.add("Rye Batch 12")
        result = run("log", "export", "--log", self.log, "--out", "/nonexistent-dir/x.csv")
        self.assertEqual(result.returncode, 1)
        self.assertIn("could not write", result.stderr)
        self.assertIn("No such file or directory", result.stderr)

    def test_corrupt_log_reports_io_failure(self):
        Path(self.log).write_text("not json at all\n", encoding="utf-8")
        result = run("log", "list", "--log", self.log)
        self.assertEqual(result.returncode, 1)
        self.assertIn("not valid JSON", result.stderr)


class DensityTableBrowserTests(unittest.TestCase):
    def test_range_prints_five_rows_under_a_provenance_header(self):
        result = run("table", "--range", "38:42")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("20 °C", result.stdout)
        self.assertIn("1-point ABV steps", result.stdout)
        self.assertIn("96 rows", result.stdout)
        for abv in ("38", "39", "40", "41", "42"):
            self.assertIn(abv, result.stdout)
        data_rows = [line for line in result.stdout.splitlines() if line.strip().startswith(("38", "39", "40", "41", "42"))]
        self.assertEqual(len(data_rows), 5)

    def test_single_abv_prints_bracketing_rows_and_interpolation(self):
        result = run("table", "--abv", "40.5")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("0.94795", result.stdout)
        self.assertIn("0.94637", result.stdout)
        self.assertIn("interpolated at 40.50 %ABV", result.stdout)
        interpolated = caskproof.density_at(40.5)
        self.assertGreater(interpolated, caskproof.density_at(41))
        self.assertLess(interpolated, caskproof.density_at(40))

    def test_empty_range_exits_two(self):
        result = run("table", "--range", "96:99")
        self.assertEqual(result.returncode, 2)
        self.assertIn("no table rows in that range — valid ABV is 0–95", result.stderr)

    def test_bad_range_shape_exits_two(self):
        result = run("table", "--range", "38-42")
        self.assertEqual(result.returncode, 2)
        self.assertIn("--range must be START:END", result.stderr)

    def test_json_mode(self):
        payload = json.loads(run("table", "--abv", "40", "--json").stdout)
        self.assertEqual(payload["row_count"], 96)
        self.assertEqual(payload["step_percent"], 1)
        self.assertEqual(len(payload["rows"]), 2)


class HelpAndPresentationTests(unittest.TestCase):
    """Every --help path must render: argparse %-formats action help strings."""

    def test_every_help_path_exits_zero(self):
        for command in ([], ["calc"], ["log"], ["log", "add"], ["log", "list"],
                        ["log", "export"], ["table"]):
            result = run(*command, "--help")
            self.assertEqual(result.returncode, 0, f"{command}: {result.stderr}")
            self.assertNotIn("Traceback", result.stderr)
            self.assertIn("usage:", result.stdout)

    def test_calc_help_escapes_the_percent_sign(self):
        result = run("calc", "--help")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("%ABV", result.stdout)
        self.assertNotIn("%%ABV", result.stdout)

    def test_version(self):
        result = run("--version")
        self.assertEqual(result.returncode, 0)
        self.assertIn(caskproof.VERSION, result.stdout)

    def test_bare_invocation_prints_help_and_exits_zero(self):
        result = run()
        self.assertEqual(result.returncode, 0)
        self.assertIn("usage:", result.stdout)

    def test_colour_is_opt_in(self):
        always = run("--color", "always", "calc", "--vol", "750", "--abv", "62", "--target", "40")
        self.assertIn("\033[38;2;54;142;87m", always.stdout)
        for argv in (["calc"], ["--color", "never", "calc"]):
            plain = run(*argv, "--vol", "750", "--abv", "62", "--target", "40")
            self.assertNotIn("\033[", plain.stdout)

    def test_color_rules_are_unit_tested(self):
        class Tty:
            def isatty(self):
                return True

        class Pipe:
            def isatty(self):
                return False

        self.assertTrue(caskproof.color_enabled("always", Pipe()))
        self.assertFalse(caskproof.color_enabled("never", Tty()))
        self.assertFalse(caskproof.color_enabled("auto", Pipe()))
        self.assertTrue(caskproof.color_enabled("auto", Tty()))
        with unittest.mock.patch.dict(os.environ, {"NO_COLOR": "1"}):
            self.assertFalse(caskproof.color_enabled("auto", Tty()))


if __name__ == "__main__":
    unittest.main()
