# -*- coding: utf-8 -*-
"""Инструмент автора плагинов: создать ключ, зарегистрироваться, подписать и отправить плагин.

Примеры:
  python tools/author_tool.py keygen --out my_key.json
  python tools/author_tool.py register --server https://сервер --key my_key.json --name "Ваш ник"
  python tools/author_tool.py submit --server https://сервер --key my_key.json --file my_plugin.py \
      --name "Мой плагин" --version 1.0
Закрытый ключ (поле private) не отправляется никуда: храните файл в безопасном месте.
"""
import argparse
import base64
import json
import os
import re
import sys
from pathlib import Path
import urllib.request

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "studio_pro"))

from cryptography.hazmat.primitives import serialization  # noqa: E402
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey  # noqa: E402

from core.signing import plugin_message, sha256_hex  # noqa: E402


def keygen(out):
    priv = Ed25519PrivateKey.generate()
    raw_priv = priv.private_bytes(serialization.Encoding.Raw, serialization.PrivateFormat.Raw,
                                  serialization.NoEncryption())
    raw_pub = priv.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    data = {"private": base64.b64encode(raw_priv).decode(), "pubkey": base64.b64encode(raw_pub).decode()}
    with open(out, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    print(f"Ключ создан: {out}\nПубличный ключ: {data['pubkey']}")


def _load_key(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    priv = Ed25519PrivateKey.from_private_bytes(base64.b64decode(data["private"]))
    return priv, data["pubkey"]


def _post(url, body):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST")
    req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode())


def register(server, key_path, name):
    _, pubkey = _load_key(key_path)
    print(_post(server.rstrip("/") + "/api/v1/authors", {"name": name, "pubkey": pubkey}))


def submit(server, key_path, file_path, name, version, description=""):
    priv, pubkey = _load_key(key_path)
    with open(file_path, encoding="utf-8") as f:
        source = f.read()
    digest = sha256_hex(source.encode("utf-8"))
    sig = base64.b64encode(priv.sign(plugin_message(name, version, digest))).decode()
    result = _post(server.rstrip("/") + "/api/v1/plugins", {
        "name": name, "version": version, "description": description,
        "pubkey": pubkey, "signature": sig, "source": source})
    print(result)
    if result.get("status") == "rejected":
        print("Отклонено автоматической проверкой:", "; ".join(result.get("problems", [])))


def make_manifest(key_path, file_path, name, version, description, author, out_dir):
    """Готовит папку плагина для community/: копия исходника и подписанный manifest.json."""
    priv, pubkey = _load_key(key_path)
    with open(file_path, "rb") as f:
        raw = f.read()
    digest = sha256_hex(raw)
    signature = base64.b64encode(priv.sign(plugin_message(name, version, digest))).decode()
    folder = Path(out_dir)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "plugin.py").write_bytes(raw)
    manifest = {"name": name, "version": version, "author": author, "description": description,
                "pubkey": pubkey, "signature": signature, "sha256": digest, "source_file": "plugin.py"}
    with open(folder / "manifest.json", "w", encoding="utf-8", newline="\n") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
        f.write("\n")
    return folder


def main(argv=None):
    ap = argparse.ArgumentParser(description="инструмент автора плагинов osu! Studio")
    sub = ap.add_subparsers(dest="cmd", required=True)
    k = sub.add_parser("keygen")
    k.add_argument("--out", default="author_key.json")
    r = sub.add_parser("register")
    r.add_argument("--server", required=True)
    r.add_argument("--key", required=True)
    r.add_argument("--name", required=True)
    mf = sub.add_parser("manifest")
    mf.add_argument("--key", required=True)
    mf.add_argument("--file", required=True)
    mf.add_argument("--name", required=True)
    mf.add_argument("--version", required=True)
    mf.add_argument("--description", required=True)
    mf.add_argument("--author", required=True)
    mf.add_argument("--out", default="")
    s = sub.add_parser("submit")
    s.add_argument("--server", required=True)
    s.add_argument("--key", required=True)
    s.add_argument("--file", required=True)
    s.add_argument("--name", required=True)
    s.add_argument("--version", required=True)
    s.add_argument("--description", default="")
    a = ap.parse_args(argv)
    if a.cmd == "manifest":
        slug = re.sub(r"[^a-z0-9_]+", "_", a.name.lower()).strip("_") or "plugin"
        out = a.out or os.path.join(ROOT, "community", "plugins", slug)
        print("Готово:", make_manifest(a.key, a.file, a.name, a.version, a.description, a.author, out))
        return 0
    if a.cmd == "keygen":
        keygen(a.out)
    elif a.cmd == "register":
        register(a.server, a.key, a.name)
    else:
        submit(a.server, a.key, a.file, a.name, a.version, a.description)
    return 0


if __name__ == "__main__":
    sys.exit(main())
