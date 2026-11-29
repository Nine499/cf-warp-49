import os
import stat

import pytest
import yaml

from cf_warp_49.cli import main

FAKE_WGCF = """\
#!/bin/sh
set -u
if [ -n "${FAKE_WGCF_LOG:-}" ]; then
  printf '%s|%s\\n' "$(pwd)" "$*" >> "$FAKE_WGCF_LOG"
fi
case "${1:-}" in
  register)
    if [ "${FAKE_WGCF_REGISTER_FAIL:-}" = "1" ]; then
      exit 1
    fi
    printf 'device_id = "fake"\\n' > wgcf-account.toml
    ;;
  generate)
    if [ "${FAKE_WGCF_GENERATE_FAIL:-}" = "1" ]; then
      exit 1
    fi
    if [ "${FAKE_WGCF_SKIP_PROFILE:-}" != "1" ]; then
      printf '%s' "${FAKE_WGCF_PROFILE:-}" > wgcf-profile.conf
    fi
    ;;
  *)
    exit 2
    ;;
esac
"""


@pytest.fixture
def workdir(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    return tmp_path


@pytest.fixture
def fake_wgcf(tmp_path, monkeypatch, sample_profile):
    bin_dir = tmp_path / "fake-bin"
    bin_dir.mkdir()
    executable = bin_dir / "wgcf"
    executable.write_text(FAKE_WGCF, encoding="utf-8")
    executable.chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("FAKE_WGCF_PROFILE", sample_profile)
    monkeypatch.setenv("FAKE_WGCF_LOG", os.fspath(tmp_path / "wgcf.log"))
    return executable


def test_allinone_registers_generates_and_converts(workdir, fake_wgcf, capsys):
    assert main(["allinone", "hk1"]) == 0

    folder = workdir / "hk1"
    account = folder / "wgcf-account.toml"
    conf = folder / "wgcf-profile.conf"
    output = folder / "hk1.yaml"

    for path in (account, conf, output):
        assert path.is_file()
        assert stat.S_IMODE(path.stat().st_mode) == 0o600

    proxies = yaml.safe_load(output.read_text(encoding="utf-8"))["proxies"]
    assert [proxy["name"] for proxy in proxies] == ["hk1"]
    assert proxies[0]["private-key"] == "test-private-key"
    assert proxies[0]["remote-dns-resolve"] is True

    log = (workdir / "wgcf.log").read_text(encoding="utf-8").splitlines()
    assert log == [f"{folder}|register --accept-tos", f"{folder}|generate"]

    captured = capsys.readouterr()
    assert "test-private-key" not in captured.out
    assert "test-private-key" not in captured.err


def test_allinone_accepts_unicode_name(workdir, fake_wgcf):
    assert main(["allinone", "香港 1"]) == 0

    output = workdir / "香港 1" / "香港 1.yaml"
    proxies = yaml.safe_load(output.read_text(encoding="utf-8"))["proxies"]
    assert [proxy["name"] for proxy in proxies] == ["香港 1"]


def test_allinone_accepts_absolute_path(workdir, fake_wgcf):
    target = workdir / "nested" / "cf1"
    assert not target.parent.exists()

    assert main(["allinone", str(target)]) == 0

    output = target / "cf1.yaml"
    proxies = yaml.safe_load(output.read_text(encoding="utf-8"))["proxies"]
    assert [proxy["name"] for proxy in proxies] == ["cf1"]

    log = (workdir / "wgcf.log").read_text(encoding="utf-8").splitlines()
    assert log == [f"{target}|register --accept-tos", f"{target}|generate"]


def test_allinone_accepts_relative_nested_path(workdir, fake_wgcf):
    assert main(["allinone", "nested/cf1"]) == 0

    output = workdir / "nested" / "cf1" / "cf1.yaml"
    proxies = yaml.safe_load(output.read_text(encoding="utf-8"))["proxies"]
    assert [proxy["name"] for proxy in proxies] == ["cf1"]


def test_allinone_fails_when_wgcf_missing(workdir, monkeypatch, capsys):
    monkeypatch.setenv("PATH", os.fspath(workdir / "empty-bin"))
    assert main(["allinone", "hk1"]) == 1

    captured = capsys.readouterr()
    assert "wgcf" in captured.err
    assert "https://github.com/ViRb3/wgcf" in captured.err
    assert not (workdir / "hk1").exists()


def test_allinone_cleans_up_when_register_fails(
    workdir, fake_wgcf, monkeypatch, capsys
):
    monkeypatch.setenv("FAKE_WGCF_REGISTER_FAIL", "1")
    assert main(["allinone", "hk1"]) == 1

    captured = capsys.readouterr()
    assert "register" in captured.err
    assert "退出码 1" in captured.err
    assert not (workdir / "hk1").exists()


def test_allinone_cleans_up_when_generate_fails(workdir, fake_wgcf, monkeypatch):
    monkeypatch.setenv("FAKE_WGCF_GENERATE_FAIL", "1")
    assert main(["allinone", "hk1"]) == 1
    assert not (workdir / "hk1").exists()


def test_allinone_cleans_up_when_profile_missing(workdir, fake_wgcf, monkeypatch):
    monkeypatch.setenv("FAKE_WGCF_SKIP_PROFILE", "1")
    assert main(["allinone", "hk1"]) == 1
    assert not (workdir / "hk1").exists()


def test_allinone_rejects_existing_folder(workdir, fake_wgcf):
    existing = workdir / "hk1"
    existing.mkdir()
    (existing / "keep.txt").write_text("keep", encoding="utf-8")

    assert main(["allinone", "hk1"]) == 1

    assert (existing / "keep.txt").read_text(encoding="utf-8") == "keep"
    assert not (existing / "wgcf-account.toml").exists()


@pytest.mark.parametrize("name", ["", ".", "..", "a\\b", "nested/..", "/"])
def test_allinone_rejects_invalid_names(workdir, fake_wgcf, name):
    assert main(["allinone", name]) == 1
    assert not (workdir / "hk1").exists()


def test_allinone_rejects_nested_name_starting_with_dash(workdir, fake_wgcf):
    assert main(["allinone", "nested/-x"]) == 1
    assert not (workdir / "nested").exists()


def test_allinone_rejects_name_starting_with_dash(workdir, fake_wgcf):
    assert main(["allinone", "--", "-x"]) == 1


def test_allinone_requires_name(workdir, fake_wgcf):
    with pytest.raises(SystemExit) as excinfo:
        main(["allinone"])

    assert excinfo.value.code == 2
