# CaskProof — complete Full-stack app command-line tool example app

Want to run your own command-line tool without paying for SaaS? **CaskProof** is a free, Apache-2.0-licensed Full-stack app project that you can clone and self-host today. CaskProof is a single-file, standard-library-only Python command-line tool for people diluting and bottling spirit. Every CaskProof feature — every screen, every seed record — is here. [Open CaskProof on cenius.ai](https://cenius.ai/marketplace/p/caskproof?ref=gh&utm_campaign=caskproof-webapp) to modify it without writing code.


[![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE) ![Stack](https://img.shields.io/badge/Stack-Full--stack%20app-3b82f6) [![Built with cenius.ai](https://img.shields.io/badge/Built%20with-cenius.ai-8b5cf6)](https://cenius.ai)

[![Open in cenius.ai](https://img.shields.io/badge/▶%20Open%20%26%20edit%20in-cenius.ai-8b5cf6?style=for-the-badge)](https://cenius.ai/marketplace/p/caskproof?ref=gh&utm_campaign=caskproof-webapp)

> **▶ [Open & edit in cenius.ai](https://cenius.ai/marketplace/p/caskproof?ref=gh&utm_campaign=caskproof-webapp)** — one click to an editable workspace: describe changes in plain English, get an instant preview, one-click deploy and host. Modifications made on the platform come with full rebrand & relicense rights.

_Local clone? See [Quick start](#quick-start) below. cenius.ai is the zero-setup path._

## Demo

![CaskProof demo — command-line tool built with Full-stack app](.github/media/hero.gif)

📽 **[Watch the walkthrough](https://cenius.ai/marketplace/p/caskproof?ref=gh&utm_campaign=caskproof-webapp)** — plays on cenius.ai · [MP4 file](.github/media/demo.mp4)

## Screenshots

<img src=".github/media/shot-1.png" width="32%" alt="CaskProof command-line tool screenshot 1"/> <img src=".github/media/shot-2.png" width="32%" alt="CaskProof command-line tool screenshot 2"/>

## Quick start

```bash
./install.sh   # installs dependencies + seeds demo data
```

See [`INSTALL.md`](INSTALL.md) for full setup and usage instructions.

## Features

- Bundled spirit density table
- Dilution water calculator by ABV
- Bottling proof log and CSV export
- Dual ABV / US proof readout everywhere
- Input validation and stable exit codes
- Density table browsing

## Architecture

Folder layout: `tests/`. Run `./install.sh` once to install packages and populate demo data — the app is ready to use immediately after. Built in Full-stack app (22 files). Installation walkthrough: [`INSTALL.md`](INSTALL.md).

## Usage guide

### Overview

This is **CaskProof** — a command-line tool. This document covers the surface area you can use, with copy-pasteable examples for each entry point. For setup, see `INSTALL.md`.

### Quickstart

```bash
this-tool --help
## or, if installed from source without symlink:
python -m CaskProof --help
```

### Commands

This CLI exposes **6** subcommands. Each was extracted from the source.

| Command | Source file |
|---------|-------------|
| `this-tool add` | `caskproof.py` |
| `this-tool calc` | `caskproof.py` |
| `this-tool export` | `caskproof.py` |
| `this-tool list` | `caskproof.py` |
| `this-tool log` | `caskproof.py` |
| `this-tool table` | `caskproof.py` |

#### Per-command help

```bash
this-tool --help                # top-level help
this-tool add --help    # help for `add`
```

### Worked example

1. Verify the CLI is on your PATH: `which this-tool` (or run via `cargo run --`/`python -m`).
2. Show all subcommands: `this-tool --help`.
3. Try the first detected subcommand:

```bash
this-tool add --help
```

### Reference

#### Entry points

_No explicit entry points declared in this project's manifests._

#### Surface index (auto-extracted)

| Kind | Title | Source file |
|------|-------|-------------|
| command | `add` | `caskproof.py` |
| command | `calc` | `caskproof.py` |
| command | `export` | `caskproof.py` |
| command | `list` | `caskproof.py` |
| command | `log` | `caskproof.py` |
| command | `table` | `caskproof.py` |

### Next steps

_Full guide: [`USAGE.md`](USAGE.md)_

## FAQ

### How do I run CaskProof on my own server?

`git clone` + `./install.sh` gets you a running instance — the install script provisions dependencies and demo data. Full steps live in [`INSTALL.md`](INSTALL.md); nothing external is needed to try it.

### Is CaskProof editable without a developer?

Describe what you want changed on [cenius.ai](https://cenius.ai/marketplace/p/caskproof?ref=gh&utm_campaign=caskproof-webapp) — no code editing needed; the platform produces a fresh build you can download and deploy.

### What technologies are in CaskProof's stack?

CaskProof is a Full-stack app application — and this repository holds the complete, runnable source, not a stripped-down sample. Highlights include bundled spirit density table.

### What license does CaskProof use?

Confirmed free for commercial use — MIT terms let you incorporate, resell, or ship it in any product. [LICENSE](LICENSE).

### Can I remove the CaskProof name and use my own?

Yes. You can edit the source directly under the MIT license, or [remix it on cenius.ai](https://cenius.ai/marketplace/p/caskproof?ref=gh&utm_campaign=caskproof-webapp) — the platform route grants full rebrand and relicense rights over your derivative.

## License & rebranding

Released under the [Apache License 2.0](LICENSE) (© 2026 Cenius AI) — free for personal and commercial use. The Cenius name/logo are trademarks (see NOTICE).

**Need a customized version?** [Remix this app on cenius.ai](https://cenius.ai/marketplace/p/caskproof?ref=gh&utm_campaign=caskproof-webapp) — modifications made on the platform come with **full rebrand & relicense rights** over your derivative.

## Built with cenius.ai

This entire application — code, design, seeded demo data — was generated on **[cenius.ai](https://cenius.ai)** from a plain-English description.

- 🚀 [Build your own app on cenius.ai](https://cenius.ai)
- 🎛️ [Remix CaskProof on the marketplace](https://cenius.ai/marketplace/p/caskproof?ref=gh&utm_campaign=caskproof-webapp) — open it in a workspace, prompt for changes, and ship your own version.

More open-source apps: [the Cenius-ai catalog](https://github.com/Cenius-ai) · [showcase index](https://github.com/Cenius-ai/showcase)
