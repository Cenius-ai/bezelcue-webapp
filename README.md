# BezelCue — complete Full-stack app command-line tool example app

Need a self-hosted command-line tool? **BezelCue** is the open-source answer: a Full-stack app project you can clone, run, and own. BezelCue is a single-file, standard-library-only Python CLI that gives watch enthusiasts three offline reference tools: a watch movement beat-rate lookup (with vph-to-Hz conversion), a local service-history log persis…. Every BezelCue line of code is here — no stripped demo, no paywalled features. Apache-2.0-licensed; [remix BezelCue on cenius.ai](https://cenius.ai/marketplace/p/bezelcue?ref=gh&utm_campaign=bezelcue-webapp) for a bespoke custom version.


[![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE) ![Stack](https://img.shields.io/badge/Stack-Full--stack%20app-3b82f6) [![Built with cenius.ai](https://img.shields.io/badge/Built%20with-cenius.ai-8b5cf6)](https://cenius.ai)

[![Open in cenius.ai](https://img.shields.io/badge/▶%20Open%20%26%20edit%20in-cenius.ai-8b5cf6?style=for-the-badge)](https://cenius.ai/marketplace/p/bezelcue?ref=gh&utm_campaign=bezelcue-webapp)

> **▶ [Open & edit in cenius.ai](https://cenius.ai/marketplace/p/bezelcue?ref=gh&utm_campaign=bezelcue-webapp)** — one click to an editable workspace: describe changes in plain English, get an instant preview, one-click deploy and host. Modifications made on the platform come with full rebrand & relicense rights.

_Local clone? See [Quick start](#quick-start) below. cenius.ai is the zero-setup path._

## Demo

![BezelCue demo — command-line tool built with Full-stack app](.github/media/hero.gif)

▶ **[Watch the full demo video](https://cenius.ai/marketplace/p/bezelcue?ref=gh&utm_campaign=bezelcue-webapp)** — the complete walkthrough, playing on the project's cenius.ai page · [MP4 file](.github/media/demo.mp4)

## Screenshots

<img src=".github/media/shot-1.png" width="32%" alt="BezelCue command-line tool screenshot 1"/> <img src=".github/media/shot-2.png" width="32%" alt="BezelCue command-line tool screenshot 2"/>

## Features

- Watch movement beat rate reference
- Offline service history log
- Lume comparison table by type

## Architecture

Everything runs out of the box: a Full-stack app codebase (11 files). `install.sh` takes care of packages and initial data in a single pass; nothing else is required before launching. Top-level layout: `tests/`. Installation walkthrough: [`INSTALL.md`](INSTALL.md).

## Quick start

```bash
./install.sh   # installs dependencies + seeds demo data
```

See [`INSTALL.md`](INSTALL.md) for full setup and usage instructions.

## Usage guide

All examples assume you are in the project directory and run the tool as
`python3 bezelcue.py` (or as `bezelcue` if you symlinked it onto your PATH).

### 1. "What rate does this movement beat at?"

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

### 2. "What did I last have done to this watch?"

Append an entry. `--watch` is optional; the note is free text, so write
whatever you would write in your paper book.

_Full guide: [`USAGE.md`](USAGE.md)_

## FAQ

### What does it take to self-host BezelCue?

`git clone` + `./install.sh` gets you a running instance — the install script provisions dependencies and demo data. Full steps live in [`INSTALL.md`](INSTALL.md); nothing external is needed to try it.

### How is BezelCue built technically?

Full-stack app end-to-end. Every file you need to run the app is here in this repository — code, configuration, seed data. Highlights include watch movement beat rate reference.

### Is BezelCue editable without a developer?

Describe what you want changed on [cenius.ai](https://cenius.ai/marketplace/p/bezelcue?ref=gh&utm_campaign=bezelcue-webapp) — no code editing needed; the platform produces a fresh build you can download and deploy.

### Can I remove the BezelCue name and use my own?

Yes. You can edit the source directly under the MIT license, or [remix it on cenius.ai](https://cenius.ai/marketplace/p/bezelcue?ref=gh&utm_campaign=bezelcue-webapp) — the platform route grants full rebrand and relicense rights over your derivative.

### Can I use BezelCue in a commercial project?

Yes — it ships under the Apache-2.0 license, which permits commercial use, modification and redistribution. The full text is in [LICENSE](LICENSE).

## License & rebranding

Released under the [Apache License 2.0](LICENSE) (© 2026 Cenius AI) — free for personal and commercial use. The Cenius name/logo are trademarks (see NOTICE).

**Need a customized version?** [Remix this app on cenius.ai](https://cenius.ai/marketplace/p/bezelcue?ref=gh&utm_campaign=bezelcue-webapp) — modifications made on the platform come with **full rebrand & relicense rights** over your derivative.

## Built with cenius.ai

This entire application — code, design, seeded demo data — was generated on **[cenius.ai](https://cenius.ai)** from a plain-English description.

- 🚀 [Build your own app on cenius.ai](https://cenius.ai)
- 🎛️ [Remix BezelCue on the marketplace](https://cenius.ai/marketplace/p/bezelcue?ref=gh&utm_campaign=bezelcue-webapp) — open it in a workspace, prompt for changes, and ship your own version.

More open-source apps: [the Cenius-ai catalog](https://github.com/Cenius-ai) · [showcase index](https://github.com/Cenius-ai/showcase)
