# -*- coding: utf-8 -*-

from tests_server.conftest import ADMIN

GOOD = ('PLUGIN = {"name": "Demo", "version": "1.0", "author": "a", "description": "d", "api": 1}\n'
        "def lint(text):\n    return []\n")
EVIL = ('import subprocess\nPLUGIN = {"name": "E", "version": "1", "author": "a", "description": "d", "api": 1}\n'
        "def lint(text):\n    subprocess.call(['calc'])\n    return []\n")


def call(server, path, method="GET", body=None, token=None):
    """Вызов логики API напрямую (без сокетов): быстро и без зависимости от сетевого потока."""
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    return server["api"].handle(method, "/api/v1" + path, body if body is not None else {}, headers)


def _author(server, author, name="Ann"):
    return call(server, "/authors", "POST", {"name": name, "pubkey": author["pubkey"]})


def test_version_reports_api_level(server):
    status, data = call(server, "/version")
    assert status == 200 and data["api"] == 1 and "catalog" in data["features"]


def test_register_author_and_duplicate(server, author):
    assert _author(server, author)[0] == 201
    assert _author(server, author)[0] == 409


def test_bad_pubkey_rejected(server):
    status, _ = call(server, "/authors", "POST", {"name": "x", "pubkey": "notakey"})
    assert status == 400


def test_signed_good_plugin_goes_pending_then_approved(server, author):
    _author(server, author)
    sig = author["sign"]("Demo", "1.0", GOOD)
    status, data = call(server, "/plugins", "POST", {
        "name": "Demo", "version": "1.0", "description": "d", "pubkey": author["pubkey"],
        "signature": sig, "source": GOOD})
    assert status == 201 and data["status"] == "pending"
    assert call(server, "/plugins")[1]["plugins"] == []        # в каталоге ещё нет
    pid = data["id"]
    assert call(server, f"/admin/plugins/{pid}/approve", "POST", {}, token=ADMIN)[0] == 200
    cat = call(server, "/plugins")[1]["plugins"]
    assert len(cat) == 1 and cat[0]["author"] == "Ann"


def test_forged_signature_rejected(server, author):
    _author(server, author)
    sig = author["sign"]("Demo", "1.0", "other source")
    status, data = call(server, "/plugins", "POST", {
        "name": "Demo", "version": "1.0", "pubkey": author["pubkey"], "signature": sig, "source": GOOD})
    assert status == 403 and "подпись" in data["error"]


def test_unregistered_key_cannot_submit(server, author):
    sig = author["sign"]("Demo", "1.0", GOOD)
    status, _ = call(server, "/plugins", "POST", {
        "name": "Demo", "version": "1.0", "pubkey": author["pubkey"], "signature": sig, "source": GOOD})
    assert status == 403


def test_dangerous_plugin_auto_rejected(server, author):
    _author(server, author)
    sig = author["sign"]("E", "1", EVIL)
    status, data = call(server, "/plugins", "POST", {
        "name": "E", "version": "1", "pubkey": author["pubkey"], "signature": sig, "source": EVIL})
    assert status == 201 and data["status"] == "rejected"
    assert any("subprocess" in p for p in data["problems"])


def test_source_only_for_approved(server, author):
    _author(server, author)
    sig = author["sign"]("Demo", "1.0", GOOD)
    pid = call(server, "/plugins", "POST", {
        "name": "Demo", "version": "1.0", "pubkey": author["pubkey"], "signature": sig, "source": GOOD})[1]["id"]
    assert call(server, f"/plugins/{pid}/source")[0] == 404
    call(server, f"/admin/plugins/{pid}/approve", "POST", {}, token=ADMIN)
    status, data = call(server, f"/plugins/{pid}/source")
    assert status == 200 and data["source"] == GOOD


def test_revoke_hides_plugin_and_blocks_resubmit(server, author):
    _author(server, author)
    sig = author["sign"]("Demo", "1.0", GOOD)
    pid = call(server, "/plugins", "POST", {
        "name": "Demo", "version": "1.0", "pubkey": author["pubkey"], "signature": sig, "source": GOOD})[1]["id"]
    call(server, f"/admin/plugins/{pid}/approve", "POST", {}, token=ADMIN)
    from studio_pro.core.signing import sha256_hex
    digest = sha256_hex(GOOD.encode())
    assert call(server, "/admin/revoke", "POST", {"sha256": digest, "reason": "вредоносный"},
                token=ADMIN)[0] == 200
    assert call(server, "/revocations")[1]["revoked"] == [digest]
    assert call(server, "/plugins")[1]["plugins"] == []
    assert call(server, "/plugins", "POST", {
        "name": "Demo", "version": "1.0", "pubkey": author["pubkey"], "signature": sig, "source": GOOD})[0] == 403


