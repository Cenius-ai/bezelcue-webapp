# Installing and running BezelCue

BezelCue is a single Python file that uses only the standard library, so there
is nothing to download, compile or install.

## 1. Prerequisites

| Requirement | Notes |
| --- | --- |
| Python 3.9 or newer | `python3 --version`. No venv required. |
| A writable working directory | The service log is written to `./bezelcue_service_log.json` in whatever directory you run the tool from. |

There is no package manager step: `requirements.txt` is intentionally empty
(stdlib only), so `pip` is never needed.

## 2. Get the files

Unpack the delivered archive anywhere:

```bash
tar -xzf bezelcue.tar.gz
cd bezelcue
```

## 3. Run the setup check (one command, then it exits)

```bash
bash install.sh
```

This verifies the interpreter version, byte-compiles `bezelcue.py`, imports it
once as a self-check and runs the test suite. It installs no system packages,
starts no server and is safe to re-run.

## 4. Use it

```bash
python3 bezelcue.py --help
python3 bezelcue.py beat 21600
python3 bezelcue.py service add --date 2024-05-01 --watch "ETA 2824-2" --note "Regulated to +2s/d"
python3 bezelcue.py service list
python3 bezelcue.py lume BGW9
```

Optional: put it on your PATH as a command.

```bash
mkdir -p ~/.local/bin
ln -sf "$PWD/bezelcue.py" ~/.local/bin/bezelcue
chmod +x bezelcue.py
bezelcue beat
```

## 5. Where your data lives

Only one file is ever written:

```
./bezelcue_service_log.json
```

It is UTF-8 JSON, human-readable and hand-editable, and it is written
atomically: the new content is staged in the system temp directory
(`$TMPDIR`, normally `/tmp`) and renamed into place, so a crash cannot
truncate it and no scratch file is ever created next to it. Delete it to
start a fresh history.

## 6. Run the demo and the tests

```bash
bash demo.sh                            # non-interactive end-to-end demo
python3 -m unittest discover -s tests   # 43 tests, standard library only
```

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| `error: ... cannot be read as a service log` and exit 1 | The log file is not valid JSON. Fix it by hand, or move/delete it to start a fresh log. BezelCue refuses to overwrite an unreadable log. |
| `error: could not write ./bezelcue_service_log.json` and exit 1 | The current directory is not writable. Run BezelCue from a directory you own. |
| `error: "..." is not a real calendar date` and exit 2 | `--date` must be a real ISO date, `YYYY-MM-DD`. |
| ANSI colour codes in piped output | Set `NO_COLOR=1` or pass `--no-color`; colour is already off when stdout is not a TTY. |

## Uninstalling

Delete the `bezelcue.py` file (and any symlink you created). Nothing else is
installed, and no system state is touched beyond the log file you own.
