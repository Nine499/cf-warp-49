import yaml

from cf_warp_49.mihomo import render_proxies
from cf_warp_49.wgconf import parse_profile


def _render(text: str, name: str = "warp") -> dict:
    return yaml.safe_load(render_proxies([(name, parse_profile(text))]))["proxies"][0]


def test_render_single_peer(sample_profile):
    proxy = _render(sample_profile, "1wgcf")

    assert proxy == {
        "name": "1wgcf",
        "type": "wireguard",
        "private-key": "test-private-key",
        "server": "engage.cloudflareclient.com",
        "port": 2408,
        "ip": "172.16.0.2",
        "ipv6": "2606:4700:110:8017:d89a:8e:837c:bebe",
        "public-key": "test-public-key",
        "allowed-ips": ["0.0.0.0/0", "::/0"],
        "persistent-keepalive": 25,
        "udp": True,
        "mtu": 1280,
        "remote-dns-resolve": True,
        "dns": ["1.1.1.1", "2606:4700:4700::1111"],
    }


def test_render_multiple_peers(sample_profile):
    text = (
        sample_profile
        + """
[Peer]
PublicKey = second-public-key
AllowedIPs = 10.0.0.0/8
Endpoint = [2606:4700::1]:2408
"""
    )

    proxy = _render(text)

    assert "server" not in proxy
    assert "public-key" not in proxy
    assert proxy["peers"] == [
        {
            "server": "engage.cloudflareclient.com",
            "port": 2408,
            "public-key": "test-public-key",
            "allowed-ips": ["0.0.0.0/0", "::/0"],
            "persistent-keepalive": 25,
        },
        {
            "server": "2606:4700::1",
            "port": 2408,
            "public-key": "second-public-key",
            "allowed-ips": ["10.0.0.0/8"],
        },
    ]


def test_render_without_dns_or_mtu(sample_profile):
    text = sample_profile.replace("DNS = 1.1.1.1, 2606:4700:4700::1111\n", "").replace(
        "MTU = 1280\n", ""
    )

    proxy = _render(text)

    assert "dns" not in proxy
    assert "remote-dns-resolve" not in proxy
    assert "mtu" not in proxy


def test_render_preshared_key(sample_profile):
    text = sample_profile.replace(
        "[Peer]\n", "[Peer]\nPresharedKey = test-preshared-key\n"
    )

    proxy = _render(text)

    assert proxy["pre-shared-key"] == "test-preshared-key"
