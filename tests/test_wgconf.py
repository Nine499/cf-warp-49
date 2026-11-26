import pytest

from cf_warp_49.wgconf import ProfileError, parse_profile


def test_parse_wgcf_profile(sample_profile):
    profile = parse_profile(sample_profile)

    assert profile.private_key == "test-private-key"
    assert profile.ipv4 == "172.16.0.2"
    assert profile.ipv6 == "2606:4700:110:8017:d89a:8e:837c:bebe"
    assert profile.dns == ("1.1.1.1", "2606:4700:4700::1111")
    assert profile.mtu == 1280
    assert len(profile.peers) == 1

    peer = profile.peers[0]
    assert peer.public_key == "test-public-key"
    assert peer.server == "engage.cloudflareclient.com"
    assert peer.port == 2408
    assert peer.allowed_ips == ("0.0.0.0/0", "::/0")
    assert peer.persistent_keepalive == 25


def test_parse_multiple_peers(sample_profile):
    text = (
        sample_profile
        + """
[Peer]
PublicKey = second-public-key
AllowedIPs = 10.0.0.0/8
Endpoint = [2606:4700::1]:2408
"""
    )

    profile = parse_profile(text)

    assert len(profile.peers) == 2
    assert profile.peers[1].public_key == "second-public-key"
    assert profile.peers[1].server == "2606:4700::1"
    assert profile.peers[1].port == 2408
    assert profile.peers[1].allowed_ips == ("10.0.0.0/8",)


def test_address_prefixes_are_stripped(sample_profile):
    profile = parse_profile(sample_profile)

    assert profile.ipv4 == "172.16.0.2"
    assert profile.ipv6 == "2606:4700:110:8017:d89a:8e:837c:bebe"


def test_missing_private_key_is_rejected(sample_profile):
    text = sample_profile.replace("PrivateKey = test-private-key\n", "")

    with pytest.raises(ProfileError, match="PrivateKey"):
        parse_profile(text)


def test_ipv6_only_address_is_rejected(sample_profile):
    text = sample_profile.replace(
        "Address = 172.16.0.2/32, 2606:4700:110:8017:d89a:8e:837c:bebe/128",
        "Address = 2606:4700:110:8017:d89a:8e:837c:bebe/128",
    )

    with pytest.raises(ProfileError, match="IPv4"):
        parse_profile(text)


def test_missing_peer_is_rejected():
    text = """\
[Interface]
PrivateKey = test-private-key
Address = 172.16.0.2/32
"""

    with pytest.raises(ProfileError, match="Peer"):
        parse_profile(text)


def test_unbracketed_ipv6_endpoint_is_rejected(sample_profile):
    text = sample_profile.replace(
        "Endpoint = engage.cloudflareclient.com:2408",
        "Endpoint = 2606:4700::1:2408",
    )

    with pytest.raises(ProfileError, match="IPv6"):
        parse_profile(text)


def test_duplicate_interface_is_rejected(sample_profile):
    text = sample_profile + "\n[Interface]\nPrivateKey = other-key\n"

    with pytest.raises(ProfileError, match="Interface"):
        parse_profile(text)