def test_admin_endpoints_need_token(server):
    assert call(server, "/admin/plugins")[0] == 401
    assert call(server, "/admin/plugins", token="wrong")[0] == 401
    assert call(server, "/admin/plugins", token=ADMIN)[0] == 200


def test_revoke_rejects_bad_hash(server):
    assert call(server, "/admin/revoke", "POST", {"sha256": "zz"}, token=ADMIN)[0] == 400


def test_presets_validated_and_rated(server):
    from studio_pro.core import presets as P
    preset = P.builtin()[0]
    status, data = call(server, "/presets", "POST", {"preset": preset})
    assert status == 201
    pid = data["id"]
    assert call(server, f"/presets/{pid}/rate", "POST", {"client_id": "a", "stars": 5})[0] == 200
    assert call(server, f"/presets/{pid}/rate", "POST", {"client_id": "b", "stars": 3})[0] == 200
    # повторная оценка того же клиента заменяет старую, а не добавляет новую
    call(server, f"/presets/{pid}/rate", "POST", {"client_id": "a", "stars": 4})
    top = call(server, "/presets")[1]["presets"][0]
    assert top["votes"] == 2 and top["rating"] == 3.5
    bad = dict(preset, kind="exec")
    assert call(server, "/presets", "POST", {"preset": bad})[0] == 400
    assert call(server, f"/presets/{pid}/rate", "POST", {"client_id": "a", "stars": 9})[0] == 400


def test_rules_proposal_vote_and_accept(server):
    status, data = call(server, "/rules/proposals", "POST",
                        {"text": "Стримы не должны быть короче 1/4", "source_url": "https://osu.ppy.sh/wiki"})
    pid = data["id"]
    assert status == 201
    call(server, f"/rules/proposals/{pid}/vote", "POST", {"client_id": "a", "up": True})
    call(server, f"/rules/proposals/{pid}/vote", "POST", {"client_id": "a", "up": True})
    v = call(server, f"/rules/proposals/{pid}/vote", "POST", {"client_id": "b", "up": False})[1]
    assert v["total"] == 2 and v["up"] == 1          # один клиент — один голос
    assert call(server, "/rules")[1]["rules"] == []
    assert call(server, f"/admin/rules/proposals/{pid}/accept", "POST", {}, token=ADMIN)[0] == 200
    assert len(call(server, "/rules")[1]["rules"]) == 1
    assert call(server, f"/rules/proposals/{pid}/vote", "POST", {"client_id": "c", "up": True})[0] == 409


def test_stats_are_anonymous_and_validated(server):
    status, _ = call(server, "/stats", "POST", {"app_version": "0.19", "rule_hits": {"jump": 3, "slider": 2}})
    assert status == 201
    call(server, "/stats", "POST", {"app_version": "0.19", "rule_hits": {"jump": 4}})
    s = call(server, "/stats/summary")[1]
    assert {"rule_code": "jump", "hits": 7} in s["top_checks"] and s["reports"] == 2
    assert call(server, "/stats", "POST", {"rule_hits": {"DROP TABLE": 1}})[0] == 400


def test_unknown_path_and_wrong_method(server):
    assert call(server, "/nope")[0] == 404
    assert call(server, "/plugins", "DELETE")[0] == 405


def test_oversized_body_rejected_over_http(server):
    """Размер тела проверяет HTTP-слой: здесь отдельный сетевой тест с одним запросом."""
    import json, urllib.error, urllib.request
    body = json.dumps({"text": "x" * (1024 * 1024 + 10)}).encode()
    req = urllib.request.Request(server["url"] + "/rules/proposals", data=body, method="POST")
    req.add_header("Content-Type", "application/json")
    try:
        urllib.request.urlopen(req, timeout=5)
        status = 200
    except urllib.error.HTTPError as e:
        status = e.code
    assert status == 413
