"""cf-warp 命令行入口。"""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from cf_warp_49.mihomo import render_proxies
from cf_warp_49.wgconf import Profile, ProfileError, parse_profile

WGCF_URL = "https://github.com/ViRb3/wgcf"


class _AllinoneError(Exception):
    """allinone 子命令的可预期失败。"""


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else list(argv)
    if args and args[0] == "allinone":
        return _allinone_main(args[1:])
    return _convert_main(args)


def _convert_main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="cf-warp",
        description="把 WireGuard 配置文件转换为 mihomo 的 WireGuard proxies 片段。",
        epilog="子命令: cf-warp allinone NAME 新建文件夹并注册 wgcf（NAME 可为路径）。",
    )
    parser.add_argument(
        "profiles",
        nargs="+",
        metavar="PROFILE",
        help="wgcf 生成的 .conf 文件",
    )
    parser.add_argument(
        "-o",
        "--output",
        required=True,
        metavar="FILE",
        help="输出 YAML 文件，写入权限为 0600",
    )
    parser.add_argument(
        "--name",
        help="节点名；默认从文件名推导，仅单文件可用",
    )
    args = parser.parse_args(argv)

    if args.name and len(args.profiles) > 1:
        parser.error("--name 只能配合单个 PROFILE 使用")

    inputs = [Path(item) for item in args.profiles]
    output = Path(args.output)

    for path in inputs:
        if not path.is_file():
            return _fail(f"找不到输入文件: {path}")
        if path.resolve() == output.resolve():
            return _fail(f"输出文件不能覆盖输入文件: {path}")

    entries: list[tuple[str, Profile]] = []
    names: set[str] = set()
    for path in inputs:
        name = args.name or _default_name(path)
        if name in names:
            return _fail(f"节点名重复: {name}，请重命名输入文件")
        names.add(name)

        try:
            text = path.read_text(encoding="utf-8")
            profile = parse_profile(text, source=str(path))
        except (OSError, UnicodeDecodeError) as exc:
            return _fail(f"读取 {path} 失败: {exc}")
        except ProfileError as exc:
            return _fail(str(exc))
        entries.append((name, profile))

    content = render_proxies(entries)
    try:
        _write_private(output, content)
    except OSError as exc:
        return _fail(f"写入 {output} 失败: {exc}")

    print(
        f"已写入 {output}（权限 0600）。文件包含 WireGuard 私钥，请勿分享或提交。",
        file=sys.stderr,
    )
    return 0


def _allinone_main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="cf-warp allinone",
        description=(
            "新建 NAME 文件夹（相对路径基于当前目录），调用系统 PATH 里的 wgcf "
            "注册并生成配置，再转换为 mihomo proxies 片段。"
        ),
    )
    parser.add_argument(
        "name",
        metavar="NAME",
        help="新建的文件夹路径，最后一级名称同时用作节点名",
    )
    args = parser.parse_args(argv)
    return _run_allinone(args.name)


def _run_allinone(name: str) -> int:
    if not _is_valid_folder_path(name):
        return _fail(f"无效的文件夹路径: {name!r}")

    wgcf = shutil.which("wgcf")
    if wgcf is None:
        return _fail(f"系统 PATH 中找不到 wgcf，请先安装: {WGCF_URL}")

    folder = Path(name)
    if not folder.is_absolute():
        folder = Path.cwd() / folder
    node_name = folder.name
    try:
        folder.mkdir(parents=True)
    except FileExistsError:
        return _fail(f"文件夹已存在: {folder}")
    except OSError as exc:
        return _fail(f"创建文件夹 {folder} 失败: {exc}")

    try:
        _run_wgcf(wgcf, ["register", "--accept-tos"], folder)
        _run_wgcf(wgcf, ["generate"], folder)

        account = folder / "wgcf-account.toml"
        conf = folder / "wgcf-profile.conf"
        for path in (account, conf):
            if not path.is_file():
                raise _AllinoneError(f"wgcf 未生成 {path.name}")
            os.chmod(path, 0o600)

        profile = parse_profile(conf.read_text(encoding="utf-8"), source=str(conf))
        output = folder / f"{node_name}.yaml"
        _write_private(output, render_proxies([(node_name, profile)]))
    except (_AllinoneError, ProfileError, OSError, UnicodeDecodeError) as exc:
        _fail(str(exc))
        _remove_folder(folder)
        return 1

    print(
        f"已写入 {output}（权限 0600）。文件包含 WireGuard 私钥，请勿分享或提交。",
        file=sys.stderr,
    )
    return 0


def _run_wgcf(executable: str, arguments: list[str], folder: Path) -> None:
    try:
        completed = subprocess.run([executable, *arguments], check=False, cwd=folder)
    except OSError as exc:
        raise _AllinoneError(f"调用 wgcf 失败: {exc}") from exc
    if completed.returncode != 0:
        raise _AllinoneError(
            f"wgcf {arguments[0]} 失败（退出码 {completed.returncode}）"
        )


def _is_valid_folder_path(name: str) -> bool:
    if not name or name.startswith("-") or "\\" in name:
        return False
    folder_name = Path(name).name
    return (
        bool(folder_name)
        and folder_name not in {".", ".."}
        and not folder_name.startswith("-")
    )


def _remove_folder(folder: Path) -> None:
    try:
        shutil.rmtree(folder)
    except OSError as exc:
        print(
            f"cf-warp: 错误: 清理 {folder} 失败: {exc}，请手动删除",
            file=sys.stderr,
        )


def _default_name(path: Path) -> str:
    name = path.name.removesuffix(".conf").removesuffix("-profile")
    return name or "wg"


def _write_private(path: Path, text: str) -> None:
    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            "w",
            encoding="utf-8",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            tmp_path = Path(handle.name)
            handle.write(text)
        os.chmod(tmp_path, 0o600)
        os.replace(tmp_path, path)
    except BaseException:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)
        raise


def _fail(message: str) -> int:
    print(f"cf-warp: 错误: {message}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
