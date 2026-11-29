# CLAUDE.md

本文件为 Claude Code 在本仓库中工作时提供指引。

## 文档

- `README.md` — 用户文档，中文，面向人类快速上手
- `AGENTS.md` — Agent 文档，英文，面向编程 Agent 与大语言模型
- 文档更新统一走 `update-docs-49` skill，三份文档保持同步

## 命令

```bash
uv sync                                                       # 安装依赖
uv run cf-warp 1wgcf-profile.conf -o 1.yaml                   # 转换单个配置
uv run cf-warp 1wgcf-profile.conf 2wgcf-profile.conf -o warp.yaml  # 合并多个配置
uv run cf-warp allinone hk1                                   # 一条龙：建 hk1/、调用 wgcf、输出 hk1/hk1.yaml
ruff check src tests                                          # 代码检查
ruff format --check src tests                                 # 格式检查
uv run pytest                                                 # 全部测试
uv run pytest tests/test_wgconf.py::test_parse_wgcf_profile   # 单个测试
```

## 架构

数据流：`wgconf.parse_profile()` 把 INI 文本解析为不可变的 `Profile` / `Peer` dataclass，`mihomo.render_proxies()` 把它们转成 dict 并用 `yaml.safe_dump` 输出 `proxies:` 片段，`cli.main()` 负责参数解析、节点名推导、读取输入和 0600 原子写入。

- `main()` 按位置分发：`argv[0] == "allinone"` 走 `_allinone_main()` 的独立 argparse，其余原样走转换模式；不要改成会破坏 `cf-warp PROFILE -o FILE` 的 subparsers 结构。
- `allinone NAME` 把 `NAME` 当文件夹路径解析：相对路径基于当前目录，绝对路径原样使用，缺失父目录自动创建；目标文件夹已存在则报错。`shutil.which("wgcf")` 找不到就退出 1；随后切换 cwd 依次执行 `wgcf register --accept-tos`、`wgcf generate`，把两个产物 chmod 0600，再复用 `parse_profile()` + `render_proxies()` 写出 `<最后一级>/<最后一级>.yaml`（节点名取路径最后一级）。
- allinone 任一步失败都会 `shutil.rmtree` 整个新建的目标目录并返回 1（自动创建的父目录保留）；清理失败时仅提示手动删除。文件夹已存在时报错，不覆盖、不复用。
- `NAME` 校验只看最后一级路径名：非空、不是 `.` / `..`、不以 `-` 开头，且整个参数不含 `\`；`/` 作为路径分隔符允许，中文与空格允许。
- `allinone` 是保留的第一个位置参数；名为 `allinone` 的输入文件要写成 `./allinone` 才会走转换模式。用户中断（Ctrl+C）不触发自动清理。
- 解析错误统一抛 `ProfileError`（`ValueError` 子类），CLI 捕获后输出到 stderr 并返回 1；argparse 用法错误返回 2。
- 单个 `[Peer]` 用 mihomo 简化写法（`server` / `port` / `public-key` 在顶层），多个 `[Peer]` 改用 `peers:` 列表，此时顶层不能出现这些字段。
- `Address` 的 CIDR 前缀会被去掉；`ip` 必填，因此只有 IPv6 地址的配置会被拒绝。
- `DNS` 会同时输出 `remote-dns-resolve: true`，否则 mihomo 忽略 `dns` 字段。
- `Endpoint` 支持 `host:port` 和 `[IPv6]:port`；未加方括号的 IPv6 会被拒绝。
- 输出只写 `proxies:` 片段，不生成代理组、规则或完整配置。

## 约定

- 只用 uv 管理依赖和运行；不引入 pip 或全局安装。`wgcf` 是外部运行时依赖，不在 Python 依赖里。
- 源码在 `src/cf_warp_49/`，测试在 `tests/`；测试使用合成密钥，禁止联网。allinone 测试用假 `wgcf` 脚本注入 PATH，通过 `FAKE_WGCF_*` 环境变量控制成功/失败路径，不调用真实 wgcf。
- 不要把真实私钥、`*.conf` 配置或生成的 YAML 写入仓库、测试或文档；输出文件必须保持 0600。`.gitignore` 只覆盖 `*.conf` 和 `warp*.yaml`，allinone 生成的 `NAME.yaml` 与 `wgcf-account.toml` 不在其中。
- 版本号同时存在于 `pyproject.toml`、`src/cf_warp_49/__init__.py` 和 `uv.lock`，修改后运行 `uv sync`。
