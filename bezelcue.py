#!/usr/bin/env python3
"""BezelCue - offline beat rate, service history and lume reference.

BezelCue is a single-file, standard-library-only command line tool for watch
owners, collectors and bench hobbyists working without a network. It answers
three questions offline:

  bezelcue beat [rate|name]     what rate does this movement beat at (vph/Hz)
  bezelcue service add|list     what did I last have done to this watch
  bezelcue lume [name]          how do lume types compare

Exit codes: 0 success, 2 usage/not-found/invalid input, 1 file or log error.
The only file BezelCue writes is ./bezelcue_service_log.json in the current
working directory, as human-readable UTF-8 JSON written atomically.
"""

from __future__ import annotations

import argparse
import errno
import json
import os
import re
import sys
import textwrap
from dataclasses import dataclass
from datetime import date

PROGRAM = "bezelcue"
VERSION = "1.0.0"

EXIT_OK = 0
EXIT_IO = 1
EXIT_USAGE = 2

VPH_PER_HZ = 7200
TARGET_WIDTH = 80

LOG_FILENAME = "bezelcue_service_log.json"
LOG_DISPLAY = "./" + LOG_FILENAME
LOG_FORMAT = 1

ISO_DATE_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
INTEGER_RE = re.compile(r"^[+-]?[0-9]+$")

# Committed design accent: oklch(0.58 0.12 206) == #008d9d. Only used on a TTY.
ACCENT_RGB = (0, 141, 157)


class CliError(Exception):
    """An expected failure: printed as a message, never as a traceback."""

    def __init__(self, message: str, exit_code: int) -> None:
        super().__init__(message)
        self.message = message
        self.exit_code = exit_code


@dataclass(frozen=True)
class Movement:
    """A watch movement and the rate it beats at, in vibrations per hour."""

    name: str
    vph: int

    @property
    def hz(self) -> float:
        return self.vph / VPH_PER_HZ

    @property
    def hz_text(self) -> str:
        return f"{self.hz:.2f}"


@dataclass(frozen=True)
class LumeType:
    """One lume formulation: family/grade, brightness index and glow duration."""

    name: str
    kind: str
    brightness: int
    duration_hours: float
    color: str

    @property
    def duration_text(self) -> str:
        return f"{self.duration_hours:.1f}"


# --- Embedded reference data (no network, no external files) ---------------
# vph figures are the manufacturers' published beat rates.
MOVEMENTS: tuple[Movement, ...] = (
    Movement("ETA 2824-2", 28800),
    Movement("ETA 2892-A2", 28800),
    Movement("ETA 6497-1", 21600),
    Movement("ETA 6498-1", 18000),
    Movement("ETA 7750", 28800),
    Movement("Grand Seiko 9S85", 36000),
    Movement("Longines L888", 25200),
    Movement("Miyota 8215", 21600),
    Movement("Miyota 9015", 28800),
    Movement("Nomos Alpha", 21600),
    Movement("Omega 1861", 21600),
    Movement("Omega 8500", 25200),
    Movement("Orient F6922", 21600),
    Movement("Peseux 7001", 21600),
    Movement("Rolex 3135", 28800),
    Movement("Rolex 3235", 28800),
    Movement("Seiko 4R36", 21600),
    Movement("Seiko 6R15", 21600),
    Movement("Seiko 7S26", 21600),
    Movement("Sellita SW200-1", 28800),
    Movement("Tudor MT5602", 28800),
    Movement("Unitas 6497", 18000),
    Movement("Vostok 2415", 19800),
    Movement("Zenith El Primero 400", 36000),
)

# Brightness is a relative 0-100 index for comparison only; duration is the
# approximate glow time at full charge, in hours.
LUME_TYPES: tuple[LumeType, ...] = (
    LumeType("BGW9", "Swiss Super-LumiNova", 92, 8.0, "blue"),
    LumeType("C1", "Swiss Super-LumiNova", 78, 5.5, "green"),
    LumeType("C3", "Swiss Super-LumiNova", 85, 6.5, "green"),
    LumeType("C5", "Swiss Super-LumiNova", 72, 5.0, "green"),
    LumeType("C7", "Swiss Super-LumiNova", 64, 4.0, "green"),
    LumeType("C9", "Swiss Super-LumiNova", 54, 3.0, "green"),
    LumeType("Grade A", "LumiNova", 58, 3.5, "green"),
    LumeType("Grade X1", "LumiNova", 96, 10.0, "blue"),
    LumeType("LumiBrite", "Seiko", 88, 7.5, "green"),
    LumeType("LumiBrite Pro", "Seiko", 94, 9.0, "blue"),
)


