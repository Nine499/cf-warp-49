import pytest

SAMPLE_PROFILE = """\
[Interface]
PrivateKey = test-private-key
Address = 172.16.0.2/32, 2606:4700:110:8017:d89a:8e:837c:bebe/128
DNS = 1.1.1.1, 2606:4700:4700::1111
MTU = 1280

[Peer]
PublicKey = test-public-key
AllowedIPs = 0.0.0.0/0, ::/0
Endpoint = engage.cloudflareclient.com:2408
PersistentKeepalive = 25
"""


@pytest.fixture
def sample_profile() -> str:
    return SAMPLE_PROFILE
