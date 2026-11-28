# BezelCue usage walkthroughs

All examples assume you are in the project directory and run the tool as
`python3 bezelcue.py` (or as `bezelcue` if you symlinked it onto your PATH).

## 1. "What rate does this movement beat at?"

You are at the bench with a loose movement and no phone signal.

```bash
$ python3 bezelcue.py beat "ETA 2824"
Name          vph    Hz
----------  -----  ----
ETA 2824-2  28800  4.00
1 movement matching "ETA 2824".
```

Look a rate up directly when you already know the vph from the spec sheet:

```bash
$ python3 bezelcue.py beat 21600
Name            vph    Hz
------------  -----  ----
ETA 6497-1    21600  3.00
Miyota 8215   21600  3.00
Nomos Alpha   21600  3.00
Omega 1861    21600  3.00
Orient F6922  21600  3.00
Peseux 7001   21600  3.00
Seiko 4R36    21600  3.00
Seiko 6R15    21600  3.00
Seiko 7S26    21600  3.00
9 movements at 21600 vph (3.00 Hz).
```

No argument prints the whole reference (24 movements, sorted by name):

```bash
python3 bezelcue.py beat
```

Mistype a rate and BezelCue tells you what does exist instead:

```bash
$ python3 bezelcue.py beat 11111
error: no movement found for "11111".
Nearest known rates: 18000 (2.50 Hz), 19800 (2.75 Hz), 21600 (3.00 Hz)
Run `bezelcue beat` with no argument to list all 24 movements.
$ echo $?
2
```

## 2. "What did I last have done to this watch?"

Append an entry. `--watch` is optional; the note is free text, so write
whatever you would write in your paper book.

```bash
$ python3 bezelcue.py service add --date 2024-05-01 --watch "ETA 2824-2" \
    --note "Regulated to +2s/d"
Saved service entry for 2024-05-01 to ./bezelcue_service_log.json (1 entry).
  ETA 2824-2: Regulated to +2s/d
```

Read the history back — newest first, with a count footer:

```bash
$ python3 bezelcue.py service list
Date       | Watch      | Note
-----------+------------+-------------------------------------------------------
2024-05-01 | ETA 2824-2 | Regulated to +2s/d
2023-11-02 | -          | New mainspring, gasket set and a full case clean;
           |            | hands relumed with BGW9 and the crystal replaced.
2 entries in ./bezelcue_service_log.json (newest first).
```

Long notes wrap inside the Note column instead of breaking the alignment.
The file is rewritten atomically (staged in the system temp directory, then
renamed), so `bezelcue_service_log.json` is the only file that ever appears in
your working directory.

Before your first entry:

```bash
$ python3 bezelcue.py service list
No service history yet at ./bezelcue_service_log.json
Add the first entry with:
  bezelcue service add --date YYYY-MM-DD --note "..."
```

Rejected input never appends anything and never shows a traceback:

```bash
$ python3 bezelcue.py service add --date 2024-02-30 --note "x"
error: "2024-02-30" is not a real calendar date; use YYYY-MM-DD (for example 2024-05-01). Nothing was saved.
$ echo $?
2
```

A log you broke by hand-editing is reported, not overwritten:

```bash
$ printf 'not json' > bezelcue_service_log.json
$ python3 bezelcue.py service list
error: ./bezelcue_service_log.json cannot be read as a service log (invalid JSON at line 1). Fix the file by hand or remove it to start a new log.
$ echo $?
1
```

## 3. "How do these lume types compare?"

```bash
$ python3 bezelcue.py lume
Name           Type                  Brightness  Glow (h)  Color
-------------  --------------------  ----------  --------  -----
BGW9           Swiss Super-LumiNova          92       8.0  blue
C1             Swiss Super-LumiNova          78       5.5  green
C3             Swiss Super-LumiNova          85       6.5  green
C5             Swiss Super-LumiNova          72       5.0  green
C7             Swiss Super-LumiNova          64       4.0  green
C9             Swiss Super-LumiNova          54       3.0  green
Grade A        LumiNova                      58       3.5  green
Grade X1       LumiNova                      96      10.0  blue
LumiBrite      Seiko                         88       7.5  green
LumiBrite Pro  Seiko                         94       9.0  blue
10 lume types. Brightness is 0-100 relative; glow is hours at full charge.
```

Filter by lume name or by family:

```bash
python3 bezelcue.py lume BGW9
python3 bezelcue.py lume "Super-LumiNova"
```

An unknown name lists what is available and exits 2:

```bash
$ python3 bezelcue.py lume Unknown
error: no lume type found for "Unknown".
Available lume types: BGW9, C1, C3, C5, C7, C9, Grade A, Grade X1, LumiBrite, LumiBrite Pro
Run `bezelcue lume` with no argument to list the full comparison table.
```

## 4. Scripting it

Every command accepts `--json` and writes results to stdout:

```bash
$ python3 bezelcue.py beat 21600 --json
{
  "query": "21600",
  "matched_by": "rate",
  "count": 9,
  "movements": [
    {"name": "ETA 6497-1", "vph": 21600, "hz": 3.0},
    ...
  ]
}
```

```bash
$ python3 bezelcue.py service list --json
{
  "file": "./bezelcue_service_log.json",
  "exists": true,
  "count": 2,
  "entries": [...]
}
```

Exit codes make the results scriptable: `0` success, `2` usage/not-found/invalid
input, `1` file or log error. Errors always go to stderr, so
`bezelcue.py beat --json | jq .` is safe.

Handy one-liners:

```bash
# Every movement that beats at 4 Hz
python3 bezelcue.py beat 28800 --json | python3 -c 'import json,sys;print("\n".join(m["name"] for m in json.load(sys.stdin)["movements"]))'

# The five most recent services, compactly
python3 bezelcue.py service list --json | python3 -c 'import json,sys;[print(e["date"], e["watch"] or "-", e["note"]) for e in json.load(sys.stdin)["entries"][:5]]'
```

## 5. Colour output

On a real terminal the table header and separators use the single accent colour
(`#008d9d`). Colour is automatically off when stdout is not a TTY; it is also
disabled by `NO_COLOR=1`, `TERM=dumb` or `--no-color`.
