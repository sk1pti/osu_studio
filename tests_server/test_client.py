# -*- coding: utf-8 -*-
"""Клиент против настоящего сервера: установка с проверками и отказ при подмене/отзыве."""
import urllib.request

import pytest

from studio_pro.core.server import ServerClient, ServerError, install_plugin, new_client_id
from tests_server.conftest import ADMIN

GOOD = ('PLUGIN = {"name": "Demo", "version": "1.0", "author": "a", "description": "d", "api": 1}\n'
        "def lint(text):\n    return []\n")


def _publish(server, author, source=GOOD, name="Demo", version="1.0"):
    client = ServerClient(server["url"].rsplit("/api/v1", 1)[0])
    client._request("POST", "/authors", {"name": "Ann", "pubkey": author["pubkey"]})
    sig = author["sign"](name, version, source)
    pid = client._request("POST", "/plugins", {"name": name, "version": version, "pubkey": author["pubkey"],
                                              "signature": sig, "source": source})["id"]
    approve = urllib.request.Request(client.base + f"/admin/plugins/{pid}/approve", data=b"{}", method="POST")
    approve.add_header("Authorization", f"Bearer {ADMIN}")
    approve.add_header("Content-Type", "application/json")
    urllib.request.urlopen(approve, timeout=5).read()
    return client, pid


def test_install_verifies_and_writes_file(server, author, tmp_path):
    client, _ = _publish(server, author)
    entry = client.catalog()[0]
    path = install_plugin(entry, client, tmp_path / "plugins")
    assert open(path, encoding="utf-8").read() == GOOD


def test_install_refuses_revoked(server, author, tmp_path):
    client, _ = _publish(server, author)
    entry = client.catalog()[0]
    with pytest.raises(ServerError, match="отозван"):
        install_plugin(entry, client, tmp_path, revoked={entry["sha256"]})


def test_install_refuses_tampered_source(server, author, tmp_path):
    client, pid = _publish(server, author)
    entry = dict(client.catalog()[0])
    entry["sha256"] = "0" * 64   # имитация подмены в каталоге
    with pytest.raises(ServerError):
        install_plugin(entry, client, tmp_path)


def test_install_refuses_wrong_signature(server, author, tmp_path):
    client, _ = _publish(server, author)
    entry = dict(client.catalog()[0])
    entry["name"] = "Другое имя"   # подпись была выдана на «Demo»
    with pytest.raises(ServerError, match="подпись"):
        install_plugin(entry, client, tmp_path)


def test_http_is_refused_for_remote_hosts():
    with pytest.raises(ServerError, match="HTTPS"):
        ServerClient("http://example.com")


def test_local_http_allowed_for_dev():
    assert ServerClient("http://127.0.0.1:9999").base.endswith("/api/v1")


def test_no_url_means_disabled():
    with pytest.raises(ServerError):
        ServerClient("")


def test_client_id_is_random_and_unique():
    assert new_client_id() != new_client_id() and len(new_client_id()) == 32
