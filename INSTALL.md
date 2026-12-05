# Installing CaskProof

CaskProof has no dependencies and no build step. Setup verifies the interpreter
and the bundled data, then exits.

## Prerequisites

| Requirement | Notes |
| --- | --- |
| Python 3.9 or newer (`python3`) | System interpreter is fine. No virtualenv, no `pip` package installs, no compilers. |
| A POSIX shell (`bash`) | Only for `install.sh` / `demo.sh`. The tool itself is pure Python and runs on any OS. |

Nothing else is needed: no database, no server, no network access, no
environment variables, no config file.

## Step 1 — set up (checks the interpreter and the bundled table)

```bash
bash install.sh
```

The script:

1. confirms `python3` is present and at least 3.9;
2. records that `requirements.txt` declares no third-party packages;
3. byte-compiles `caskproof.py` and imports it, asserting the 96-row density
   table and the `proof = 2 × ABV` helper;
4. prints the next command and **exits** — it never starts a long-lived process.

It is idempotent: run it as often as you like. Expected last lines:

```
CaskProof 1.0.0 verified: 96-row density table at 20 °C, proof = 2 x ABV
Setup complete. Try: python3 caskproof.py --help
```

## Step 2 — run it

CaskProof is a command you invoke per dilution; there is no server to start.

```bash
python3 caskproof.py --help
python3 caskproof.py calc --vol 750 --abv 62 --target 40
```

`python3 cli.py ...` is an equivalent alias if your tooling looks for `cli.py`.

## Step 3 — prove it works

```bash
bash demo.sh                            # full non-interactive walkthrough
python3 -m unittest discover -s tests   # 35 smoke tests
```

## Step 4 — nothing to seed

The proof log starts empty by design and stores only what you add: there is no
seed step, and the tool never writes outside `~/.caskproof/` (or the path you
pass with `--log`) plus the CSV you ask it to export.

## Uninstall

```bash
rm -rf ~/.caskproof     # deletes the proof log — export a CSV first if you need it
rm caskproof.py
```

## Troubleshooting

| Symptom | Cause / fix |
| --- | --- |
| `error: --vol must be a number between 1 and 10000000 (got '1,000')` | Thousands separators and blanks are rejected on purpose. Write `1000`. |
| `error: --target 70.00 %ABV is above the source 62.00 %ABV — water cannot raise proof` | Adding water only lowers strength; check the two flags. |
| `error: could not write /path/x.csv: No such file or directory` | The output directory does not exist. CaskProof does not create directories for `--out`; `mkdir -p` it first. |
| `error: /path/log.jsonl: line 3 is not valid JSON` | The log file was edited by hand and a line is broken. Fix or remove that line; the tool refuses to guess. |
| Exit code `2` with a usage block | A flag is missing or misspelled: `python3 caskproof.py <command> --help`. |
