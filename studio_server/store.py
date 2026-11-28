# -*- coding: utf-8 -*-
"""Хранилище на SQLite (стандартная библиотека). Схема создаётся при первом запуске."""
import sqlite3
import threading
import time

SCHEMA = """
CREATE TABLE IF NOT EXISTS authors (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, pubkey TEXT UNIQUE NOT NULL, created INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS plugins (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, version TEXT NOT NULL, description TEXT NOT NULL DEFAULT '',
    author_id INTEGER NOT NULL, pubkey TEXT NOT NULL, signature TEXT NOT NULL,
    sha256 TEXT UNIQUE NOT NULL, source TEXT NOT NULL, status TEXT NOT NULL, reason TEXT NOT NULL DEFAULT '',
    created INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS revocations (
    sha256 TEXT PRIMARY KEY, reason TEXT NOT NULL, created INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS presets (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, kind TEXT NOT NULL, description TEXT NOT NULL DEFAULT '',
    author TEXT NOT NULL DEFAULT '', settings TEXT NOT NULL, created INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS preset_ratings (
    preset_id INTEGER NOT NULL, client_hash TEXT NOT NULL, stars INTEGER NOT NULL,
    PRIMARY KEY (preset_id, client_hash));
CREATE TABLE IF NOT EXISTS rule_proposals (
    id INTEGER PRIMARY KEY, text TEXT NOT NULL, source_url TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL, created INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS rule_votes (
    proposal_id INTEGER NOT NULL, client_hash TEXT NOT NULL, up INTEGER NOT NULL,
    PRIMARY KEY (proposal_id, client_hash));
CREATE TABLE IF NOT EXISTS accepted_rules (
    id INTEGER PRIMARY KEY, text TEXT NOT NULL, source_url TEXT NOT NULL DEFAULT '', created INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS stats (
    rule_code TEXT PRIMARY KEY, hits INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS stats_reports (
    id INTEGER PRIMARY KEY, app_version TEXT NOT NULL, created INTEGER NOT NULL);
"""


class Store:
    def __init__(self, path):
        self.path = path
        self._lock = threading.Lock()
        with self.connect() as db:
            db.executescript(SCHEMA)

    def connect(self):
        conn = sqlite3.connect(self.path, timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def write(self, sql, args=()):
        """Запись под блокировкой: SQLite пишет по одному, а сервер многопоточный."""
        with self._lock, self.connect() as db:
            cur = db.execute(sql, args)
            return cur.lastrowid

    def one(self, sql, args=()):
        with self.connect() as db:
            row = db.execute(sql, args).fetchone()
            return dict(row) if row else None

    def all(self, sql, args=()):
        with self.connect() as db:
            return [dict(r) for r in db.execute(sql, args).fetchall()]

    @staticmethod
    def now():
        return int(time.time())
