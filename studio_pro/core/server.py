# -*- coding: utf-8 -*-
"""Клиент сервера osu! Studio. Всё необязательно: без адреса сервера функции просто недоступны.

Доверие: плагин ставится только если совпали sha256 и подпись автора, и он не в списке отозванных.
Сервер не может подсунуть код: клиент проверяет то, что скачал, сам.
"""
import json
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

from .signing import SignatureError, plugin_message, sha256_hex, verify

API = "/api/v1"
LOCAL_HOSTS = {"127.0.0.1", "localhost"}


class ServerError(Exception):
    pass


class ServerClient:
    def __init__(self, base_url, timeout=10, opener=None):
        base_url = (base_url or "").strip().rstrip("/")
        if not base_url:
            raise ServerError("адрес сервера не задан (Настройки → Сервер)")
        parsed = urllib.parse.urlparse(base_url)
        if parsed.scheme != "https" and parsed.hostname not in LOCAL_HOSTS:
            raise ServerError("сервер доступен только по HTTPS (локальные адреса — для разработки)")
        self.base = base_url + API
        self.timeout = timeout
        self._opener = opener or urllib.request.urlopen

    def _request(self, method, path, body=None):
        data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
        req = urllib.request.Request(self.base + path, data=data, method=method)
        req.add_header("Accept", "application/json")
        if data is not None:
            req.add_header("Content-Type", "application/json; charset=utf-8")
        try:
            with self._opener(req, timeout=self.timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            try:
                msg = json.loads(e.read().decode("utf-8")).get("error", f"HTTP {e.code}")
            except (ValueError, AttributeError):
                msg = f"HTTP {e.code}"
            raise ServerError(msg) from e
        except (OSError, ValueError) as e:
            raise ServerError(f"нет связи с сервером: {e}") from e

    def version(self):
        return self._request("GET", "/version")

    def catalog(self):
        return self._request("GET", "/plugins")["plugins"]

    def fetch_source(self, pid):
        return self._request("GET", f"/plugins/{int(pid)}/source")

    def revocations(self):
        return set(self._request("GET", "/revocations")["revoked"])

    def presets(self):
        return self._request("GET", "/presets")["presets"]

    def rate_preset(self, pid, stars, client_id):
        return self._request("POST", f"/presets/{int(pid)}/rate", {"client_id": client_id, "stars": int(stars)})

    def submit_preset(self, preset):
        return self._request("POST", "/presets", {"preset": preset})

    def rules(self):
        return self._request("GET", "/rules")["rules"]

    def propose_rule(self, text, source_url=""):
        return self._request("POST", "/rules/proposals", {"text": text, "source_url": source_url})

    def post_stats(self, rule_hits, app_version):
        return self._request("POST", "/stats", {"rule_hits": rule_hits, "app_version": app_version})


def new_client_id():
    """Случайный идентификатор установки. Сервер хранит только его хеш."""
    return uuid.uuid4().hex


def install_plugin(entry, client, dest_dir, revoked=None):
    """Скачивает плагин из каталога, проверяет хеш, подпись и отзыв, сохраняет в папку плагинов.

    entry — запись каталога (id, name, version, pubkey, signature, sha256, author).
    Возвращает путь к файлу. Бросает ServerError, если что-то не сходится.
    """
    if revoked and entry["sha256"] in revoked:
        raise ServerError("этот плагин отозван сервером и не устанавливается")
    data = client.fetch_source(entry["id"])
    source = data["source"]
    digest = sha256_hex(source.encode("utf-8"))
    if digest != entry["sha256"] or data.get("sha256") != entry["sha256"]:
        raise ServerError("контрольная сумма не совпала: файл повреждён или подменён")
    try:
        ok = verify(entry["pubkey"], plugin_message(entry["name"], entry["version"], digest), entry["signature"])
    except SignatureError as e:
        raise ServerError(str(e)) from e
    if not ok:
        raise ServerError("подпись автора не совпадает — плагин не установлен")
    dest_dir = Path(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    slug = "".join(ch if ch.isalnum() else "_" for ch in entry["name"]).strip("_").lower() or "plugin"
    path = dest_dir / f"{slug}_{digest[:8]}.py"
    path.write_text(source, encoding="utf-8")
    return str(path)
