# cf-warp-49

把 wgcf 生成的 WireGuard 配置文件（`1wgcf-profile.conf` 这种）转换为 mihomo 的 `proxies:` 片段。

也可以用一个 `allinone` 子命令，从新建文件夹、调用 `wgcf` 注册到生成配置一条龙完成。

## 快速开始

需要 Python >= 3.14 和 [uv](https://docs.astral.sh/uv/)。

```bash
uv sync
uv run cf-warp 1wgcf-profile.conf -o 1.yaml
```

生成的 `1.yaml` 权限为 `0600`，节点名为 `1wgcf`。

已经安装 [`wgcf`](https://github.com/ViRb3/wgcf) 并放进 `PATH` 的话，可以直接一条龙：

```bash
uv run cf-warp allinone hk1
```

## 常用命令

```bash
# 单个文件
uv run cf-warp 1wgcf-profile.conf -o 1.yaml

# 多个文件合并到一个 YAML
uv run cf-warp 1wgcf-profile.conf 2wgcf-profile.conf -o warp.yaml

# 自定义节点名（仅单文件）
uv run cf-warp 1wgcf-profile.conf -o warp.yaml --name warp

# 一条龙：新建 hk1/，调用 wgcf 注册并生成 hk1/hk1.yaml
uv run cf-warp allinone hk1

# 一条龙也可以直接给路径，节点名取最后一级（这里为 cf1）
uv run cf-warp allinone /home/me/tmp/cf1

# 检查
ruff check src tests
ruff format --check src tests
uv run pytest
```

## 一条龙：allinone

```bash
# 当前目录下新建 hk1/
uv run cf-warp allinone hk1

# 新建 /home/me/tmp/cf1/，节点名为 cf1
uv run cf-warp allinone /home/me/tmp/cf1
```

`NAME` 可以是文件夹名、相对路径或绝对路径，最后一级就是新建的文件夹，同时作为 YAML 文件名和节点名。相对路径基于当前目录；缺失的父目录会自动创建。

要求系统 `PATH` 中已有 `wgcf`，否则直接报错退出（退出码 1），不会创建任何文件。

执行顺序：

1. 新建 `NAME` 指向的文件夹；该文件夹已存在时报错，不覆盖。
2. 在 `hk1/` 内执行 `wgcf register --accept-tos`，自动接受 Cloudflare 条款。
3. 在 `hk1/` 内执行 `wgcf generate`。
4. 把 `hk1/wgcf-profile.conf` 转换为 `hk1/hk1.yaml`，节点名为 `hk1`。

产物：

| 文件 | 内容 |
| --- | --- |
| `hk1/wgcf-account.toml` | wgcf 账号，日后可重新生成同一个 WARP 身份 |
| `hk1/wgcf-profile.conf` | wgcf 生成的原始 WireGuard 配置 |
| `hk1/hk1.yaml` | 转换后的 mihomo `proxies:` 片段 |

三个文件权限都会设为 `0600`。wgcf 的终端输出会实时显示。

任何一步失败（wgcf 返回非零、未生成预期文件、转换失败），本次新建的目标文件夹会被整个删除，方便直接重跑；自动创建的父目录不会回滚。清理失败时会打印路径，需要手动删除。用户按 Ctrl+C 中断时不会自动清理，需要手动删除残留文件夹。

`NAME` 最后一级不能为空，不能是 `.` 或 `..`，不能以 `-` 开头，也不能包含 `\`；中文和空格可以。路径分隔符统一用 `/`。

## 参数

### 转换模式

- `PROFILE...`：一个或多个 wgcf 生成的 `.conf` 文件。
- `-o/--output`：必填。输出 YAML 路径，以 `0600` 权限原子写入。
- `--name`：节点名，仅单文件可用；默认从文件名推导（去掉 `.conf` 和 `-profile`，例如 `1wgcf-profile.conf` → `1wgcf`）。

输出只写 `proxies:` 片段，不包含 `mixed-port`、`proxy-groups`、`rules` 等完整配置，也不向终端打印配置内容。

### allinone

- `NAME`：必填。新建的文件夹路径，最后一级名称同时作为 YAML 文件名和节点名；相对路径基于当前目录。

## 字段映射

| WireGuard | mihomo |
| --- | --- |
| `Interface.PrivateKey` | `private-key` |
| `Interface.Address` 的 IPv4 | `ip`（去掉 `/32` 等前缀） |
| `Interface.Address` 的 IPv6 | `ipv6` |
| `Interface.DNS` | `dns`，同时设置 `remote-dns-resolve: true` |
| `Interface.MTU` | `mtu` |
| `Peer.PublicKey` | `public-key` |
| `Peer.AllowedIPs` | `allowed-ips` |
| `Peer.Endpoint` | `server` + `port` |
| `Peer.PresharedKey` | `pre-shared-key` |
| `Peer.PersistentKeepalive` | `persistent-keepalive` |

固定输出 `udp: true`。只有一个 `[Peer]` 时使用简化写法，多个 `[Peer]` 时使用 `peers:` 列表。

## 项目结构

```text
src/cf_warp_49/
  wgconf.py   解析 [Interface] / [Peer]，产出 dataclass
  mihomo.py   用 PyYAML 渲染 proxies 片段
  cli.py      命令行入口、allinone 子命令、节点名推导、0600 原子写入
tests/        离线测试，使用合成密钥；allinone 用假 wgcf 脚本注入 PATH
```

## 常见问题

- **为什么必须提供 `-o`？** 输出包含 WireGuard 私钥，工具不把配置打印到终端，只写入文件。
- **为什么只有 IPv6 地址会报错？** mihomo 的 `ip` 字段必填，转换要求 `Address` 至少包含一个 IPv4 地址。
- **IPv6 Endpoint 怎么写？** 必须写成 `[2606:4700::1]:2408`；未加方括号的 IPv6 地址无法区分端口，会报错。
- **DNS 为什么带 `remote-dns-resolve: true`？** mihomo 只在远程 DNS 解析开启时才使用 `dns` 字段。
- **`ListenPort` 去哪了？** mihomo 的 WireGuard 节点没有对应字段，会被忽略。
- **节点名重复怎么办？** 多个输入文件推导出相同节点名时会报错，请重命名文件或分开转换。
- **输入文件正好叫 `allinone` 怎么办？** 第一个位置参数是 `allinone` 时会被当成子命令；转换时写成 `./allinone`（带路径）即可走原来的转换模式。
- **没装 wgcf 会怎样？** `allinone` 直接报错退出 1，不创建文件夹；装好后确认 `wgcf` 在 `PATH` 中。
- **能给绝对路径吗？** 可以，`uv run cf-warp allinone /home/me/tmp/cf1` 会新建该文件夹，输出 `cf1.yaml`，节点名取最后一级 `cf1`。
- **allinone 能复用已有文件夹吗？** 不能，同名文件夹已存在会报错。需要重跑时先手动删除；成功产出的 `wgcf-account.toml` 是账号，删掉就找不回原来的 WARP 身份。
- **输出文件会被提交吗？** `.gitignore` 忽略 `*.conf` 和 `warp*.yaml`；allinone 生成的 `NAME.yaml` 和 `wgcf-account.toml` **不在**忽略范围内，请自行确认不要提交。

## 链接

- Agent 文档：[AGENTS.md](AGENTS.md)
