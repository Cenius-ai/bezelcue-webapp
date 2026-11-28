"""Tests for BezelCue: beat lookup, lume table and the service log.

Run with the standard library only:

    python3 -m unittest discover -s tests

Every test drives the real CLI in a throwaway working directory, so the
relative service-log path, the exit codes and the exact terminal output are
all exercised the way a user would exercise them.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "bezelcue.py"
LOG_NAME = "bezelcue_service_log.json"


class CliTestCase(unittest.TestCase):
    """Base class: a fresh working directory plus a helper to run the CLI."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.workdir = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)

    def run_cli(self, *args: str, env: dict | None = None) -> subprocess.CompletedProcess:
        result = subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            cwd=self.workdir,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=60,
            check=False,
            env=env,
        )
        combined = (result.stdout or "") + (result.stderr or "")
        self.assertNotIn("Traceback", combined, f"traceback leaked by {args}: {combined}")
        return result

    def log_path(self) -> Path:
        return self.workdir / LOG_NAME

    def read_log(self) -> dict:
        return json.loads(self.log_path().read_text(encoding="utf-8"))


class BeatCommandTests(CliTestCase):
    def test_full_table_has_name_vph_and_hz_columns(self) -> None:
        result = self.run_cli("beat")
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = result.stdout.splitlines()
        self.assertIn("vph", lines[0])
        self.assertIn("Hz", lines[0])
        self.assertIn("ETA 2824-2", result.stdout)
        self.assertIn("28800", result.stdout)
        self.assertIn("4.00", result.stdout)
        self.assertIn("21600", result.stdout)
        self.assertIn("3.00", result.stdout)

    def test_full_table_is_sorted_by_name(self) -> None:
        result = self.run_cli("beat")
        self.assertEqual(result.returncode, 0, result.stderr)
        data_lines = [
            line
            for line in result.stdout.splitlines()[2:]
            if line.strip() and "Hz = vph" not in line
        ]
        names = [line.split("  ")[0].strip() for line in data_lines]
        self.assertGreaterEqual(len(names), 10, result.stdout)
        self.assertEqual(names, sorted(names, key=lambda n: (n.casefold(), n)))

    def test_lookup_by_rate_reports_hz(self) -> None:
        result = self.run_cli("beat", "21600")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("21600", result.stdout)
        self.assertIn("3.00", result.stdout)
        self.assertIn("ETA 6497-1", result.stdout)

    def test_lookup_by_rate_28800_is_four_hertz(self) -> None:
        result = self.run_cli("beat", "28800")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("4.00", result.stdout)
        self.assertIn("8 movements at 28800 vph (4.00 Hz).", result.stdout)

    def test_lookup_by_caliber_name_is_case_insensitive(self) -> None:
        result = self.run_cli("beat", "eta 2824")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("ETA 2824-2", result.stdout)
        self.assertIn("28800", result.stdout)
        self.assertIn("4.00", result.stdout)

    def test_numeric_query_falls_back_to_name_match(self) -> None:
        result = self.run_cli("beat", "2824")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("ETA 2824-2", result.stdout)

    def test_unknown_rate_exits_two_with_hint(self) -> None:
        result = self.run_cli("beat", "11111")
        self.assertEqual(result.returncode, 2)
        self.assertIn("11111", result.stderr)
        self.assertIn("Nearest known rates", result.stderr)
        self.assertIn("bezelcue beat", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_unknown_name_exits_two_with_known_calibers(self) -> None:
        result = self.run_cli("beat", "notacaliber")
        self.assertEqual(result.returncode, 2)
        self.assertIn("notacaliber", result.stderr)
        self.assertIn("ETA 2824-2", result.stderr)
        self.assertIn("bezelcue beat", result.stderr)

    def test_json_output_is_machine_readable(self) -> None:
        result = self.run_cli("beat", "21600", "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["matched_by"], "rate")
        self.assertEqual(payload["count"], len(payload["movements"]))
        first = payload["movements"][0]
        self.assertEqual(first["vph"], 21600)
        self.assertEqual(first["hz"], 3.0)

    def test_repeated_runs_are_byte_identical(self) -> None:
        first = self.run_cli("beat")
        second = self.run_cli("beat")
        self.assertEqual(first.stdout, second.stdout)


class LumeCommandTests(CliTestCase):
    def test_full_table_columns_and_row_values(self) -> None:
        result = self.run_cli("lume")
        self.assertEqual(result.returncode, 0, result.stderr)
        header = result.stdout.splitlines()[0]
        for column in ("Name", "Type", "Brightness", "Glow (h)", "Color"):
            self.assertIn(column, header)
        bgw9 = next(line for line in result.stdout.splitlines() if line.startswith("BGW9"))
        self.assertIn("Swiss Super-LumiNova", bgw9)
        self.assertIn("92", bgw9)
        self.assertIn("8.0", bgw9)
        self.assertIn("blue", bgw9)

    def test_at_least_six_lume_types_sorted_by_name(self) -> None:
        result = self.run_cli("lume")
        data = [
            line[:15].strip()
            for line in result.stdout.splitlines()[2:]
            if line.strip() and "lume types" not in line
        ]
        self.assertGreaterEqual(len(data), 6, result.stdout)
        self.assertEqual(data, sorted(data, key=lambda n: (n.casefold(), n)))

    def test_filter_returns_only_matching_rows(self) -> None:
        result = self.run_cli("lume", "bgw9")
        self.assertEqual(result.returncode, 0, result.stderr)
        rows = [line for line in result.stdout.splitlines() if "LumiNova" in line and "Swiss" in line]
        self.assertEqual(len(rows), 1, result.stdout)
        self.assertIn("BGW9", rows[0])

    def test_filter_also_matches_type_family(self) -> None:
        result = self.run_cli("lume", "Super-LumiNova")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("6 lume type(s) matching", result.stdout)

    def test_unknown_lume_exits_two_and_lists_available_names(self) -> None:
        result = self.run_cli("lume", "Unknown")
        self.assertEqual(result.returncode, 2)
        self.assertIn("Unknown", result.stderr)
        self.assertIn("Available lume types", result.stderr)
        self.assertIn("BGW9", result.stderr)
        self.assertIn("LumiBrite", result.stderr)

    def test_repeated_runs_are_byte_identical(self) -> None:
        first = self.run_cli("lume")
        second = self.run_cli("lume")
        self.assertEqual(first.stdout, second.stdout)

    def test_json_output(self) -> None:
        result = self.run_cli("lume", "BGW9", "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["count"], 1)
        self.assertEqual(payload["lume_types"][0]["name"], "BGW9")
        self.assertEqual(payload["lume_types"][0]["duration_hours"], 8.0)


class ServiceAddTests(CliTestCase):
    def test_add_writes_confirmation_and_json_file(self) -> None:
        result = self.run_cli(
            "service",
            "add",
            "--date",
            "2024-05-01",
            "--watch",
            "ETA 2824-2",
            "--note",
            "Regulated to +2s/d",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("2024-05-01", result.stdout)
        self.assertIn("./" + LOG_NAME, result.stdout)
        self.assertTrue(self.log_path().exists())

        payload = self.read_log()
        self.assertIsInstance(payload["entries"], list)
        self.assertEqual(len(payload["entries"]), 1)
        entry = payload["entries"][0]
        self.assertEqual(entry["date"], "2024-05-01")
        self.assertEqual(entry["watch"], "ETA 2824-2")
        self.assertEqual(entry["note"], "Regulated to +2s/d")

    def test_add_without_watch_stores_null(self) -> None:
        result = self.run_cli("service", "add", "--date", "2023-11-02", "--note", "Full service")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIsNone(self.read_log()["entries"][0]["watch"])

    def test_add_is_append_only_and_leaves_no_temp_files(self) -> None:
        for index in range(3):
            result = self.run_cli(
                "service", "add", "--date", f"2024-0{index + 1}-01", "--note", f"Visit {index + 1}"
            )
            self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(sorted(p.name for p in self.workdir.iterdir()), [LOG_NAME])
        self.assertEqual(len(self.read_log()["entries"]), 3)

    def test_only_the_log_is_created_in_the_working_directory(self) -> None:
        staging = self.workdir / "staging"
        staging.mkdir()
        env = dict(os.environ, TMPDIR=str(staging))
        result = self.run_cli(
            "service", "add", "--date", "2024-05-01", "--note", "Regulated to +2s/d", env=env
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(sorted(p.name for p in self.workdir.iterdir()), ["bezelcue_service_log.json", "staging"])
        self.assertEqual(list(staging.iterdir()), [], "the staging file must not be left behind")

    def test_persisted_entry_survives_a_separate_process(self) -> None:
        self.run_cli("service", "add", "--date", "2024-05-01", "--note", "Regulated to +2s/d")
        listing = self.run_cli("service", "list")
        self.assertEqual(listing.returncode, 0, listing.stderr)
        self.assertIn("2024-05-01", listing.stdout)
        self.assertIn("Regulated to +2s/d", listing.stdout)

    def test_invalid_date_is_rejected_and_nothing_is_appended(self) -> None:
        result = self.run_cli("service", "add", "--date", "not-a-date", "--note", "x")
        self.assertEqual(result.returncode, 2)
        self.assertIn("YYYY-MM-DD", result.stderr)
        self.assertFalse(self.log_path().exists())

    def test_impossible_date_is_rejected(self) -> None:
        result = self.run_cli("service", "add", "--date", "2024-02-30", "--note", "x")
        self.assertEqual(result.returncode, 2)
        self.assertIn("YYYY-MM-DD", result.stderr)
        self.assertFalse(self.log_path().exists())

    def test_invalid_date_keeps_existing_entries_untouched(self) -> None:
        self.run_cli("service", "add", "--date", "2024-05-01", "--note", "Good visit")
        before = self.log_path().read_text(encoding="utf-8")
        self.run_cli("service", "add", "--date", "2024-13-01", "--note", "Bad visit")
        self.assertEqual(self.log_path().read_text(encoding="utf-8"), before)

    def test_missing_required_flags_exit_two(self) -> None:
        result = self.run_cli("service", "add", "--date", "2024-05-01")
        self.assertEqual(result.returncode, 2)
        self.assertIn("--note", result.stderr)

    def test_empty_note_is_rejected(self) -> None:
        result = self.run_cli("service", "add", "--date", "2024-05-01", "--note", "   ")
        self.assertEqual(result.returncode, 2)
        self.assertIn("--note", result.stderr)

    def test_add_refuses_to_clobber_a_corrupt_log(self) -> None:
        self.log_path().write_text("not json", encoding="utf-8")
        result = self.run_cli("service", "add", "--date", "2024-05-01", "--note", "x")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(self.log_path().read_text(encoding="utf-8"), "not json")

    def test_json_confirmation(self) -> None:
        result = self.run_cli(
            "service", "add", "--date", "2024-05-01", "--note", "Regulated", "--json"
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertTrue(payload["appended"])
        self.assertEqual(payload["count"], 1)
        self.assertEqual(payload["file"], "./" + LOG_NAME)


class ServiceListTests(CliTestCase):
    def test_empty_state_invites_the_first_entry(self) -> None:
        result = self.run_cli("service", "list")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("No service history yet", result.stdout)
        self.assertIn("./" + LOG_NAME, result.stdout)
        self.assertIn("service add --date YYYY-MM-DD", result.stdout)

    def test_entries_are_listed_newest_first(self) -> None:
        self.run_cli("service", "add", "--date", "2023-11-02", "--note", "Older visit")
        self.run_cli("service", "add", "--date", "2024-05-01", "--note", "Newer visit")
        result = self.run_cli("service", "list")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertLess(result.stdout.index("2024-05-01"), result.stdout.index("2023-11-02"))
        self.assertIn("2 entries", result.stdout)

    def test_same_date_entries_show_later_insertion_first(self) -> None:
        self.run_cli("service", "add", "--date", "2024-05-01", "--note", "First that day")
        self.run_cli("service", "add", "--date", "2024-05-01", "--note", "Second that day")
        result = self.run_cli("service", "list")
        self.assertLess(result.stdout.index("Second that day"), result.stdout.index("First that day"))

    def test_hand_sorted_file_is_still_ordered_newest_first(self) -> None:
        payload = {
            "tool": "bezelcue",
            "format": 1,
            "entries": [
                {"date": "2022-01-15", "watch": None, "note": "Oldest"},
                {"date": "2024-05-01", "watch": "Rolex 3135", "note": "Newest"},
                {"date": "2023-11-02", "watch": None, "note": "Middle"},
            ],
        }
        self.log_path().write_text(json.dumps(payload), encoding="utf-8")
        result = self.run_cli("service", "list")
        self.assertEqual(result.returncode, 0, result.stderr)
        order = [result.stdout.index(text) for text in ("Newest", "Middle", "Oldest")]
        self.assertEqual(order, sorted(order))

    def test_corrupt_log_reports_a_clear_error(self) -> None:
        self.log_path().write_text("not json", encoding="utf-8")
        result = self.run_cli("service", "list")
        self.assertEqual(result.returncode, 1)
        self.assertIn("./" + LOG_NAME, result.stderr)
        self.assertIn("cannot be read as a service log", result.stderr)
        self.assertIn("remove it", result.stderr)

    def test_wrong_shape_log_reports_a_clear_error(self) -> None:
        self.log_path().write_text(json.dumps({"entries": "nope"}), encoding="utf-8")
        result = self.run_cli("service", "list")
        self.assertEqual(result.returncode, 1)
        self.assertIn("cannot be read as a service log", result.stderr)

    def test_entry_without_a_valid_date_reports_a_clear_error(self) -> None:
        payload = {"entries": [{"date": "02/11/2023", "watch": None, "note": "n"}]}
        self.log_path().write_text(json.dumps(payload), encoding="utf-8")
        result = self.run_cli("service", "list")
        self.assertEqual(result.returncode, 1)
        self.assertIn("cannot be read as a service log", result.stderr)

    def test_json_listing(self) -> None:
        self.run_cli("service", "add", "--date", "2024-05-01", "--note", "Regulated")
        result = self.run_cli("service", "list", "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["count"], 1)
        self.assertEqual(payload["entries"][0]["date"], "2024-05-01")
        self.assertTrue(payload["exists"])

    def test_log_file_is_human_readable_utf8_json(self) -> None:
        self.run_cli(
            "service", "add", "--date", "2024-05-01", "--note", "Re-lumed with BGW9 — 8 h glow"
        )
        text = self.log_path().read_text(encoding="utf-8")
        self.assertIn("\n  ", text, "expected indented, human-readable JSON")
        self.assertIn("BGW9 — 8 h glow", text)
        self.assertEqual(json.loads(text)["entries"][0]["note"], "Re-lumed with BGW9 — 8 h glow")


class CliContractTests(CliTestCase):
    def test_help_lists_all_three_commands(self) -> None:
        result = self.run_cli("--help")
        self.assertEqual(result.returncode, 0)
        for command in ("beat", "service", "lume"):
            self.assertIn(command, result.stdout)
        self.assertIn("examples:", result.stdout)

    def test_version(self) -> None:
        result = self.run_cli("--version")
        self.assertEqual(result.returncode, 0)
        self.assertTrue(result.stdout.startswith("bezelcue "))

    def test_unknown_command_exits_non_zero_with_usage(self) -> None:
        result = self.run_cli("bogus")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("usage:", result.stderr)
        self.assertIn("bogus", result.stderr)

    def test_bare_invocation_prints_usage_and_exits_zero(self) -> None:
        result = self.run_cli()
        self.assertEqual(result.returncode, 0)
        self.assertIn("usage:", result.stdout)

    def test_service_without_action_exits_two(self) -> None:
        result = self.run_cli("service")
        self.assertEqual(result.returncode, 2)
        self.assertIn("add", result.stderr)
        self.assertIn("list", result.stderr)

    def test_log_is_scoped_to_the_working_directory(self) -> None:
        with tempfile.TemporaryDirectory() as other:
            other_dir = Path(other)
            subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "service",
                    "add",
                    "--date",
                    "2024-05-01",
                    "--note",
                    "Elsewhere",
                ],
                cwd=other_dir,
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertTrue((other_dir / LOG_NAME).exists())
        self.assertFalse(self.log_path().exists())


if __name__ == "__main__":
    unittest.main()
