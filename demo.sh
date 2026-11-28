#!/usr/bin/env bash
# BezelCue end-to-end demo.
#
# Runs every command (including the error paths) against a throwaway working
# directory, prints the real output, and cleans up after itself. Nothing here
# is interactive and nothing touches the network.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
PYTHON="${PYTHON:-python3}"
CLI="$ROOT/bezelcue.py"
WORKDIR="$(mktemp -d)"
trap 'rm -rf "$WORKDIR"' EXIT

cd "$WORKDIR"

banner() {
  printf '\n=== bezelcue %s ===\n' "$*"
}

run() {
  banner "$*"
  "$PYTHON" "$CLI" "$@"
}

show_result() {
  banner "$*"
  set +e
  "$PYTHON" "$CLI" "$@"
  local code=$?
  set -e
  printf '(exit %d)\n' "$code"
}

printf 'BezelCue demo - offline movement rates, service history and lume table\n'
printf 'Scratch working directory: %s\n' "$WORKDIR"

run --version
run --help
run beat
run beat 21600
run beat 28800
run beat "ETA 2824"
show_result beat 11111
show_result beat notacaliber
run lume
run lume BGW9
run lume "Super-LumiNova"
show_result lume Unknown
run service list --json
run service add --date 2023-11-02 --watch "Seiko 6R15" \
  --note "Full service: new mainspring, gasket set, case clean and bracelet refinish."
run service add --date 2024-02-14 --watch "Rolex 3135" \
  --note "Regulated to +2 s/d; hands re-lumed with BGW9."
run service add --date 2024-05-01 \
  --note "Dropped off a Vostok 2415 for a crown replacement."
run service list
run service list --json
show_result service add --date 2024-02-30 --note "Impossible date"

banner "cat bezelcue_service_log.json"
cat bezelcue_service_log.json

printf '\n=== corrupt log handling (scratch copy) ===\n'
SCRATCH="$(mktemp -d)"
printf 'this is not json' >"$SCRATCH/bezelcue_service_log.json"
set +e
(cd "$SCRATCH" && "$PYTHON" "$CLI" service list)
CODE=$?
set -e
printf '(exit %d)\n' "$CODE"
rm -rf "$SCRATCH"

printf '\nDemo complete. BezelCue uses only the Python standard library and never\n'
printf 'touches the network; the only file it writes is ./bezelcue_service_log.json.\n'
