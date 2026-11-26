# AGENTS.md

## What this is

`cf-warp-49` converts wgcf-generated WireGuard profiles (`*.conf`) into a mihomo `proxies:` fragment. It parses `[Interface]` / `[Peer]` sections, maps them to mihomo WireGuard fields, and writes one YAML file containing only the `proxies:` list.

It does not register WARP devices, manage accounts, or emit a full mihomo config.

## Stack & Run

- Python >= 3.14, managed with `uv` (`uv.lock`, `uv add`, `uv run`).
- Runtime dependency: `pyyaml >= 6.0.4`.
- Dev dependency: `pytest >= 9.2.0`.
- Build backend: `hatchling`; console script `cf-warp = cf_warp_49.cli:main`.
- Lint/format: `ruff` (not a project dependency).

```bash
uv sync
uv run cf-warp 1wgcf-profile.conf -o warp.yaml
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
  cli.py       argparse entry point, name derivation, atomic 0600 write
tests/
  conftest.py     synthetic profile fixture (no real keys)
  test_wgconf.py  parser and validation tests
  test_mihomo.py  YAML mapping tests
  test_cli.py     CLI, permissions, error-path tests
```

## Conventions

- Use `uv` only; never pip or global installs.
- Keep the src layout and the `cf_warp_49` package name.
- Parser returns frozen dataclasses; all YAML construction stays in `mihomo.py`.
- Raise `ProfileError` for invalid profile content; the CLI catches it, prints `cf-warp: 错误: ...` to stderr, and returns 1. argparse usage errors exit 2.
- Render with `yaml.safe_dump(..., sort_keys=False, default_flow_style=None)`.
- Write output with a temp file in the destination directory, `chmod 0600`, then `os.replace`. Never print config content to stdout.
- Tests must be offline and use synthetic keys only.

## Tasks

- Add a profile field mapping: extend `Profile` / `Peer` in `wgconf.py`, populate it in `parse_profile` / `_parse_peer`, render it in `_build_proxy` / `_build_peer`, add parser and YAML tests, and update the mapping table in `README.md`.
- Add a CLI option: add the argparse argument in `cli.py`, validate combinations before reading files, add a `test_cli.py` case, and update `README.md` / `AGENTS.md`.
- Support a new section or key: update the parser with a line-numbered `ProfileError`, add tests, and document ignored vs mapped keys.
- After changes run `ruff check src tests`, `ruff format --check src tests`, and `uv run pytest`.

## Traps

- Never commit real private keys, `*.conf` profiles, or generated YAML. `.gitignore` covers `*.conf` and `warp*.yaml`, not every output name.
- `ip` is required by mihomo; a profile whose `Address` has no IPv4 entry is rejected.
- Unbracketed IPv6 endpoints are ambiguous and rejected; require `[addr]:port`.
- `dns` is emitted together with `remote-dns-resolve: true`, because mihomo ignores `dns` otherwise.
- Unknown profile keys are ignored; `ListenPort` has no mihomo equivalent.
- Multiple `[Peer]` sections switch to the `peers:` list form; top-level `server` / `port` / `public-key` must then be omitted.
- Keep the output to a `proxies:` fragment only; no proxy groups, rules, or full config.
- The version appears in `pyproject.toml`, `src/cf_warp_49/__init__.py`, and `uv.lock`; run `uv sync` after changing it.