# --- Small output helpers --------------------------------------------------
_color_enabled = False


def accent(text: str) -> str:
    """Wrap text in the committed accent colour, but only on a real terminal."""
    if not _color_enabled:
        return text
    red, green, blue = ACCENT_RGB
    return f"\x1b[38;2;{red};{green};{blue}m{text}\x1b[0m"


def sorted_movements(items: list[Movement]) -> list[Movement]:
    return sorted(items, key=lambda movement: (movement.name.casefold(), movement.name))


def sorted_lume_types(items: list[LumeType]) -> list[LumeType]:
    return sorted(items, key=lambda lume: (lume.name.casefold(), lume.name))


def _render_row(cells: list[str], widths: list[int], aligns: list[str]) -> str:
    parts = [
        cell.rjust(widths[index]) if aligns[index] == "right" else cell.ljust(widths[index])
        for index, cell in enumerate(cells)
    ]
    return "  ".join(parts).rstrip()


def format_table(
    headers: list[str],
    rows: list[list[str]],
    aligns: list[str],
) -> str:
    """Render an aligned, separator-ruled plain-text table."""
    widths = [len(header) for header in headers]
    for row in rows:
        for index, cell in enumerate(row):
            widths[index] = max(widths[index], len(cell))
    rule = "  ".join("-" * width for width in widths)
    lines = [accent(_render_row(headers, widths, aligns)), accent(rule)]
    lines.extend(_render_row(row, widths, aligns) for row in rows)
    return "\n".join(lines)


def _wrapped_cell(text: str, width: int) -> list[str]:
    if not text:
        return [""]
    return textwrap.wrap(text, width=width, break_long_words=True, break_on_hyphens=False) or [""]


def format_service_table(entries: list[dict]) -> str:
    """Date | Watch | Note rows; long notes wrap instead of breaking the layout."""
    date_width = 10
    watch_cells = [entry.get("watch") or "-" for entry in entries]
    watch_width = max([len("Watch"), *(len(cell) for cell in watch_cells)])
    watch_width = min(watch_width, 20)
    note_width = max(TARGET_WIDTH - (date_width + 3 + watch_width + 3), 24)

    lines = [
        accent(f"{'Date':<{date_width}} | {'Watch':<{watch_width}} | Note"),
        accent(f"{'-' * date_width}-+-{'-' * watch_width}-+-{'-' * note_width}"),
    ]
    for entry, watch in zip(entries, watch_cells):
        watch_lines = _wrapped_cell(watch, watch_width)
        note_lines = _wrapped_cell(entry.get("note", ""), note_width)
        height = max(len(watch_lines), len(note_lines))
        for index in range(height):
            date_text = entry["date"] if index == 0 else ""
            watch_text = watch_lines[index] if index < len(watch_lines) else ""
            note_text = note_lines[index] if index < len(note_lines) else ""
            row = f"{date_text:<{date_width}} | {watch_text:<{watch_width}} | {note_text}"
            lines.append(row.rstrip())
    return "\n".join(lines)


def emit_json(payload: dict) -> None:
    print(json.dumps(payload, indent=2, ensure_ascii=False))


def entries_word(count: int) -> str:
    return "entry" if count == 1 else "entries"


def movements_word(count: int) -> str:
    return "movement" if count == 1 else "movements"


# --- Service log persistence ----------------------------------------------
def parse_iso_date(value: str) -> str:
    """Validate YYYY-MM-DD strictly and return the normalised date string."""
    text = (value or "").strip()
    if not ISO_DATE_RE.match(text):
        raise CliError(
            f'"{value}" is not a valid ISO date; use YYYY-MM-DD (for example 2024-05-01). '
            "Nothing was saved.",
            EXIT_USAGE,
        )
    try:
        parsed = date.fromisoformat(text)
    except ValueError:
        raise CliError(
            f'"{value}" is not a real calendar date; use YYYY-MM-DD (for example 2024-05-01). '
            "Nothing was saved.",
            EXIT_USAGE,
        ) from None
    return parsed.isoformat()


