"""把解析后的配置渲染为 mihomo proxies 片段。"""

import yaml

from cf_warp_49.wgconf import Peer, Profile


def render_proxies(entries: list[tuple[str, Profile]]) -> str:
    proxies = [_build_proxy(name, profile) for name, profile in entries]
    return yaml.safe_dump(
        {"proxies": proxies},
        sort_keys=False,
        allow_unicode=True,
        default_flow_style=None,
    )


def _build_proxy(name: str, profile: Profile) -> dict:
    proxy: dict = {
        "name": name,
        "type": "wireguard",
        "private-key": profile.private_key,
    }

    if len(profile.peers) == 1:
        peer = profile.peers[0]
        proxy["server"] = peer.server
        proxy["port"] = peer.port
        proxy["ip"] = profile.ipv4
        if profile.ipv6:
            proxy["ipv6"] = profile.ipv6
        proxy["public-key"] = peer.public_key
        proxy["allowed-ips"] = list(peer.allowed_ips)
        _add_peer_options(proxy, peer)
    else:
        proxy["ip"] = profile.ipv4
        if profile.ipv6:
            proxy["ipv6"] = profile.ipv6
        proxy["peers"] = [_build_peer(peer) for peer in profile.peers]

    proxy["udp"] = True
    if profile.mtu is not None:
        proxy["mtu"] = profile.mtu
    if profile.dns:
        proxy["remote-dns-resolve"] = True
        proxy["dns"] = list(profile.dns)
    return proxy


def _build_peer(peer: Peer) -> dict:
    data: dict = {
        "server": peer.server,
        "port": peer.port,
        "public-key": peer.public_key,
        "allowed-ips": list(peer.allowed_ips),
    }
    _add_peer_options(data, peer)
    return data


def _add_peer_options(data: dict, peer: Peer) -> None:
    if peer.preshared_key:
        data["pre-shared-key"] = peer.preshared_key
    if peer.persistent_keepalive is not None:
        data["persistent-keepalive"] = peer.persistent_keepalive
