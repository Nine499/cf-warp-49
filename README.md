# cf-warp-49

把 wgcf 生成的 WireGuard 配置文件（`1wgcf-profile.conf` 这种）转换为 mihomo 的 `proxies:` 片段。

## 快速开始

需要 Python >= 3.14 和 [uv](https://docs.astral.sh/uv/)。

```bash
uv sync
uv run cf-warp 1wgcf-profile.conf -o 1.yaml
```

生成的 `1.yaml` 权限为 `0600`，节点名为 `1wgcf`。

## 常用命令

```bash
# 单个文件
uv run cf-warp 1wgcf-profile.conf -o 1.yaml

# 多个文件合并到一个 YAML
uv run cf-warp 1wgcf-profile.conf 2wgcf-profile.conf -o warp.yaml

# 自定义节点名（仅单文件）
uv run cf-warp 1wgcf-profile.conf -o warp.yaml --name warp

# 检查
ruff check src tests
ruff format --check src tests
uv run pytest
```

## 参数

- `PROFILE...`：一个或多个 wgcf 生成的 `.conf` 文件。
- `-o/--output`：必填。输出 YAML 路径，以 `0600` 权限原子写入。
- `--name`：节点名，仅单文件可用；默认从文件名推导（去掉 `.conf` 和 `-profile`，例如 `1wgcf-profile.conf` → `1wgcf`）。

输出只写 `proxies:` 片段，不包含 `mixed-port`、`proxy-groups`、`rules` 等完整配置，也不向终端打印配置内容。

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
  cli.py      命令行入口、节点名推导、0600 原子写入
tests/        离线测试，使用合成密钥
```

## 常见问题

- **为什么必须提供 `-o`？** 输出包含 WireGuard 私钥，工具不把配置打印到终端，只写入文件。
- **为什么只有 IPv6 地址会报错？** mihomo 的 `ip` 字段必填，转换要求 `Address` 至少包含一个 IPv4 地址。
- **IPv6 Endpoint 怎么写？** 必须写成 `[2606:4700::1]:2408`；未加方括号的 IPv6 地址无法区分端口，会报错。
- **DNS 为什么带 `remote-dns-resolve: true`？** mihomo 只在远程 DNS 解析开启时才使用 `dns` 字段。
- **`ListenPort` 去哪了？** mihomo 的 WireGuard 节点没有对应字段，会被忽略。
- **节点名重复怎么办？** 多个输入文件推导出相同节点名时会报错，请重命名文件或分开转换。
- **输出文件会被提交吗？** `.gitignore` 忽略 `*.conf` 和 `warp*.yaml`；其他输出名请自行确认，不要提交含私钥的文件。

## 链接

- Agent 文档：[AGENTS.md](AGENTS.md)
