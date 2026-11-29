"""Synthetic-only, local, trusted-process encrypted vault with schema v2 migrations.

Not institutional authentication or production HSM security. Provides owner-bound
AES-256-GCM record encryption, transactional multi-step writes, explicit session
ownership metadata, schema version checks/migrations, retention expiry, and
backup tracking.
"""
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

SCHEMA_VERSION = 2
APP_VERSION = '0.9.0'
PURPOSES = {'participation', 'local_ai', 'research_metrics', 'independent_review', 'audio', 'excerpts', 'reuse'}
KINDS = {'event', 'role_graph', 'story', 'state', 'metrics', 'review', 'audio', 'excerpt', 'session'}
DERIVED_KINDS = {'role_graph', 'story', 'state', 'review', 'session'}
ALLOWED = {
    'local_ai': {'event'},
    'research_metrics': {'metrics'},
    'independent_review': {'event', 'story', 'review'},
    'audio': {'audio'},
    'excerpts': {'excerpt'},
    'reuse': {'metrics', 'review'},
}
METRICS = {
    'period', 'condition', 'topic_set', 'completed', 'approved',
    'A1', 'A2', 'A3', 'G1', 'G2', 'G3', 'M1', 'B1', 'P1',
    'total_seconds', 'review_seconds', 'questions', 'corrections',
    'missing_reason_code', 'assistance_code',
}


class SchemaVersionError(ValueError):
    """Raised when a vault schema version is unsupported or migration is blocked."""


class StorageError(RuntimeError):
    """Raised when coordinated vault persistence fails and has been rolled back."""


def now():
    return datetime.now(timezone.utc).isoformat()


def _aad(owner, record_id, kind, key_id):
    if key_id == 'legacy':
        return json.dumps([owner, record_id, kind]).encode()
    return json.dumps([owner, record_id, kind, key_id]).encode()


