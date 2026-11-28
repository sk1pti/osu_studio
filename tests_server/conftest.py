# -*- coding: utf-8 -*-
import base64
import os
import socket
import sys
import threading

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "studio_pro")))

ADMIN = "x" * 32


def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


@pytest.fixture
def server(tmp_path):
    from studio_server.api import Api
    from studio_server.http import make_server
    from studio_server.store import Store
    api = Api(Store(str(tmp_path / "t.sqlite")), ADMIN)
    port = _free_port()
    httpd = make_server(api, "127.0.0.1", port)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield {"url": f"http://127.0.0.1:{port}/api/v1", "api": api}
    httpd.shutdown()
    httpd.server_close()


@pytest.fixture
def author():
    """Ключи автора Ed25519 и функция подписи."""
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from studio_pro.core.signing import plugin_message, sha256_hex
    priv = Ed25519PrivateKey.generate()
    pub = priv.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    pubkey = base64.b64encode(pub).decode()

    def sign(name, version, source):
        digest = sha256_hex(source.encode("utf-8"))
        return base64.b64encode(priv.sign(plugin_message(name, version, digest))).decode()

    return {"pubkey": pubkey, "sign": sign, "priv": priv}
