import stat

import pytest
import yaml

from cf_warp_49.cli import main


def _write_profile(directory, name: str, text: str):
    path = directory / name
    path.write_text(text, encoding="utf-8")
    return path


def test_cli_writes_private_file(tmp_path, sample_profile, capsys):
    source = _write_profile(tmp_path, "1wgcf-profile.conf", sample_profile)
    output = tmp_path / "warp.yaml"

    assert main([str(source), "-o", str(output)]) == 0

    assert stat.S_IMODE(output.stat().st_mode) == 0o600
    proxy = yaml.safe_load(output.read_text(encoding="utf-8"))["proxies"][0]
    assert proxy["name"] == "1wgcf"

    captured = capsys.readouterr()
    assert "test-private-key" not in captured.out
    assert "test-private-key" not in captured.err


def test_cli_multiple_inputs(tmp_path, sample_profile):
    first = _write_profile(tmp_path, "1wgcf-profile.conf", sample_profile)
    second = _write_profile(tmp_path, "2wgcf-profile.conf", sample_profile)
    output = tmp_path / "warp.yaml"

    assert main([str(first), str(second), "-o", str(output)]) == 0

    proxies = yaml.safe_load(output.read_text(encoding="utf-8"))["proxies"]
    assert [proxy["name"] for proxy in proxies] == ["1wgcf", "2wgcf"]


def test_cli_custom_name(tmp_path, sample_profile):
    source = _write_profile(tmp_path, "1wgcf-profile.conf", sample_profile)
    output = tmp_path / "warp.yaml"

    assert main([str(source), "-o", str(output), "--name", "warp"]) == 0

    assert (
        yaml.safe_load(output.read_text(encoding="utf-8"))["proxies"][0]["name"]
        == "warp"
    )


def test_cli_rejects_name_with_multiple_inputs(tmp_path, sample_profile):
    first = _write_profile(tmp_path, "1wgcf-profile.conf", sample_profile)
    second = _write_profile(tmp_path, "2wgcf-profile.conf", sample_profile)

    with pytest.raises(SystemExit) as excinfo:
        main(
            [
                str(first),
                str(second),
                "-o",
                str(tmp_path / "warp.yaml"),
                "--name",
                "warp",
            ]
        )

    assert excinfo.value.code == 2


def test_cli_rejects_duplicate_names(tmp_path, sample_profile):
    first_dir = tmp_path / "a"
    second_dir = tmp_path / "b"
    first_dir.mkdir()
    second_dir.mkdir()
    first = _write_profile(first_dir, "1wgcf-profile.conf", sample_profile)
    second = _write_profile(second_dir, "1wgcf-profile.conf", sample_profile)

    assert main([str(first), str(second), "-o", str(tmp_path / "warp.yaml")]) == 1


def test_cli_rejects_output_overwriting_input(tmp_path, sample_profile):
    source = _write_profile(tmp_path, "1wgcf-profile.conf", sample_profile)

    assert main([str(source), "-o", str(source)]) == 1


def test_cli_rejects_missing_input(tmp_path):
    assert (
        main([str(tmp_path / "missing.conf"), "-o", str(tmp_path / "warp.yaml")]) == 1
    )


def test_cli_requires_output(tmp_path, sample_profile):
    source = _write_profile(tmp_path, "1wgcf-profile.conf", sample_profile)

    with pytest.raises(SystemExit) as excinfo:
        main([str(source)])

    assert excinfo.value.code == 2
