# -*- coding: utf-8 -*-
"""HTTP-обёртка над Api на стандартной библиотеке. Для продакшена ставится за HTTPS-прокси."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MAX_BODY = 1024 * 1024  # 1 МБ на запрос


def make_handler(api):
    class Handler(BaseHTTPRequestHandler):
        server_version = "osu-studio-server/1"

        def _send(self, status, data):
            raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(raw)

        def _run(self, method):
            length = int(self.headers.get("Content-Length") or 0)
            if length > MAX_BODY:
                # Тело вычитываем и отбрасываем, иначе клиент получит обрыв соединения вместо ответа
                left = length
                while left > 0:
                    chunk = self.rfile.read(min(65536, left))
                    if not chunk:
                        break
                    left -= len(chunk)
                return self._send(413, {"error": "тело запроса больше 1 МБ"})
            body = {}
            if method == "POST" and length:
                try:
                    body = json.loads(self.rfile.read(length).decode("utf-8"))
                except (ValueError, UnicodeDecodeError) as e:
                    return self._send(400, {"error": f"некорректный JSON: {e}"})
            status, data = api.handle(method, self.path, body, dict(self.headers))
            self._send(status, data)

        def do_GET(self):
            self._run("GET")

        def do_POST(self):
            self._run("POST")

        def _method_not_allowed(self):
            self._run("UNSUPPORTED")

        do_PUT = do_DELETE = do_PATCH = _method_not_allowed

        def log_message(self, fmt, *args):  # без лишнего шума в консоли
            pass

    return Handler


def make_server(api, host="127.0.0.1", port=8000):
    return ThreadingHTTPServer((host, port), make_handler(api))