class Vault:
    def __init__(self, path, key, *, key_id='legacy', key_ring=None, auto_migrate=True):
        self.path = Path(path)
        self.key_id = key_id
        self.key_ring = dict(key_ring) if key_ring is not None else {key_id: key}
        if key_id not in self.key_ring:
            self.key_ring[key_id] = key
        self.ciphers = {kid: AESGCM(raw) for kid, raw in self.key_ring.items()}
        self.cipher = self.ciphers[key_id]
        self._tx_depth = 0
        self.migration_report = {'from_version': None, 'to_version': SCHEMA_VERSION, 'migrated': False, 'invalidated_derived': 0}

        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.path, isolation_level=None)
        try:
            os.chmod(self.path, 0o600)
        except OSError:
            pass
        self.db.execute('PRAGMA foreign_keys=ON')
        self.db.execute('PRAGMA secure_delete=ON')
        self.db.execute('PRAGMA journal_mode=DELETE')
        self.db.execute('PRAGMA synchronous=FULL')
        try:
            self._init_or_migrate(auto_migrate=auto_migrate)
        except Exception:
            self.db.close()
            raise

    @contextmanager
    def transaction(self):
        """Reentrant atomic SQLite transaction (BEGIN IMMEDIATE + SAVEPOINT)."""
        if self._tx_depth == 0:
            self.db.execute('BEGIN IMMEDIATE')
            self._tx_depth = 1
            try:
                yield
                self.db.execute('COMMIT')
            except Exception:
                try:
                    self.db.execute('ROLLBACK')
                except sqlite3.Error:
                    pass
                raise
            finally:
                self._tx_depth = 0
        else:
            name = f'sp_{self._tx_depth}'
            self.db.execute(f'SAVEPOINT {name}')
            self._tx_depth += 1
            try:
                yield
                self.db.execute(f'RELEASE SAVEPOINT {name}')
            except Exception:
                try:
                    self.db.execute(f'ROLLBACK TO SAVEPOINT {name}')
                    self.db.execute(f'RELEASE SAVEPOINT {name}')
                except sqlite3.Error:
                    pass
                raise
            finally:
                self._tx_depth -= 1

    def _tables(self):
        return {row[0] for row in self.db.execute("SELECT name FROM sqlite_master WHERE type='table'")}

    def _columns(self, table):
        return {row[1] for row in self.db.execute(f'PRAGMA table_info({table})')}

    def _create_v2_tables(self):
        self.db.execute('CREATE TABLE IF NOT EXISTS schema_meta(key TEXT PRIMARY KEY, value TEXT NOT NULL)')
        self.db.execute('CREATE TABLE IF NOT EXISTS subjects(id TEXT PRIMARY KEY, active INTEGER NOT NULL)')
        self.db.execute('CREATE TABLE IF NOT EXISTS consent(owner TEXT, purpose TEXT, allowed INTEGER, version TEXT, stamp TEXT, PRIMARY KEY(owner, purpose))')
        self.db.execute('''CREATE TABLE IF NOT EXISTS records(
            id TEXT PRIMARY KEY,
            owner TEXT,
            kind TEXT,
            nonce BLOB,
            data BLOB,
            key_id TEXT NOT NULL DEFAULT 'legacy',
            session_id TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT '',
            expires_at TEXT
        )''')
        self.db.execute('CREATE TABLE IF NOT EXISTS deps(parent TEXT REFERENCES records(id), child TEXT REFERENCES records(id), PRIMARY KEY(parent, child))')
        self.db.execute('CREATE TABLE IF NOT EXISTS audit(seq INTEGER PRIMARY KEY, owner TEXT, action TEXT, purpose TEXT, stamp TEXT)')
        self.db.execute('''CREATE TABLE IF NOT EXISTS sessions(
            session_id TEXT PRIMARY KEY,
            owner TEXT NOT NULL REFERENCES subjects(id),
            period INTEGER NOT NULL,
            condition TEXT NOT NULL,
            topic_set TEXT NOT NULL,
            status TEXT NOT NULL,
            state_record_id TEXT REFERENCES records(id),
            draft_record_id TEXT REFERENCES records(id),
            metric_record_id TEXT REFERENCES records(id),
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            UNIQUE(owner, period)
        )''')
        self.db.execute('''CREATE TABLE IF NOT EXISTS backups(
            backup_id TEXT PRIMARY KEY,
            path TEXT NOT NULL,
            created_at TEXT NOT NULL,
            expires_at TEXT,
            sha256 TEXT NOT NULL,
            status TEXT NOT NULL
        )''')

    def _init_or_migrate(self, *, auto_migrate=True):
        version = int(self.db.execute('PRAGMA user_version').fetchone()[0])
        tables = self._tables()
        if version > SCHEMA_VERSION:
            raise SchemaVersionError(f'Unsupported newer vault schema version {version} (supported <= {SCHEMA_VERSION}).')
        if version == SCHEMA_VERSION:
            if 'schema_meta' not in tables or 'sessions' not in tables or 'records' not in tables:
                raise SchemaVersionError('Corrupted schema v2 metadata; required tables missing.')
            self.migration_report['from_version'] = SCHEMA_VERSION
            return
        if not tables:
            # Brand-new vault
            stamp = now()
            with self.transaction():
                self._create_v2_tables()
                self.db.executemany(
                    'INSERT OR REPLACE INTO schema_meta(key, value) VALUES(?, ?)',
                    [
                        ('schema_version', str(SCHEMA_VERSION)),
                        ('app_version', APP_VERSION),
                        ('created_at', stamp),
                        ('migration_history', json.dumps([])),
                    ],
                )
                self.db.execute(f'PRAGMA user_version = {SCHEMA_VERSION}')
            self.migration_report['from_version'] = SCHEMA_VERSION
            return
        if version in (0, 1) and {'subjects', 'consent', 'records', 'deps', 'audit'} <= tables:
            if not auto_migrate:
                raise SchemaVersionError(f'Vault schema version {version or 1} requires migration to v{SCHEMA_VERSION}.')
            self._migrate_v1_to_v2(version or 1)
            return
        raise SchemaVersionError(f'Unrecognized vault database schema (user_version={version}).')

    def _migrate_v1_to_v2(self, source_version):
        """Upgrade v1 schema to v2: preserve sources/permissions, invalidate affected derived state."""
        stamp = now()
        with self.transaction():
            rec_cols = self._columns('records')
            if 'key_id' not in rec_cols:
                self.db.execute("ALTER TABLE records ADD COLUMN key_id TEXT NOT NULL DEFAULT 'legacy'")
            if 'session_id' not in rec_cols:
                self.db.execute("ALTER TABLE records ADD COLUMN session_id TEXT NOT NULL DEFAULT ''")
            if 'created_at' not in rec_cols:
                self.db.execute("ALTER TABLE records ADD COLUMN created_at TEXT NOT NULL DEFAULT ''")
            if 'expires_at' not in rec_cols:
                self.db.execute('ALTER TABLE records ADD COLUMN expires_at TEXT')
            self._create_v2_tables()

            # Collect all derived records (and any transitive children, e.g. story-dependent metrics)
            derived_roots = [
                row[0] for row in self.db.execute(
                    'SELECT id FROM records WHERE kind IN ({})'.format(','.join('?' for _ in DERIVED_KINDS)),
                    tuple(DERIVED_KINDS),
                )
            ]
            to_delete = set()
            for root_id in derived_roots:
                for (child_id,) in self.db.execute(
                    'WITH RECURSIVE d(id) AS (SELECT ? UNION SELECT child FROM deps JOIN d ON parent=d.id) SELECT id FROM d',
                    (root_id,),
                ):
                    to_delete.add(child_id)
            for rid in to_delete:
                self.db.execute('DELETE FROM deps WHERE parent=? OR child=?', (rid, rid))
                self.db.execute('DELETE FROM records WHERE id=?', (rid,))
            history = [{'from': source_version, 'to': SCHEMA_VERSION, 'at': stamp, 'invalidated_derived': len(to_delete)}]
            self.db.executemany(
                'INSERT OR REPLACE INTO schema_meta(key, value) VALUES(?, ?)',
                [
                    ('schema_version', str(SCHEMA_VERSION)),
                    ('app_version', APP_VERSION),
                    ('migrated_at', stamp),
                    ('migration_history', json.dumps(history)),
                ],
            )
            self.log('SYSTEM', 'migrate_v1_to_v2', f'invalidated={len(to_delete)}')
            self.db.execute(f'PRAGMA user_version = {SCHEMA_VERSION}')
        self.migration_report = {
            'from_version': source_version,
            'to_version': SCHEMA_VERSION,
            'migrated': True,
            'invalidated_derived': len(to_delete),
        }

    def schema_info(self):
        version = int(self.db.execute('PRAGMA user_version').fetchone()[0])
        meta = dict(self.db.execute('SELECT key, value FROM schema_meta').fetchall())
        return {'user_version': version, 'meta': meta, 'migration_report': dict(self.migration_report)}

    def close(self):
        self.db.close()

    def log(self, o, a, p=''):
        self.db.execute('INSERT INTO audit(owner,action,purpose,stamp) VALUES(?,?,?,?)', (o, a, p, now()))

    def register(self, o):
        if not re.fullmatch(r'SYN-[A-Za-z0-9-]{1,24}', o):
            raise ValueError('synthetic IDs only')
        with self.transaction():
            self.db.execute('INSERT INTO subjects VALUES(?,1)', (o,))
            self.log(o, 'register')

    def active(self, o):
        if self.db.execute('SELECT active FROM subjects WHERE id=?', (o,)).fetchone() != (1,):
            raise PermissionError('inactive or unknown')

    def consent(self, o, p, allowed, version):
        self.active(o)
        if p not in PURPOSES or type(allowed) is not bool or not re.fullmatch(r'[A-Za-z0-9_.-]{1,40}', version):
            raise ValueError('invalid consent')
        with self.transaction():
            self.db.execute('INSERT OR REPLACE INTO consent VALUES(?,?,?,?,?)', (o, p, int(allowed), version, now()))
            self.log(o, 'grant' if allowed else 'revoke', p)

    def permitted(self, o, p):
        self.active(o)
        return all(self.db.execute('SELECT allowed FROM consent WHERE owner=? AND purpose=?', (o, x)).fetchone() == (1,) for x in {'participation', p})

    def require(self, o, p):
        if not self.permitted(o, p):
            raise PermissionError('consent absent or revoked')

    def row(self, o, r):
        x = self.db.execute('SELECT kind,nonce,data,key_id FROM records WHERE owner=? AND id=?', (o, r)).fetchone()
        if x is None:
            raise KeyError('record unavailable')
        return x

    def _decrypt(self, o, r, kind, nonce, data, key_id):
        cipher = self.ciphers.get(key_id)
        if cipher is None:
            raise PermissionError(f'Encryption key {key_id} unavailable.')
        return json.loads(cipher.decrypt(nonce, data, _aad(o, r, kind, key_id)))

    def put(self, o, kind, payload, parents=(), *, session_id='', expires_at=None):
        self.require(o, 'participation')
        if kind not in KINDS:
            raise ValueError('invalid kind')
        if kind in {'role_graph', 'story', 'state', 'review', 'excerpt'} and not parents:
            raise ValueError('provenance required')
        if kind == 'audio':
            self.require(o, 'audio')
        if kind == 'excerpt':
            self.require(o, 'excerpts')
        if kind == 'review':
            self.require(o, 'independent_review')
        if kind == 'metrics':
            self.require(o, 'research_metrics')
            if not isinstance(payload, dict) or not set(payload) <= METRICS:
                raise ValueError('metrics schema')
            for k, v in payload.items():
                if k == 'condition':
                    valid = v in ('H1', 'H2')
                elif k == 'topic_set':
                    valid = v in ('X', 'Y')
                elif k in ('A1', 'A2', 'A3', 'G1', 'G2', 'G3', 'M1', 'B1', 'P1'):
                    valid = type(v) is int and 1 <= v <= 5
                elif k == 'period':
                    valid = type(v) is int and v in (1, 2)
                elif k in ('completed', 'approved', 'assistance_code'):
                    valid = type(v) is int and v in (0, 1)
                elif k == 'missing_reason_code':
                    valid = type(v) is int and 0 <= v <= 6
                elif k in ('questions', 'corrections'):
                    valid = type(v) is int and 0 <= v <= 100000
                else:
                    valid = type(v) in (int, float) and 0 <= v <= 1e7
                if not valid:
                    raise ValueError('metrics value')
        for p in parents:
            self.row(o, p)
        r = secrets.token_hex(16)
        n = os.urandom(12)
        aad = _aad(o, r, kind, self.key_id)
        data = self.cipher.encrypt(n, json.dumps(payload, ensure_ascii=False, allow_nan=False).encode(), aad)
        with self.transaction():
            self.db.execute(
                'INSERT INTO records(id,owner,kind,nonce,data,key_id,session_id,created_at,expires_at) VALUES(?,?,?,?,?,?,?,?,?)',
                (r, o, kind, n, data, self.key_id, session_id, now(), expires_at),
            )
            self.db.executemany('INSERT INTO deps VALUES(?,?)', [(p, r) for p in set(parents)])
            self.log(o, 'store', kind)
        return r

    def read(self, o, r, purpose):
        self.require(o, purpose)
        kind, n, data, key_id = self.row(o, r)
        if kind not in ALLOWED.get(purpose, set()):
            raise PermissionError('purpose scope')
        result = self._decrypt(o, r, kind, n, data, key_id)
        with self.transaction():
            self.log(o, 'read', purpose)
        return result

    def owner_read(self, o, r):
        self.require(o, 'participation')
        kind, n, data, key_id = self.row(o, r)
        result = self._decrypt(o, r, kind, n, data, key_id)
        with self.transaction():
            self.log(o, 'owner_read', kind)
        return result

    def delete(self, o, r):
        self.active(o)
        self.row(o, r)
        ids = [
            x[0] for x in self.db.execute(
                'WITH RECURSIVE d(id) AS (SELECT ? UNION SELECT child FROM deps JOIN d ON parent=d.id) SELECT id FROM d',
                (r,),
            )
        ]
        with self.transaction():
            for i in ids:
                self.db.execute('UPDATE sessions SET state_record_id=NULL WHERE owner=? AND state_record_id=?', (o, i))
                self.db.execute('UPDATE sessions SET draft_record_id=NULL WHERE owner=? AND draft_record_id=?', (o, i))
                self.db.execute('UPDATE sessions SET metric_record_id=NULL WHERE owner=? AND metric_record_id=?', (o, i))
            for i in ids:
                self.db.execute('DELETE FROM deps WHERE parent=? OR child=?', (i, i))
            for i in ids:
                self.db.execute('DELETE FROM records WHERE owner=? AND id=?', (o, i))
            self.log(o, 'delete_cascade')
        return len(ids)

    def reencrypt_all(self, new_key_id, new_key):
        """Re-encrypt all records atomically under a rotated DEK."""
        new_cipher = AESGCM(new_key)
        rows = self.db.execute('SELECT id, owner, kind, nonce, data, key_id FROM records').fetchall()
        with self.transaction():
            for rid, owner, kind, nonce, data, old_kid in rows:
                old_cipher = self.ciphers.get(old_kid)
                if old_cipher is None:
                    raise PermissionError(f'Cannot rotate: missing old key {old_kid}.')
                plaintext = old_cipher.decrypt(nonce, data, _aad(owner, rid, kind, old_kid))
                new_nonce = os.urandom(12)
                new_data = new_cipher.encrypt(new_nonce, plaintext, _aad(owner, rid, kind, new_key_id))
                self.db.execute(
                    'UPDATE records SET nonce=?, data=?, key_id=? WHERE id=?',
                    (new_nonce, new_data, new_key_id, rid),
                )
            self.log('SYSTEM', 'rotate_key', new_key_id)
        self.key_ring[new_key_id] = new_key
        self.ciphers[new_key_id] = new_cipher
        self.key_id = new_key_id
        self.cipher = new_cipher
        return len(rows)

    def get_session(self, owner, period):
        row = self.db.execute(
            'SELECT session_id, owner, period, condition, topic_set, status, state_record_id, draft_record_id, metric_record_id, created_at, updated_at '
            'FROM sessions WHERE owner=? AND period=?',
            (owner, period),
        ).fetchone()
        if row is None:
            return None
        keys = ('session_id', 'owner', 'period', 'condition', 'topic_set', 'status',
                'state_record_id', 'draft_record_id', 'metric_record_id', 'created_at', 'updated_at')
        return dict(zip(keys, row))

    def upsert_session(self, session_id, owner, period, condition, topic_set, status,
                       *, state_record_id=None, draft_record_id=None, metric_record_id=None):
        stamp = now()
        with self.transaction():
            existing = self.get_session(owner, period)
            if existing is None:
                self.db.execute(
                    'INSERT INTO sessions(session_id,owner,period,condition,topic_set,status,state_record_id,draft_record_id,metric_record_id,created_at,updated_at) '
                    'VALUES(?,?,?,?,?,?,?,?,?,?,?)',
                    (session_id, owner, period, condition, topic_set, status, state_record_id, draft_record_id, metric_record_id, stamp, stamp),
                )
            else:
                self.db.execute(
                    'UPDATE sessions SET status=?, state_record_id=?, draft_record_id=?, metric_record_id=?, updated_at=? WHERE owner=? AND period=?',
                    (status, state_record_id, draft_record_id, metric_record_id, stamp, owner, period),
                )

    def list_session_events(self, owner, session_id):
        return [
            row[0] for row in self.db.execute(
                "SELECT id FROM records WHERE owner=? AND session_id=? AND kind='event' ORDER BY rowid",
                (owner, session_id),
            )
        ]

    def purge_expired(self, as_of=None):
        """Delete expired records (with dependency cascade) across owners."""
        cutoff = as_of or now()
        expired = self.db.execute(
            'SELECT owner, id FROM records WHERE expires_at IS NOT NULL AND expires_at <= ?',
            (cutoff,),
        ).fetchall()
        removed = 0
        with self.transaction():
            for owner, rid in expired:
                if not self.db.execute('SELECT 1 FROM records WHERE owner=? AND id=?', (owner, rid)).fetchone():
                    continue
                ids = [
                    x[0] for x in self.db.execute(
                        'WITH RECURSIVE d(id) AS (SELECT ? UNION SELECT child FROM deps JOIN d ON parent=d.id) SELECT id FROM d',
                        (rid,),
                    )
                ]
                for i in ids:
                    self.db.execute('UPDATE sessions SET state_record_id=NULL WHERE owner=? AND state_record_id=?', (owner, i))
                    self.db.execute('UPDATE sessions SET draft_record_id=NULL WHERE owner=? AND draft_record_id=?', (owner, i))
                    self.db.execute('UPDATE sessions SET metric_record_id=NULL WHERE owner=? AND metric_record_id=?', (owner, i))
                    self.db.execute('DELETE FROM deps WHERE parent=? OR child=?', (i, i))
                    self.db.execute('DELETE FROM records WHERE owner=? AND id=?', (owner, i))
                removed += len(ids)
                self.log(owner, 'purge_expired', f'count={len(ids)}')
        return removed

    def register_backup(self, backup_id, path, sha256, expires_at=None):
        with self.transaction():
            self.db.execute(
                'INSERT OR REPLACE INTO backups(backup_id,path,created_at,expires_at,sha256,status) VALUES(?,?,?,?,?,?)',
                (backup_id, str(path), now(), expires_at, sha256, 'active'),
            )
            self.log('SYSTEM', 'backup_create', backup_id)

    def list_backups(self, active_only=True):
        sql = 'SELECT backup_id, path, created_at, expires_at, sha256, status FROM backups'
        if active_only:
            sql += " WHERE status='active'"
        sql += ' ORDER BY created_at'
        keys = ('backup_id', 'path', 'created_at', 'expires_at', 'sha256', 'status')
        return [dict(zip(keys, row)) for row in self.db.execute(sql).fetchall()]

    def mark_backup_purged(self, backup_id):
        with self.transaction():
            self.db.execute("UPDATE backups SET status='purged' WHERE backup_id=?", (backup_id,))
            self.log('SYSTEM', 'backup_purge', backup_id)

    def withdraw(self, o):
        self.active(o)
        with self.transaction():
            self.db.execute(
                "UPDATE sessions SET status='withdrawn', state_record_id=NULL, draft_record_id=NULL, metric_record_id=NULL, updated_at=? WHERE owner=?",
                (now(), o),
            )
            self.db.execute(
                'DELETE FROM deps WHERE parent IN (SELECT id FROM records WHERE owner=?) OR child IN (SELECT id FROM records WHERE owner=?)',
                (o, o),
            )
            self.db.execute('DELETE FROM records WHERE owner=?', (o,))
            self.db.execute('DELETE FROM consent WHERE owner=?', (o,))
            self.db.execute('UPDATE subjects SET active=0 WHERE id=?', (o,))
            self.log(o, 'withdraw')
