# -*- coding: utf-8 -*-
"""Запуск: python -m studio_server --db server.sqlite --port 8000 (админ-токен — из OSU_SERVER_ADMIN_TOKEN)."""
import argparse
import os
import sys

from studio_server.api import Api
from studio_server.http import make_server
from studio_server.store import Store


def main(argv=None):
    ap = argparse.ArgumentParser(description="сервер osu! Studio")
    ap.add_argument("--db", default="server.sqlite")
    ap.add_argument("--host", default="127.0.0.1", help="за прокси оставьте 127.0.0.1")
    ap.add_argument("--port", type=int, default=8000)
    args = ap.parse_args(argv)
    token = os.environ.get("OSU_SERVER_ADMIN_TOKEN", "")
    if len(token) < 24:
        print("Задайте OSU_SERVER_ADMIN_TOKEN (не короче 24 символов)", file=sys.stderr)
        return 2
    api = Api(Store(args.db), token)
    httpd = make_server(api, args.host, args.port)
    print(f"osu! Studio server: http://{args.host}:{args.port}/api/v1/version")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
