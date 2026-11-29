# AGENTS.md

## What this is

`cf-warp-49` converts wgcf-generated WireGuard profiles (`*.conf`) into a mihomo `proxies:` fragment. It parses `[Interface]` / `[Peer]` sections, maps them to mihomo WireGuard fields, and writes one YAML file containing only the `proxies:` list.

The `allinone` subcommand orchestrates an external `wgcf` binary found on `PATH` (register -> generate -> convert). The package never implements registration itself; every network operation is delegated to `wgcf`.

## Stack & Run

- Python >= 3.14, managed with `uv` (`uv.lock`, `uv add`, `uv run`).
- Runtime dependency: `pyyaml >= 6.0.4`.
- Dev dependency: `pytest >= 9.2.0`.
- Build backend: `hatchling`; console script `cf-warp = cf_warp_49.cli:main`.
- Lint/format: `ruff` (not a project dependency).
- `allinone` additionally requires the external `wgcf` binary on `PATH`; it is not a Python dependency.

```bash
uv sync
uv run cf-warp 1wgcf-profile.conf -o warp.yaml
uv run cf-warp allinone hk1        # requires wgcf on PATH
uv run cf-warp allinone /tmp/cf1   # path form; last segment is the node name
ruff check src tests
ruff format --check src tests
uv run pytest
```

## Layout

```text
src/cf_warp_49/
  __init__.py  package version
  wgconf.py    INI parser -> Profile / Peer dataclasses; raises ProfileError
  mihomo.py    dataclasses -> proxies dict -> YAML via yaml.safe_dump
  cli.py       argv dispatch, convert and allinone subcommands, atomic 0600 write
tests/
  conftest.py        synthetic profile fixture (no real keys)
  test_wgconf.py     parser and validation tests
  test_mihomo.py     YAML mapping tests
  test_cli.py        convert CLI, permissions, error-path tests
  test_allinone.py   allinone tests; a fake `wgcf` shell script is prepended to PATH
```

## Conventions

- Use `uv` only; never pip or global installs.
- Keep the src layout and the `cf_warp_49` package name.
- Parser returns frozen dataclasses; all YAML construction stays in `mihomo.py`.
- Raise `ProfileError` for invalid profile content; the CLI catches it, prints `cf-warp: 错误: ...` to stderr, and returns 1. argparse usage errors exit 2.
- Render with `yaml.safe_dump(..., sort_keys=False, default_flow_style=None)`.
- Write output with a temp file in the destination directory, `chmod 0600`, then `os.replace`. Never print config content to stdout.
- Tests must be offline and use synthetic keys only.
- CLI dispatch is positional: `argv[0] == "allinone"` selects the allinone parser, otherwise the original convert parser runs unchanged. Do not replace this with plain subparsers that would break `cf-warp PROFILE -o FILE`.
- `allinone` resolves `NAME` as a folder path: a relative path is joined to the current working directory, an absolute path is used as-is, and missing parents are created with `mkdir(parents=True)`. The last segment (`folder.name`) becomes the node name and the YAML filename.
- `allinone` runs `wgcf register --accept-tos` and `wgcf generate` via `subprocess.run(..., check=False, cwd=folder)`, lets wgcf stdout/stderr pass through, and turns a non-zero exit code into `_AllinoneError`.
- On any `allinone` failure after the folder is created, remove the target folder with `shutil.rmtree`; parents created by `mkdir(parents=True)` are left in place. If removal fails, print the path and tell the user to delete it manually.
- `allinone` chmods `wgcf-account.toml` and `wgcf-profile.conf` to 0600 before conversion.

## Tasks

- Add a profile field mapping: extend `Profile` / `Peer` in `wgconf.py`, populate it in `parse_profile` / `_parse_peer`, render it in `_build_proxy` / `_build_peer`, add parser and YAML tests, and update the mapping table in `README.md`.
- Add a CLI option: add the argparse argument in `cli.py`, validate combinations before reading files, add a `test_cli.py` case, and update `README.md` / `AGENTS.md`.
- Support a new section or key: update the parser with a line-numbered `ProfileError`, add tests, and document ignored vs mapped keys.
- Change `allinone`: keep path validation in `_is_valid_folder_path`, the wgcf invocation in `_run_wgcf`, and failure cleanup in `_remove_folder`; extend `test_allinone.py` through the fake wgcf script's `FAKE_WGCF_*` environment switches instead of calling real wgcf.
- After changes run `ruff check src tests`, `ruff format --check src tests`, and `uv run pytest`.

## Traps

- Never commit real private keys, `*.conf` profiles, or generated YAML. `.gitignore` covers `*.conf` and `warp*.yaml`; allinone outputs (`NAME.yaml`, `wgcf-account.toml`) are not ignored.
- `ip` is required by mihomo; a profile whose `Address` has no IPv4 entry is rejected.
- Unbracketed IPv6 endpoints are ambiguous and rejected; require `[addr]:port`.
- `dns` is emitted together with `remote-dns-resolve: true`, because mihomo ignores `dns` otherwise.
- Unknown profile keys are ignored; `ListenPort` has no mihomo equivalent.
- Multiple `[Peer]` sections switch to the `peers:` list form; top-level `server` / `port` / `public-key` must then be omitted.
- Keep the output to a `proxies:` fragment only; no proxy groups, rules, or full config.
- `allinone` refuses to reuse an existing folder and has no resume mode. Any mid-run failure deletes the target folder, including a successfully registered account; `wgcf-account.toml` is the only way to keep the same WARP identity.
- `allinone` validates only the final path segment: it must be non-empty, not `.` or `..`, and must not start with `-`. A `\` anywhere in the argument is rejected; `/` is a valid separator. Unicode and spaces are allowed.
- `allinone` is a reserved first positional argument. A profile literally named `allinone` must be passed as `./allinone` to reach the convert parser; there is no other escape hatch.
- Ctrl+C / `KeyboardInterrupt` during `allinone` is not caught: the partially built folder stays on disk and must be removed manually.
- The version appears in `pyproject.toml`, `src/cf_warp_49/__init__.py`, and `uv.lock`; run `uv sync` after changing it.
