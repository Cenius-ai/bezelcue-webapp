#!/usr/bin/env bash
# BezelCue setup.
#
# BezelCue has no third-party dependencies: it is one file that imports only
# the Python standard library. This script therefore installs nothing, it just
# verifies the interpreter, byte-compiles the tool, runs the test suite and
# prints the next command. It never starts anything long-running and it is safe
# to run repeatedly.
set -euo pipefail

cd "$(dirname "$0")"

PYTHON="${PYTHON:-python3}"

if ! command -v "$PYTHON" >/dev/null 2>&1; then
  printf 'error: %s was not found on PATH. Install Python 3.9 or newer.\n' "$PYTHON" >&2
  exit 1
fi

if ! "$PYTHON" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)'; then
  printf 'error: Python 3.9 or newer is required (found %s).\n' "$("$PYTHON" -V 2>&1)" >&2
  exit 1
fi

printf 'Using %s\n' "$("$PYTHON" -V 2>&1)"

printf 'No third-party packages to install (standard library only).\n'

printf 'Checking that bezelcue.py compiles...\n'
"$PYTHON" -m py_compile bezelcue.py

printf 'Checking that bezelcue imports cleanly...\n'
"$PYTHON" -c 'import bezelcue; assert bezelcue.MOVEMENTS and bezelcue.LUME_TYPES'

printf 'Running the test suite...\n'
"$PYTHON" -m unittest discover -s tests

printf '\nSetup complete.\n'
printf 'Try it:\n'
printf '  %s bezelcue.py --help\n' "$PYTHON"
printf '  %s bezelcue.py beat 21600\n' "$PYTHON"
printf '  bash demo.sh        # full end-to-end demo in a scratch directory\n'