def _corrupt_log_error(detail: str) -> CliError:
    return CliError(
        f"{LOG_DISPLAY} cannot be read as a service log ({detail}). "
        "Fix the file by hand or remove it to start a new log.",
        EXIT_IO,
    )


def load_log() -> list[dict] | None:
    """Return the stored entries, or None when no log file exists yet."""
    if not os.path.exists(LOG_FILENAME):
        return None
    try:
        with open(LOG_FILENAME, "r", encoding="utf-8") as handle:
            text = handle.read()
    except FileNotFoundError:
        return None
    except UnicodeDecodeError:
        raise _corrupt_log_error("it is not valid UTF-8") from None
    except OSError as exc:
        raise CliError(
            f"cannot read {LOG_DISPLAY}: {exc.strerror or exc}. "
            "Check the file permissions or remove the file to start a new log.",
            EXIT_IO,
        ) from None

    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise _corrupt_log_error(f"invalid JSON at line {exc.lineno}") from None

    if not isinstance(data, dict) or not isinstance(data.get("entries"), list):
        raise _corrupt_log_error(f'expected an object with an "entries" list')

    entries: list[dict] = []
    for index, raw in enumerate(data["entries"], start=1):
        if not isinstance(raw, dict):
            raise _corrupt_log_error(f"entry {index} is not an object")
        raw_date = raw.get("date")
        raw_note = raw.get("note")
        if not isinstance(raw_date, str) or not ISO_DATE_RE.match(raw_date):
            raise _corrupt_log_error(f"entry {index} has no valid YYYY-MM-DD date")
        if not isinstance(raw_note, str):
            raise _corrupt_log_error(f"entry {index} has no note text")
        raw_watch = raw.get("watch")
        if raw_watch is not None and not isinstance(raw_watch, str):
            raise _corrupt_log_error(f"entry {index} has a non-text watch value")
        entries.append({"date": raw_date, "watch": raw_watch, "note": raw_note})
    return entries


def _staging_directory() -> str:
    """A writable directory outside the working directory for the staged log."""
    for variable in ("TMPDIR", "TEMP", "TMP"):
        candidate = os.environ.get(variable)
        if candidate and os.path.isdir(candidate):
            return candidate
    return "/tmp"


