# -*- coding: utf-8 -*-
"""Логика API v1. Не зависит от HTTP: принимает метод, путь, тело, возвращает (статус, данные)."""
import base64
import hashlib
import hmac
import json
import re

from studio_pro.core import presets as P
from studio_pro.core.signing import API_VERSION, plugin_message, sha256_hex, verify
from studio_server.checks import check_source
from studio_server.store import Store

MAX_SOURCE = 512 * 1024
MAX_TEXT = 4000
VALID_STARS = range(1, 6)


def _client_hash(client_id):
    """Сервер не хранит client_id в открытом виде: только хеш. Идентичность нужна для голосов, не для слежки."""
    return hashlib.sha256(("v1:" + str(client_id)).encode("utf-8")).hexdigest()


def _pubkey_ok(pubkey):
    try:
        return len(base64.b64decode(pubkey, validate=True)) == 32
    except (ValueError, TypeError):
        return False


class Api:
    def __init__(self, store: Store, admin_token: str):
        self.db = store
        self.admin_token = admin_token or ""
        self.routes = []
        self._route("GET", r"/version$", self.version)
        self._route("GET", r"/authors$", self.list_authors)
        self._route("POST", r"/authors$", self.register_author)
        self._route("GET", r"/plugins$", self.catalog)
        self._route("POST", r"/plugins$", self.submit_plugin)
        self._route("GET", r"/plugins/(\d+)/source$", self.plugin_source)
        self._route("GET", r"/revocations$", self.revocations)
        self._route("GET", r"/presets$", self.list_presets)
        self._route("POST", r"/presets$", self.submit_preset)
        self._route("POST", r"/presets/(\d+)/rate$", self.rate_preset)
        self._route("GET", r"/rules$", self.list_rules)
        self._route("POST", r"/rules/proposals$", self.propose_rule)
        self._route("POST", r"/rules/proposals/(\d+)/vote$", self.vote_rule)
        self._route("POST", r"/stats$", self.post_stats)
        self._route("GET", r"/stats/summary$", self.stats_summary)
        self._route("GET", r"/admin/plugins$", self.admin_pending, admin=True)
        self._route("POST", r"/admin/plugins/(\d+)/approve$", self.admin_approve, admin=True)
        self._route("POST", r"/admin/plugins/(\d+)/reject$", self.admin_reject, admin=True)
        self._route("POST", r"/admin/revoke$", self.admin_revoke, admin=True)
        self._route("POST", r"/admin/rules/proposals/(\d+)/accept$", self.admin_accept_rule, admin=True)

    def _route(self, method, pattern, fn, admin=False):
        self.routes.append((method, re.compile(r"^/api/v1" + pattern), fn, admin))

    def handle(self, method, path, body=None, headers=None):
        path = path.split("?", 1)[0].rstrip("/") or "/"
        allowed_path = False
        for m, rx, fn, admin in self.routes:
            match = rx.match(path)
            if not match:
                continue
            allowed_path = True
            if m != method:
                continue
            if admin and not self._is_admin(headers or {}):
                return 401, {"error": "нужен админ-токен"}
            try:
                return fn(*match.groups(), body=body or {})
            except (ValueError, TypeError, KeyError) as e:
                return 400, {"error": f"некорректный запрос: {e}"}
        if allowed_path:
            return 405, {"error": "метод не поддерживается"}
        return 404, {"error": "нет такого адреса"}

    def _is_admin(self, headers):
        token = headers.get("Authorization", "").removeprefix("Bearer ").strip()
        return bool(self.admin_token) and hmac.compare_digest(token, self.admin_token)

    # ── Версия API (пункт 10: публичный версионированный интерфейс) ────
    def version(self, body):
        return 200, {"api": API_VERSION, "features": ["catalog", "signatures", "revocations", "presets",
                                                       "rules", "stats"]}

    # ── Авторы и плагины (1, 2, 4) ─────────────────────────────────────
    def register_author(self, body):
        name, pubkey = str(body["name"]).strip(), str(body["pubkey"]).strip()
        if not name or len(name) > 80:
            return 400, {"error": "имя автора: от 1 до 80 символов"}
        if not _pubkey_ok(pubkey):
            return 400, {"error": "публичный ключ должен быть Ed25519 (32 байта, base64)"}
        if self.db.one("SELECT id FROM authors WHERE pubkey=?", (pubkey,)):
            return 409, {"error": "этот ключ уже зарегистрирован"}
        aid = self.db.write("INSERT INTO authors(name, pubkey, created) VALUES(?,?,?)", (name, pubkey, self.db.now()))
        return 201, {"id": aid, "name": name}

    def list_authors(self, body):
        return 200, {"authors": self.db.all("SELECT id, name, pubkey FROM authors ORDER BY id")}

    def submit_plugin(self, body):
        name, version = str(body["name"]).strip(), str(body["version"]).strip()
        description = str(body.get("description", ""))[:MAX_TEXT]
        pubkey, signature, source = str(body["pubkey"]), str(body["signature"]), str(body["source"])
        if not name or not version:
            return 400, {"error": "нужны name и version"}
        if len(source.encode("utf-8")) > MAX_SOURCE:
            return 413, {"error": "исходник больше 512 КБ"}
        author = self.db.one("SELECT id, name FROM authors WHERE pubkey=?", (pubkey,))
        if not author:
            return 403, {"error": "ключ не зарегистрирован: сначала зарегистрируйте автора"}
        digest = sha256_hex(source.encode("utf-8"))
        if self.db.one("SELECT sha256 FROM revocations WHERE sha256=?", (digest,)):
            return 403, {"error": "эта версия отозвана и не может быть опубликована снова"}
        if self.db.one("SELECT id FROM plugins WHERE sha256=?", (digest,)):
            return 409, {"error": "такой исходник уже отправлен"}
        try:
            good = verify(pubkey, plugin_message(name, version, digest), signature)
        except Exception:  # noqa: BLE001 — любой мусор в подписи — это просто неверная подпись
            good = False
        if not good:
            return 403, {"error": "подпись не совпадает с именем, версией и содержимым"}
        problems = check_source(source)
        status = "rejected" if problems else "pending"
        reason = "; ".join(problems)
        pid = self.db.write(
            "INSERT INTO plugins(name, version, description, author_id, pubkey, signature, sha256, source, "
            "status, reason, created) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (name, version, description, author["id"], pubkey, signature, digest, source, status, reason,
             self.db.now()))
        return 201, {"id": pid, "status": status, "problems": problems, "sha256": digest}

    def catalog(self, body):
        rows = self.db.all(
            "SELECT p.id, p.name, p.version, p.description, p.pubkey, p.signature, p.sha256, a.name AS author "
            "FROM plugins p JOIN authors a ON a.id = p.author_id "
            "WHERE p.status='approved' AND p.sha256 NOT IN (SELECT sha256 FROM revocations) ORDER BY p.id DESC")
        return 200, {"plugins": rows}

    def plugin_source(self, pid, body):
        row = self.db.one(
            "SELECT source, sha256, status FROM plugins WHERE id=? AND sha256 NOT IN (SELECT sha256 FROM revocations)",
            (int(pid),))
        if not row or row["status"] != "approved":
            return 404, {"error": "плагин не найден или не одобрен"}
        return 200, {"source": row["source"], "sha256": row["sha256"]}

    def revocations(self, body):
        return 200, {"revoked": [r["sha256"] for r in self.db.all("SELECT sha256 FROM revocations")]}

    # ── Модерация (4) и отзыв (3) ─────────────────────────────────────
    def admin_pending(self, body):
        return 200, {"plugins": self.db.all(
            "SELECT id, name, version, status, reason, sha256 FROM plugins WHERE status='pending' ORDER BY id")}

    def admin_approve(self, pid, body):
        row = self.db.one("SELECT status FROM plugins WHERE id=?", (int(pid),))
        if not row:
            return 404, {"error": "нет такого плагина"}
        if row["status"] != "pending":
            return 409, {"error": f"нельзя одобрить из статуса {row['status']}"}
        self.db.write("UPDATE plugins SET status='approved' WHERE id=?", (int(pid),))
        return 200, {"id": int(pid), "status": "approved"}

    def admin_reject(self, pid, body):
        reason = str(body.get("reason", "отклонено модератором"))[:MAX_TEXT]
        if not self.db.one("SELECT id FROM plugins WHERE id=?", (int(pid),)):
            return 404, {"error": "нет такого плагина"}
        self.db.write("UPDATE plugins SET status='rejected', reason=? WHERE id=?", (reason, int(pid)))
        return 200, {"id": int(pid), "status": "rejected"}

    def admin_revoke(self, body):
        digest = str(body["sha256"]).strip().lower()
        if not re.fullmatch(r"[0-9a-f]{64}", digest):
            return 400, {"error": "sha256: 64 hex-символа"}
        reason = str(body.get("reason", "отозвано"))[:MAX_TEXT]
        self.db.write("INSERT OR REPLACE INTO revocations(sha256, reason, created) VALUES(?,?,?)",
                      (digest, reason, self.db.now()))
        return 200, {"sha256": digest, "revoked": True}

    # ── Пресеты с рейтингом (5) ───────────────────────────────────────
    def list_presets(self, body):
        rows = self.db.all(
            "SELECT p.id, p.name, p.kind, p.description, p.author, p.settings, "
            "COALESCE(AVG(r.stars), 0) AS rating, COUNT(r.stars) AS votes "
            "FROM presets p LEFT JOIN preset_ratings r ON r.preset_id = p.id "
            "GROUP BY p.id ORDER BY rating DESC, votes DESC, p.id DESC")
        for r in rows:
            r["settings"] = json.loads(r["settings"])
            r["rating"] = round(r["rating"], 2)
        return 200, {"presets": rows}

    def submit_preset(self, body):
        preset = P.validate(body.get("preset", {}))
        pid = self.db.write(
            "INSERT INTO presets(name, kind, description, author, settings, created) VALUES(?,?,?,?,?,?)",
            (preset["name"], preset["kind"], preset["description"], preset["author"],
             json.dumps(preset["settings"], ensure_ascii=False), self.db.now()))
        return 201, {"id": pid}

    def rate_preset(self, pid, body):
        stars = int(body["stars"])
        if stars not in VALID_STARS:
            return 400, {"error": "оценка от 1 до 5"}
        if not self.db.one("SELECT id FROM presets WHERE id=?", (int(pid),)):
            return 404, {"error": "нет такого пресета"}
        self.db.write("INSERT OR REPLACE INTO preset_ratings(preset_id, client_hash, stars) VALUES(?,?,?)",
                      (int(pid), _client_hash(body["client_id"]), stars))
        return 200, {"id": int(pid), "stars": stars}

    # ── Сообщество правил (6) ─────────────────────────────────────────
    def list_rules(self, body):
        return 200, {"rules": self.db.all("SELECT id, text, source_url FROM accepted_rules ORDER BY id")}

    def propose_rule(self, body):
        text = str(body["text"]).strip()
        if not 10 <= len(text) <= MAX_TEXT:
            return 400, {"error": "текст правила: от 10 до 4000 символов"}
        pid = self.db.write(
            "INSERT INTO rule_proposals(text, source_url, status, created) VALUES(?,?,?,?)",
            (text, str(body.get("source_url", ""))[:500], "pending", self.db.now()))
        return 201, {"id": pid, "status": "pending"}

    def vote_rule(self, pid, body):
        up = bool(body["up"])
        prop = self.db.one("SELECT status FROM rule_proposals WHERE id=?", (int(pid),))
        if not prop:
            return 404, {"error": "нет такого предложения"}
        if prop["status"] != "pending":
            return 409, {"error": "голосование закрыто"}
        self.db.write("INSERT OR REPLACE INTO rule_votes(proposal_id, client_hash, up) VALUES(?,?,?)",
                      (int(pid), _client_hash(body["client_id"]), 1 if up else 0))
        tally = self.db.one("SELECT SUM(up) AS up, COUNT(*) AS total FROM rule_votes WHERE proposal_id=?",
                            (int(pid),))
        return 200, {"id": int(pid), "up": tally["up"] or 0, "total": tally["total"]}

    def admin_accept_rule(self, pid, body):
        prop = self.db.one("SELECT text, source_url, status FROM rule_proposals WHERE id=?", (int(pid),))
        if not prop:
            return 404, {"error": "нет такого предложения"}
        if prop["status"] != "pending":
            return 409, {"error": "уже рассмотрено"}
        self.db.write("UPDATE rule_proposals SET status='accepted' WHERE id=?", (int(pid),))
        self.db.write("INSERT INTO accepted_rules(text, source_url, created) VALUES(?,?,?)",
                      (prop["text"], prop["source_url"], self.db.now()))
        return 200, {"id": int(pid), "status": "accepted"}

    # ── Анонимная статистика (7) ──────────────────────────────────────
    def post_stats(self, body):
        hits = body.get("rule_hits", {})
        if not isinstance(hits, dict) or len(hits) > 100:
            return 400, {"error": "rule_hits: словарь до 100 кодов"}
        for code, count in hits.items():
            if not re.fullmatch(r"[a-z_]{1,40}", str(code)) or not 0 <= int(count) <= 100000:
                return 400, {"error": f"некорректный код или счётчик: {code}"}
        for code, count in hits.items():
            self.db.write("INSERT INTO stats(rule_code, hits) VALUES(?,?) "
                          "ON CONFLICT(rule_code) DO UPDATE SET hits = hits + excluded.hits",
                          (str(code), int(count)))
        self.db.write("INSERT INTO stats_reports(app_version, created) VALUES(?,?)",
                      (str(body.get("app_version", ""))[:20], self.db.now()))
        return 201, {"accepted": len(hits)}

    def stats_summary(self, body):
        top = self.db.all("SELECT rule_code, hits FROM stats ORDER BY hits DESC LIMIT 20")
        reports = self.db.one("SELECT COUNT(*) AS n FROM stats_reports")
        return 200, {"top_checks": top, "reports": reports["n"]}
