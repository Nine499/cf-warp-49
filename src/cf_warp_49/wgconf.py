"""解析 wgcf 生成的 WireGuard 配置文件。"""

import ipaddress
from dataclasses import dataclass


class ProfileError(ValueError):
    """配置文件无法转换为 mihomo WireGuard 代理。"""


@dataclass(frozen=True)
class Peer:
    public_key: str
    server: str
    port: int
    allowed_ips: tuple[str, ...]
    preshared_key: str | None = None
    persistent_keepalive: int | None = None


@dataclass(frozen=True)
class Profile:
    private_key: str
    ipv4: str
    ipv6: str | None
    dns: tuple[str, ...]
    mtu: int | None
    peers: tuple[Peer, ...]


def parse_profile(text: str, *, source: str = "<input>") -> Profile:
    interface: dict[str, str] = {}
    peer_sections: list[dict[str, str]] = []
    current: dict[str, str] | None = None
    interface_seen = False

    for lineno, raw_line in enumerate(text.splitlines(), 1):
        line = raw_line.strip()
        if not line or line.startswith(("#", ";")):
            continue

        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1].strip().lower()
            if section == "interface":
                if interface_seen:
                    raise _error(source, lineno, "重复的 [Interface] 段")
                interface_seen = True
                current = interface
            elif section == "peer":
                current = {}
                peer_sections.append(current)
            else:
                raise _error(source, lineno, f"不支持的段 [{section}]")
            continue

        if "=" not in line:
            raise _error(source, lineno, f"无法解析的行: {line}")
        if current is None:
            raise _error(source, lineno, "键值必须位于 [Interface] 或 [Peer] 段内")

        key, _, value = line.partition("=")
        key = key.strip().lower()
        value = value.strip()
        if not key:
            raise _error(source, lineno, "键名为空")
        if key in current:
            raise _error(source, lineno, f"重复的键 {key}")
        current[key] = value

    if not interface_seen:
        raise ProfileError(f"{source}: 缺少 [Interface] 段")

    private_key = interface.get("privatekey")
    if not private_key:
        raise ProfileError(f"{source}: [Interface] 缺少 PrivateKey")

    ipv4, ipv6 = _parse_addresses(interface.get("address"), source)
    if ipv4 is None:
        raise ProfileError(f"{source}: Address 缺少 IPv4 地址，mihomo 的 ip 字段必填")

    if not peer_sections:
        raise ProfileError(f"{source}: 缺少 [Peer] 段")

    return Profile(
        private_key=private_key,
        ipv4=ipv4,
        ipv6=ipv6,
        dns=_split_list(interface.get("dns")),
        mtu=_parse_int(interface.get("mtu"), "MTU", source),
        peers=tuple(_parse_peer(raw, source) for raw in peer_sections),
    )


def _parse_peer(raw: dict[str, str], source: str) -> Peer:
    public_key = raw.get("publickey")
    if not public_key:
        raise ProfileError(f"{source}: [Peer] 缺少 PublicKey")

    endpoint = raw.get("endpoint")
    if not endpoint:
        raise ProfileError(f"{source}: [Peer] 缺少 Endpoint")
    server, port = _parse_endpoint(endpoint, source)

    allowed_ips = _split_list(raw.get("allowedips"))
    if not allowed_ips:
        raise ProfileError(f"{source}: [Peer] 缺少 AllowedIPs")

    return Peer(
        public_key=public_key,
        server=server,
        port=port,
        allowed_ips=allowed_ips,
        preshared_key=raw.get("presharedkey") or None,
        persistent_keepalive=_parse_int(
            raw.get("persistentkeepalive"), "PersistentKeepalive", source
        ),
    )


def _parse_addresses(value: str | None, source: str) -> tuple[str | None, str | None]:
    ipv4: str | None = None
    ipv6: str | None = None
    for item in _split_list(value):
        try:
            address = ipaddress.ip_interface(item)
        except ValueError as exc:
            raise ProfileError(f"{source}: 无效的 Address 条目: {item}") from exc
        if address.version == 4 and ipv4 is None:
            ipv4 = str(address.ip)
        elif address.version == 6 and ipv6 is None:
            ipv6 = str(address.ip)
    return ipv4, ipv6


def _parse_endpoint(value: str, source: str) -> tuple[str, int]:
    host, separator, port_text = value.rpartition(":")
    if not separator or not host or not port_text:
        raise ProfileError(f"{source}: 无效的 Endpoint: {value}")

    if host.startswith("[") and host.endswith("]"):
        host = host[1:-1]
    elif ":" in host:
        raise ProfileError(f"{source}: IPv6 Endpoint 必须写成 [地址]:端口: {value}")

    try:
        port = int(port_text)
    except ValueError as exc:
        raise ProfileError(f"{source}: Endpoint 端口不是整数: {value}") from exc
    if not 1 <= port <= 65535:
        raise ProfileError(f"{source}: Endpoint 端口超出范围: {value}")

    return host, port


def _parse_int(value: str | None, field: str, source: str) -> int | None:
    if not value:
        return None
    try:
        return int(value)
    except ValueError as exc:
        raise ProfileError(f"{source}: {field} 必须是整数: {value}") from exc


def _split_list(value: str | None) -> tuple[str, ...]:
    if not value:
        return ()
    return tuple(item.strip() for item in value.split(",") if item.strip())


def _error(source: str, lineno: int, message: str) -> ProfileError:
    return ProfileError(f"{source}:{lineno}: {message}")