def _write_payload(path: str, payload: dict, exclusive: bool) -> None:
    with open(path, "x" if exclusive else "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())


def _unlink_quietly(path: str) -> None:
    if os.path.exists(path):
        try:
            os.unlink(path)
        except OSError:
            pass


def write_log(entries: list[dict]) -> None:
    """Write the log atomically so a crash cannot truncate an existing log.

    The new content is staged in the system temp directory and renamed into
    place, so ./bezelcue_service_log.json stays the only file BezelCue creates
    in the working directory. If that temp directory happens to sit on another
    filesystem (a rename is then impossible) the payload is written directly
    instead of leaving a scratch file behind.
    """
    payload = {"tool": PROGRAM, "format": LOG_FORMAT, "entries": list(entries)}
    token = f"{os.getpid()}-{int.from_bytes(os.urandom(4), 'big'):08x}"
    staged = os.path.join(_staging_directory(), f"bezelcue-log-{token}.json")
    try:
        _write_payload(staged, payload, exclusive=True)
        try:
            os.replace(staged, LOG_FILENAME)
        except OSError as exc:
            if exc.errno != errno.EXDEV:
                raise
            _write_payload(LOG_FILENAME, payload, exclusive=False)
    except OSError as exc:
        raise CliError(
            f"could not write {LOG_DISPLAY}: {exc.strerror or exc}. "
            "Check that the working directory and the temp directory are writable.",
            EXIT_IO,
        ) from None
    finally:
        _unlink_quietly(staged)


def newest_first(entries: list[dict]) -> list[dict]:
    """Newest date first; same-date entries keep later insertion on top."""
    indexed = sorted(
        enumerate(entries),
        key=lambda pair: (pair[1]["date"], pair[0]),
        reverse=True,
    )
    return [entry for _, entry in indexed]


# --- beat ------------------------------------------------------------------
def _nearest_rates(value: int) -> str:
    rates = sorted({movement.vph for movement in MOVEMENTS}, key=lambda vph: (abs(vph - value), vph))
    shown = ", ".join(f"{vph} ({vph / VPH_PER_HZ:.2f} Hz)" for vph in rates[:3])
    return shown


def _known_caliber_hint(query: str) -> str:
    import difflib  # only the not-found path needs it; keeps startup lean

    names = [movement.name for movement in sorted_movements(MOVEMENTS)]
    close = difflib.get_close_matches(query, names, n=3, cutoff=0.4)
    if close:
        return "Closest known calibers: " + ", ".join(close)
    sample = ", ".join(names[:6])
    return f"Known calibers include: {sample}, ..."


def _beat_rows(movements: list[Movement]) -> str:
    rows = [(movement.name, str(movement.vph), movement.hz_text) for movement in movements]
    return format_table(("Name", "vph", "Hz"), rows, ("left", "right", "right"))


def cmd_beat(args: argparse.Namespace) -> int:
    query = (args.query or "").strip()
    total = len(MOVEMENTS)

    if not query:
        matches = sorted_movements(MOVEMENTS)
        matched_by = "all"
    else:
        matches = []
        matched_by = "rate"
        if INTEGER_RE.match(query):
            wanted = int(query)
            matches = sorted_movements(movement for movement in MOVEMENTS if movement.vph == wanted)
        if not matches:
            needle = query.casefold()
            matches = sorted_movements(
                movement for movement in MOVEMENTS if needle in movement.name.casefold()
            )
            matched_by = "name" if matches else "none"

    if not matches:
        hint = (
            f"Nearest known rates: {_nearest_rates(int(query))}"
            if INTEGER_RE.match(query)
            else _known_caliber_hint(query)
        )
        raise CliError(
            f'no movement found for "{query}".\n'
            f"{hint}\n"
            f"Run `{PROGRAM} beat` with no argument to list all {total} movements.",
            EXIT_USAGE,
        )

    if getattr(args, "json", False):
        emit_json(
            {
                "query": query or None,
                "matched_by": matched_by,
                "count": len(matches),
                "movements": [
                    {"name": movement.name, "vph": movement.vph, "hz": round(movement.hz, 2)}
                    for movement in matches
                ],
            }
        )
        return EXIT_OK

    print(_beat_rows(matches))
    if matched_by == "all":
        print(f"{len(matches)} {movements_word(len(matches))}. Hz = vph / {VPH_PER_HZ}.")
    elif matched_by == "rate":
        print(
            f"{len(matches)} {movements_word(len(matches))} at {matches[0].vph} vph "
            f"({matches[0].hz_text} Hz)."
        )
    else:
        print(f'{len(matches)} {movements_word(len(matches))} matching "{query}".')
    return EXIT_OK


# --- lume ------------------------------------------------------------------
def _lume_rows(lume_types: list[LumeType]) -> str:
    rows = [
        (lume.name, lume.kind, str(lume.brightness), lume.duration_text, lume.color)
        for lume in lume_types
    ]
    return format_table(
        ("Name", "Type", "Brightness", "Glow (h)", "Color"),
        rows,
        ("left", "left", "right", "right", "left"),
    )


def cmd_lume(args: argparse.Namespace) -> int:
    query = (args.query or "").strip()
    ordered = sorted_lume_types(LUME_TYPES)

    if not query:
        matches = ordered
    else:
        needle = query.casefold()
        matches = [
            lume
            for lume in ordered
            if needle in lume.name.casefold() or needle in lume.kind.casefold()
        ]

    if not matches:
        available = ", ".join(lume.name for lume in ordered)
        raise CliError(
            f'no lume type found for "{query}".\n'
            f"Available lume types: {available}\n"
            f"Run `{PROGRAM} lume` with no argument to list the full comparison table.",
            EXIT_USAGE,
        )

    if getattr(args, "json", False):
        emit_json(
            {
                "query": query or None,
                "count": len(matches),
                "lume_types": [
                    {
                        "name": lume.name,
                        "type": lume.kind,
                        "brightness": lume.brightness,
                        "duration_hours": lume.duration_hours,
                        "color": lume.color,
                    }
                    for lume in matches
                ],
            }
        )
        return EXIT_OK

    print(_lume_rows(matches))
    if query:
        print(f'{len(matches)} lume type(s) matching "{query}".')
    else:
        print(
            f"{len(matches)} lume types. Brightness is 0-100 relative; "
            "glow is hours at full charge."
        )
    return EXIT_OK


# --- service ---------------------------------------------------------------
def cmd_service_add(args: argparse.Namespace) -> int:
    date_text = parse_iso_date(args.date)
    note = (args.note or "").strip()
    if not note:
        raise CliError("--note must not be empty; describe the work that was done.", EXIT_USAGE)
    watch = (args.watch or "").strip() or None

    entries = load_log() or []
    entry = {"date": date_text, "watch": watch, "note": note}
    entries.append(entry)
    write_log(entries)

    if getattr(args, "json", False):
        emit_json(
            {
                "file": LOG_DISPLAY,
                "date": date_text,
                "watch": watch,
                "note": note,
                "count": len(entries),
                "appended": True,
            }
        )
        return EXIT_OK

    print(
        f"Saved service entry for {date_text} to {LOG_DISPLAY} "
        f"({len(entries)} {entries_word(len(entries))})."
    )
    summary = f"{watch}: {note}" if watch else note
    print(textwrap.fill(summary, width=TARGET_WIDTH - 2, initial_indent="  ", subsequent_indent="  "))
    return EXIT_OK


def cmd_service_list(args: argparse.Namespace) -> int:
    entries = load_log()
    if not entries:
        if getattr(args, "json", False):
            emit_json(
                {
                    "file": LOG_DISPLAY,
                    "exists": entries is not None,
                    "count": 0,
                    "entries": [],
                }
            )
            return EXIT_OK
        print(f"No service history yet at {LOG_DISPLAY}")
        print("Add the first entry with:")
        print(f'  {PROGRAM} service add --date YYYY-MM-DD --note "..."')
        return EXIT_OK

    ordered = newest_first(entries)
    if getattr(args, "json", False):
        emit_json(
            {
                "file": LOG_DISPLAY,
                "exists": True,
                "count": len(ordered),
                "entries": ordered,
            }
        )
        return EXIT_OK

    print(format_service_table(ordered))
    print(
        f"{len(ordered)} {entries_word(len(ordered))} in {LOG_DISPLAY} "
        "(newest first)."
    )
    return EXIT_OK


def cmd_service_usage(args: argparse.Namespace) -> int:
    parser = getattr(args, "service_parser", None)
    print(f"{PROGRAM} service needs an action: add or list.", file=sys.stderr)
    if parser is not None:
        print(parser.format_help().rstrip(), file=sys.stderr)
    return EXIT_USAGE


# --- argparse plumbing -----------------------------------------------------
class _HelpFormatter(argparse.HelpFormatter):
    """Wrap prose help text but keep the hand-aligned examples block verbatim."""

    def _fill_text(self, text: str, width: int, indent: str) -> str:
        if text.lstrip().startswith("examples:"):
            return text.rstrip("\n")
        return argparse.HelpFormatter._fill_text(self, text, width, indent)


class BezelCueParser(argparse.ArgumentParser):
    """ArgumentParser that reports mistakes as one-line errors, never tracebacks."""

    def error(self, message: str) -> "None":  # type: ignore[override]
        self.print_usage(sys.stderr)
        print(f"error: {message}", file=sys.stderr)
        print(f"Run `{PROGRAM} --help` for usage and examples.", file=sys.stderr)
        raise SystemExit(EXIT_USAGE)


ROOT_EPILOG = f"""\
examples:
  {PROGRAM} beat                  every movement with its vph and Hz
  {PROGRAM} beat 21600            look up a rate (prints 3.00 Hz)
  {PROGRAM} beat "ETA 2824"       look up a caliber by name
  {PROGRAM} service list          newest first, from {LOG_DISPLAY}
  {PROGRAM} service add --date 2024-05-01 --watch "ETA 2824-2" \\
      --note "Regulated to +2s/d"
  {PROGRAM} lume                  full lume comparison table
  {PROGRAM} lume BGW9             filter lume rows by name or type

Add --json to any command for machine-readable output.
Exit codes: 0 success, 2 usage/not-found/invalid input, 1 file or log error.
"""


def _add_common_flags(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--json",
        action="store_true",
        default=argparse.SUPPRESS,
        help="emit machine-readable JSON instead of a table",
    )
    parser.add_argument(
        "--no-color",
        action="store_true",
        default=argparse.SUPPRESS,
        help="disable the accent colour (also honours NO_COLOR)",
    )


def build_parser() -> BezelCueParser:
    parser = BezelCueParser(
        prog=PROGRAM,
        description=(
            "Offline watch reference: movement beat rates, a private service "
            "history log and a lume comparison table. Standard library only, "
            "no network."
        ),
        epilog=ROOT_EPILOG,
        formatter_class=_HelpFormatter,
    )
    parser.add_argument("--version", action="version", version=f"{PROGRAM} {VERSION}")
    parser.add_argument(
        "--no-color",
        action="store_true",
        help="disable the accent colour (also honours NO_COLOR)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="emit machine-readable JSON instead of a table",
    )

    subparsers = parser.add_subparsers(dest="command", metavar="{beat,service,lume}")

    beat_parser = subparsers.add_parser(
        "beat",
        help="movement beat rate reference (vph and Hz)",
        description=(
            "Print the movement beat rate table, or look one movement up by "
            "vph number or caliber name."
        ),
        formatter_class=_HelpFormatter,
        epilog=(
            f"examples:\n  {PROGRAM} beat\n  {PROGRAM} beat 21600\n"
            f'  {PROGRAM} beat "ETA 2824"\n'
        ),
    )
    beat_parser.add_argument(
        "query",
        nargs="?",
        metavar="RATE_OR_NAME",
        help="vph number (e.g. 21600) or a caliber/name fragment (e.g. 'ETA 2824')",
    )
    _add_common_flags(beat_parser)
    beat_parser.set_defaults(handler=cmd_beat)

    service_parser = subparsers.add_parser(
        "service",
        help="offline service history log",
        description=(
            f"Append to and list the private service log stored at {LOG_DISPLAY} "
            "in the current working directory."
        ),
        formatter_class=_HelpFormatter,
        epilog=(
            f"examples:\n"
            f'  {PROGRAM} service add --date 2024-05-01 --watch "ETA 2824-2" '
            f'--note "Regulated to +2s/d"\n'
            f"  {PROGRAM} service list\n"
        ),
    )
    _add_common_flags(service_parser)
    service_subparsers = service_parser.add_subparsers(
        dest="service_action", metavar="{add,list}"
    )
    service_parser.set_defaults(
        handler=cmd_service_usage,
        service_parser=service_parser,
    )

    add_parser = service_subparsers.add_parser(
        "add",
        help="append a service entry",
        description="Append one dated entry to the service log.",
    )
    add_parser.add_argument("--date", required=True, help="service date, YYYY-MM-DD")
    add_parser.add_argument("--watch", default=None, help="watch or caliber name (optional)")
    add_parser.add_argument("--note", required=True, help="what was done")
    _add_common_flags(add_parser)
    add_parser.set_defaults(handler=cmd_service_add)

    list_parser = service_subparsers.add_parser(
        "list",
        help="list service entries, newest first",
        description=f"List every entry in {LOG_DISPLAY}, newest first.",
    )
    _add_common_flags(list_parser)
    list_parser.set_defaults(handler=cmd_service_list)

    lume_parser = subparsers.add_parser(
        "lume",
        help="lume comparison table by type",
        description=(
            "Print the lume comparison table sorted by name, or filter it by "
            "lume name or type."
        ),
        formatter_class=_HelpFormatter,
        epilog=f"examples:\n  {PROGRAM} lume\n  {PROGRAM} lume BGW9\n",
    )
    lume_parser.add_argument(
        "query",
        nargs="?",
        metavar="NAME",
        help="lume name or type fragment (e.g. BGW9, Super-LumiNova)",
    )
    _add_common_flags(lume_parser)
    lume_parser.set_defaults(handler=cmd_lume)

    return parser


def _print_error(message: str) -> None:
    lines = message.splitlines() or [""]
    print(f"error: {lines[0]}", file=sys.stderr)
    for line in lines[1:]:
        print(line, file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    global _color_enabled

    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)

    _color_enabled = bool(
        sys.stdout.isatty()
        and not getattr(args, "no_color", False)
        and not os.environ.get("NO_COLOR")
        and os.environ.get("TERM", "") != "dumb"
    )

    handler = getattr(args, "handler", None)
    if handler is None:
        # Bare invocation: a CLI's usage block is the right answer, exit 0.
        print(parser.format_help().rstrip())
        return EXIT_OK

    try:
        return handler(args)
    except CliError as exc:
        _print_error(exc.message)
        return exc.exit_code
    except BrokenPipeError:
        # A closed pipe (`bezelcue beat | head`) is not an application error.
        return EXIT_OK
    except KeyboardInterrupt:
        print("interrupted", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
