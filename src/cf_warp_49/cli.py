"""cf-warp 命令行入口。"""

import argparse
import os
import sys
import tempfile
from pathlib import Path

from cf_warp_49.mihomo import render_proxies
from cf_warp_49.wgconf import Profile, ProfileError, parse_profile


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="cf-warp",
        description="把 WireGuard 配置文件转换为 mihomo 的 WireGuard proxies 片段。",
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
