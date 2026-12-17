"""Durable local archive. Every event and its state snapshot commit together."""
from contextlib import contextmanager
from dataclasses import asdict
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3
import threading

from .game import Session

PROJECT = Path(__file__).resolve().parents[1]
DEFAULTS = json.loads((PROJECT / 'story/access.json').read_text(encoding='utf-8'))


class Archive:
    def __init__(self, path=None):
        self.path = Path(path or os.environ.get('NEXUS_DATABASE', PROJECT / 'data/nexus.sqlite3'))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        with self.connect() as db:
            db.executescript('''
                CREATE TABLE IF NOT EXISTS sessions (
                    id TEXT PRIMARY KEY, created REAL NOT NULL, snapshot TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL REFERENCES sessions(id),
                    at TEXT NOT NULL, type TEXT NOT NULL, data TEXT NOT NULL);
                CREATE INDEX IF NOT EXISTS events_session ON events(session_id,id);
                CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            ''')

    @contextmanager
    def connect(self):
        with self.lock:
            db = sqlite3.connect(self.path, timeout=10)
            db.row_factory = sqlite3.Row
            db.execute('PRAGMA foreign_keys=ON')
            try:
                with db: yield db
            finally: db.close()

    @staticmethod
    def snapshot(session):
        data = asdict(session)
        data['inspected'] = sorted(session.inspected)
        return json.dumps(data, ensure_ascii=False)

    def record(self, session, event=None, data=None):
        with self.connect() as db:
            db.execute('INSERT INTO sessions(id,created,snapshot) VALUES(?,?,?) '
                       'ON CONFLICT(id) DO UPDATE SET snapshot=excluded.snapshot',
                       (session.id, session.created, self.snapshot(session)))
            if event:
                db.execute('INSERT INTO events(session_id,at,type,data) VALUES(?,?,?,?)',
                           (session.id, datetime.now(timezone.utc).isoformat(), event,
                            json.dumps(data or {}, ensure_ascii=False)))

    def load(self, key):
        with self.connect() as db:
            row = db.execute('SELECT snapshot FROM sessions WHERE id=?', (key,)).fetchone()
        if not row: return None
        data = json.loads(row['snapshot']); data['inspected'] = set(data['inspected'])
        return Session(**data)

    def keys(self):
        with self.connect() as db:
            return [row['id'] for row in db.execute('SELECT id FROM sessions ORDER BY created DESC')]

    def events(self, key):
        with self.connect() as db:
            return [dict(id=row['id'], at=row['at'], type=row['type'], data=json.loads(row['data']))
                    for row in db.execute('SELECT * FROM events WHERE session_id=? ORDER BY id', (key,))]

    def config(self):
        with self.connect() as db:
            row = db.execute("SELECT value FROM settings WHERE key='access'").fetchone()
        config = {**DEFAULTS, **(json.loads(row['value']) if row else {})}
        if config.get('placeholder_clues') and config['password_one'] == 'ATHENA':
            config.update(password_one='23:49',password_one_label='Time of death',password_two_label='Security override')
        return config

    def save_config(self, data):
        config = {**self.config(), **data}
        with self.connect() as db:
            db.execute("INSERT INTO settings(key,value) VALUES('access',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                       (json.dumps(config),))
        return config
