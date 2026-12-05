# Using CaskProof

## Overview

This is **CaskProof** — a command-line tool. This document covers the surface area you can use, with copy-pasteable examples for each entry point. For setup, see `INSTALL.md`.

## Quickstart

```bash
this-tool --help
# or, if installed from source without symlink:
python -m CaskProof --help
```

## Commands

This CLI exposes **6** subcommands. Each was extracted from the source.

| Command | Source file |
|---------|-------------|
| `this-tool add` | `caskproof.py` |
| `this-tool calc` | `caskproof.py` |
| `this-tool export` | `caskproof.py` |
| `this-tool list` | `caskproof.py` |
| `this-tool log` | `caskproof.py` |
| `this-tool table` | `caskproof.py` |

### Per-command help

```bash
this-tool --help                # top-level help
this-tool add --help    # help for `add`
```

## Worked example

1. Verify the CLI is on your PATH: `which this-tool` (or run via `cargo run --`/`python -m`).
2. Show all subcommands: `this-tool --help`.
3. Try the first detected subcommand:

```bash
this-tool add --help
```

## Reference

### Entry points

_No explicit entry points declared in this project's manifests._

### Surface index (auto-extracted)

| Kind | Title | Source file |
|------|-------|-------------|
| command | `add` | `caskproof.py` |
| command | `calc` | `caskproof.py` |
| command | `export` | `caskproof.py` |
| command | `list` | `caskproof.py` |
| command | `log` | `caskproof.py` |
| command | `table` | `caskproof.py` |

## Next steps

- Read [INSTALL.md](./INSTALL.md) if anything in the Quickstart didn't work.
- Inspect `.env.example` for the full list of environment variables this project understands.
- See [README.md](./README.md) for the architecture diagram + feature list.
