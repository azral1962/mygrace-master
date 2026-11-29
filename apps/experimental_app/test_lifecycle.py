"""v0.9.0 tests: durable sessions, key lifecycle, atomic writes, migrations, backup/withdrawal, recoverable UI."""
from datetime import datetime, timedelta, timezone
from http.server import HTTPServer
import json
import os
from pathlib import Path
import secrets
import sqlite3
import tempfile
import threading
import unittest
from unittest.mock import patch
import urllib.error
import urllib.parse
import urllib.request

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

import app
from keystore import KeyLifecycleError, KeyStore
from lifecycle import (
    create_backup,
    open_durable_vault,
    purge_expired_backups,
    restore_backup,
    rotate_vault_key,
    verify_backup,
    withdraw_everywhere,
)
from secure_app import Handler
from secure_study import VaultStudy
from vault import SCHEMA_VERSION, SchemaVersionError, StorageError, Vault


PASS_1 = 'synthet1c-owner-passphrase-one'
PASS_2 = 'synthet1c-owner-passphrase-two'


def _create_legacy_v1_db(db_path: Path, key: bytes, owner: str = 'SYN-LEGACY'):
    """Create a genuine v0.8.0 (schema v1, user_version=0) vault with sources and derived records."""
    cipher = AESGCM(key)
    conn = sqlite3.connect(db_path)
    conn.execute('PRAGMA foreign_keys=ON')
    conn.executescript('''
        CREATE TABLE subjects(id TEXT PRIMARY KEY, active INTEGER NOT NULL);
        CREATE TABLE consent(owner TEXT, purpose TEXT, allowed INTEGER, version TEXT, stamp TEXT, PRIMARY KEY(owner, purpose));
        CREATE TABLE records(id TEXT PRIMARY KEY, owner TEXT, kind TEXT, nonce BLOB, data BLOB);
        CREATE TABLE deps(parent TEXT REFERENCES records(id), child TEXT REFERENCES records(id), PRIMARY KEY(parent, child));
        CREATE TABLE audit(seq INTEGER PRIMARY KEY, owner TEXT, action TEXT, purpose TEXT, stamp TEXT);
    ''')
    stamp = datetime.now(timezone.utc).isoformat()
    conn.execute('INSERT INTO subjects VALUES(?, 1)', (owner,))
    for purpose in ('participation', 'local_ai', 'research_metrics'):
        conn.execute('INSERT INTO consent VALUES(?, ?, 1, ?, ?)', (owner, purpose, 'v1', stamp))

    def put_v1(kind, payload, parents=()):
        rid = secrets.token_hex(16)
        nonce = os.urandom(12)
        aad = json.dumps([owner, rid, kind]).encode()
        blob = cipher.encrypt(nonce, json.dumps(payload, ensure_ascii=False).encode(), aad)
        conn.execute('INSERT INTO records VALUES(?, ?, ?, ?, ?)', (rid, owner, kind, nonce, blob))
        for p in parents:
            conn.execute('INSERT INTO deps VALUES(?, ?)', (p, rid))
        return rid

    ev_id = put_v1('event', {'event_id': 'E1', 'text': 'SYN_V1_SOURCE'})
    rg_id = put_v1('role_graph', {'roles': ['protagonist']}, [ev_id])
    st_id = put_v1('story', {'story': 'SYN_V1_STORY'}, [ev_id, rg_id])
    met_id = put_v1('metrics', {'A1': 4, 'condition': 'H2'}, [ev_id, st_id])
    conn.commit()
    conn.close()
    return {'event': ev_id, 'role_graph': rg_id, 'story': st_id, 'metrics': met_id}


class DurableSessionTests(unittest.TestCase):
    def test_reopen_preserves_events_draft_and_approval_across_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            opened = open_durable_vault(tmp, 'SYN-DUR-1', passphrase=PASS_1, create_if_missing=True)
            v = opened['vault']
            s = VaultStudy(v, 'SYN-DUR-1', 1, 'H2', 'X', keystore_path=opened['keystore_path'])
            for p in ('participation', 'local_ai', 'research_metrics'):
                s.consent(p, True)
            s.add('SYN_DURABLE_CANARY', 'reported_fact', '2020-01-01')
            s.generate()
            s.review(0, 'accepted')
            approved_text = s.approve()
            sid = s.session_id
            v.close()

            # Ensure no plaintext leaked to disk
            self.assertNotIn(b'SYN_DURABLE_CANARY', (Path(tmp) / 'vault.db').read_bytes())
            self.assertNotIn(PASS_1.encode(), (Path(tmp) / 'keystore.json').read_bytes())

            # Reopen after simulated restart
            reopened = open_durable_vault(tmp, 'SYN-DUR-1', passphrase=PASS_1)
            v2 = reopened['vault']
            try:
                s2 = VaultStudy(v2, 'SYN-DUR-1', 1, 'H2', 'X', keystore_path=reopened['keystore_path'])
                self.assertTrue(s2.reopened)
                self.assertEqual(s2.session_id, sid)
                self.assertEqual(len(s2.s.current_events()), 1)
                self.assertEqual(s2.s.story(), approved_text)
                self.assertIsNotNone(s2.s.approval)
                self.assertEqual(s2.provenance()['schema'], 'mygrace-generation-v1')
                self.assertTrue(s2.s.records)
            finally:
                v2.close()

    def test_reopen_never_grants_implicit_consent(self):
        with tempfile.TemporaryDirectory() as tmp:
            opened = open_durable_vault(tmp, 'SYN-NOIMP', passphrase=PASS_1, create_if_missing=True)
            v = opened['vault']
            s = VaultStudy(v, 'SYN-NOIMP', 1, 'H1', 'X', keystore_path=opened['keystore_path'])
            s.consent('participation', True)
            s.add('SYN_PRIVATE_NOTE', 'reported_fact')
            s.consent('participation', False)
            v.close()

            reopened = open_durable_vault(tmp, 'SYN-NOIMP', passphrase=PASS_1)
            v2 = reopened['vault']
            try:
                s2 = VaultStudy(v2, 'SYN-NOIMP', 1, 'H1', 'X', keystore_path=reopened['keystore_path'])
                self.assertTrue(s2.reopened)
                self.assertFalse(v2.permitted('SYN-NOIMP', 'participation'))
                self.assertEqual(s2.s.events, [])
                with self.assertRaises(PermissionError):
                    s2.add('blocked', 'reported_fact')
                # Explicitly re-granting restores visibility of previously persisted events
                s2.consent('participation', True)
                self.assertEqual(len(s2.s.current_events()), 1)
                self.assertEqual(s2.s.current_events()[0]['assertions'][0]['text'], 'SYN_PRIVATE_NOTE')
            finally:
                v2.close()

    def test_reopen_rejects_wrong_owner_and_allocation_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            opened = open_durable_vault(tmp, 'SYN-OWN-A', passphrase=PASS_1, create_if_missing=True)
            v = opened['vault']
            VaultStudy(v, 'SYN-OWN-A', 1, 'H2', 'X')
            v.close()

            with self.assertRaises(KeyLifecycleError):
                open_durable_vault(tmp, 'SYN-OWN-B', passphrase=PASS_1)

            reopened = open_durable_vault(tmp, 'SYN-OWN-A', passphrase=PASS_1)
            try:
                with self.assertRaises(ValueError):
                    VaultStudy(reopened['vault'], 'SYN-OWN-A', 1, 'H1', 'X')
                with self.assertRaises(ValueError):
                    VaultStudy(reopened['vault'], 'SYN-OWN-A', 1, 'H2', 'Y')
            finally:
                reopened['vault'].close()

    def test_reopen_isolated_periods_same_owner(self):
        with tempfile.TemporaryDirectory() as tmp:
            opened = open_durable_vault(tmp, 'SYN-PER', passphrase=PASS_1, create_if_missing=True)
            v = opened['vault']
            s1 = VaultStudy(v, 'SYN-PER', 1, 'H1', 'X')
            s1.consent('participation', True)
            s1.add('Period one synthetic event.', 'reported_fact')
            s2 = VaultStudy(v, 'SYN-PER', 2, 'H2', 'Y')
            s2.add('Period two synthetic event.', 'reported_fact')
            v.close()

            reopened = open_durable_vault(tmp, 'SYN-PER', passphrase=PASS_1)
            v2 = reopened['vault']
            try:
                r1 = VaultStudy(v2, 'SYN-PER', 1, 'H1', 'X')
                r2 = VaultStudy(v2, 'SYN-PER', 2, 'H2', 'Y')
                self.assertEqual(r1.s.current_events()[0]['assertions'][0]['text'], 'Period one synthetic event.')
                self.assertEqual(r2.s.current_events()[0]['assertions'][0]['text'], 'Period two synthetic event.')
            finally:
                v2.close()

    def test_finish_without_research_metrics_allowed_and_export_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            v = Vault(Path(tmp) / 'vault.db', AESGCM.generate_key(bit_length=256))
            try:
                s = VaultStudy(v, 'SYN-NOMET', 1, 'H2', 'X')
                s.consent('participation', True)
                s.consent('local_ai', True)
                s.add('Synthetic note.', 'reported_fact')
                s.generate()
                s.review(0, 'accepted')
                s.approve()
                # Finish must succeed without optional research_metrics consent
                s.finish({'A1': '4'})
                self.assertTrue(s.s.finished)
                self.assertIsNone(s.metric)
                with self.assertRaises(PermissionError):
                    s.export()
            finally:
                v.close()


class KeyLifecycleTests(unittest.TestCase):
    def test_key_creation_wrong_passphrase_and_weak_passphrase(self):
        with tempfile.TemporaryDirectory() as tmp:
            ks_path = Path(tmp) / 'keystore.json'
            with self.assertRaises(ValueError):
                KeyStore.create(ks_path, 'SYN-KEY', 'short')
            with self.assertRaises(ValueError):
                KeyStore.create(ks_path, 'REAL-USER', PASS_1)
            ks, kid, ring, recovery = KeyStore.create(ks_path, 'SYN-KEY', PASS_1)
            self.assertTrue(recovery.startswith('MGR-'))
            meta = KeyStore.inspect(ks_path)
            self.assertEqual(meta['owner'], 'SYN-KEY')
            self.assertEqual(meta['active_key_id'], kid)
            self.assertNotIn(PASS_1, json.dumps(meta))
            with self.assertRaises(KeyLifecycleError):
                KeyStore.unlock_passphrase(ks_path, 'SYN-KEY', 'wrong-passphrase-123')

    def test_key_recovery_rotates_recovery_code_and_unlocks_vault(self):
        with tempfile.TemporaryDirectory() as tmp:
            opened = open_durable_vault(tmp, 'SYN-REC', passphrase=PASS_1, create_if_missing=True)
            old_recovery = opened['recovery_code']
            v = opened['vault']
            s = VaultStudy(v, 'SYN-REC', 1, 'H2', 'X')
            s.consent('participation', True)
            s.add('SYN_RECOVERABLE_EVENT', 'reported_fact')
            v.close()

            recovered = open_durable_vault(
                tmp, 'SYN-REC', recovery_code=old_recovery, new_passphrase=PASS_2
            )
            new_recovery = recovered['recovery_code']
            self.assertNotEqual(old_recovery, new_recovery)
            try:
                s2 = VaultStudy(recovered['vault'], 'SYN-REC', 1, 'H2', 'X')
                self.assertEqual(s2.s.current_events()[0]['assertions'][0]['text'], 'SYN_RECOVERABLE_EVENT')
            finally:
                recovered['vault'].close()

            # Old passphrase and old recovery code must both fail
            with self.assertRaises(KeyLifecycleError):
                open_durable_vault(tmp, 'SYN-REC', passphrase=PASS_1)
            with self.assertRaises(KeyLifecycleError):
                open_durable_vault(tmp, 'SYN-REC', recovery_code=old_recovery, new_passphrase=PASS_1)
            # New passphrase works
            ok = open_durable_vault(tmp, 'SYN-REC', passphrase=PASS_2)
            ok['vault'].close()

    def test_key_loss_and_destroyed_keystore_unrecoverable(self):
        with tempfile.TemporaryDirectory() as tmp:
            opened = open_durable_vault(tmp, 'SYN-LOSS', passphrase=PASS_1, create_if_missing=True)
            v = opened['vault']
            s = VaultStudy(v, 'SYN-LOSS', 1, 'H1', 'X')
            s.consent('participation', True)
            s.add('SYN_LOST_DATA', 'reported_fact')
            v.close()

            opened['keystore'].destroy()
            self.assertFalse(opened['keystore_path'].exists())
            with self.assertRaises(KeyLifecycleError):
                open_durable_vault(tmp, 'SYN-LOSS', passphrase=PASS_1)
            self.assertNotIn(b'SYN_LOST_DATA', (Path(tmp) / 'vault.db').read_bytes())

    def test_key_rotation_reencrypts_and_retires_old_key(self):
        with tempfile.TemporaryDirectory() as tmp:
            opened = open_durable_vault(tmp, 'SYN-ROT', passphrase=PASS_1, create_if_missing=True)
            v = opened['vault']
            ks = opened['keystore']
            old_kid = v.key_id
            s = VaultStudy(v, 'SYN-ROT', 1, 'H2', 'X')
            s.consent('participation', True)
            s.consent('local_ai', True)
            s.add('SYN_ROTATED_EVENT', 'reported_fact')
            s.generate()

            rot = rotate_vault_key(v, ks, PASS_1)
            self.assertNotEqual(rot['new_key_id'], old_kid)
            self.assertGreaterEqual(rot['reencrypted_records'], 2)
            key_ids_in_db = {r[0] for r in v.db.execute('SELECT DISTINCT key_id FROM records').fetchall()}
            self.assertEqual(key_ids_in_db, {rot['new_key_id']})
            v.close()

            # Reopen and verify records decrypt under rotated DEK
            reopened = open_durable_vault(tmp, 'SYN-ROT', passphrase=PASS_1)
            try:
                self.assertEqual(reopened['vault'].key_id, rot['new_key_id'])
                s2 = VaultStudy(reopened['vault'], 'SYN-ROT', 1, 'H2', 'X')
                self.assertEqual(s2.s.current_events()[0]['assertions'][0]['text'], 'SYN_ROTATED_EVENT')
                self.assertEqual(len(s2.s.rows), 1)
            finally:
                reopened['vault'].close()


class AtomicCoordinationTests(unittest.TestCase):
    def test_interrupted_add_rolls_back_both_vault_and_memory(self):
        with tempfile.TemporaryDirectory() as tmp:
            v = Vault(Path(tmp) / 'vault.db', AESGCM.generate_key(bit_length=256))
            try:
                s = VaultStudy(v, 'SYN-ATOM', 1, 'H2', 'X')
                s.consent('participation', True)
                s.consent('local_ai', True)
                s.add('Original synthetic event.', 'reported_fact')
                s.generate()
                s.review(0, 'accepted')
                s.approve()
                old_draft = s.draft
                old_approval = s.s.approval
                old_event_count = len(s.events)

                # Fail midway through add() right when deleting old draft
                with patch.object(v, 'delete', side_effect=sqlite3.OperationalError('disk full')):
                    with self.assertRaises(StorageError):
                        s.add('Second interrupted event.', 'reported_fact')

                # Neither vault nor memory should have the second event or lose the valid prior draft
                self.assertEqual(len(s.events), old_event_count)
                self.assertEqual(len(s.s.current_events()), 1)
                self.assertEqual(s.draft, old_draft)
                self.assertEqual(s.s.approval, old_approval)
                self.assertEqual(len(v.list_session_events('SYN-ATOM', s.session_id)), 1)
                self.assertIsNotNone(v.owner_read('SYN-ATOM', old_draft)['approval'])
            finally:
                v.close()

    def test_interrupted_correct_never_leaves_half_saved_revision(self):
        with tempfile.TemporaryDirectory() as tmp:
            v = Vault(Path(tmp) / 'vault.db', AESGCM.generate_key(bit_length=256))
            try:
                s = VaultStudy(v, 'SYN-CORR', 1, 'H2', 'X')
                s.consent('participation', True)
                s.consent('local_ai', True)
                s.add('Original note.', 'reported_fact')
                s.generate()
                s.review(0, 'accepted')
                s.approve()
                old_draft = s.draft

                with patch.object(v, 'upsert_session', side_effect=sqlite3.OperationalError('io error')):
                    with self.assertRaises(StorageError):
                        s.correct('E1', 'Half-saved correction.')

                self.assertEqual(len(s.events), 1)
                self.assertEqual(s.s.current_events()[0]['assertions'][0]['text'], 'Original note.')
                self.assertEqual(s.draft, old_draft)
                self.assertIsNotNone(s.s.approval)
                self.assertEqual(len(v.list_session_events('SYN-CORR', s.session_id)), 1)
            finally:
                v.close()

    def test_interrupted_generate_save_rolls_back(self):
        with tempfile.TemporaryDirectory() as tmp:
            v = Vault(Path(tmp) / 'vault.db', AESGCM.generate_key(bit_length=256))
            try:
                s = VaultStudy(v, 'SYN-GEN', 1, 'H2', 'X')
                s.consent('participation', True)
                s.consent('local_ai', True)
                s.add('Event for generation.', 'reported_fact')

                with patch.object(v, 'put', side_effect=sqlite3.OperationalError('write interrupted')):
                    with self.assertRaises(StorageError):
                        s.generate()

                self.assertIsNone(s.draft)
                self.assertEqual(s.s.rows, [])
                self.assertEqual(len(s.s.current_events()), 1)
            finally:
                v.close()

    def test_stale_draft_detected_and_cleared_on_reopen(self):
        with tempfile.TemporaryDirectory() as tmp:
            opened = open_durable_vault(tmp, 'SYN-STALE', passphrase=PASS_1, create_if_missing=True)
            v = opened['vault']
            s = VaultStudy(v, 'SYN-STALE', 1, 'H2', 'X')
            s.consent('participation', True)
            s.consent('local_ai', True)
            s.add('Event one.', 'reported_fact')
            s.generate()
            s.review(0, 'accepted')
            s.approve()
            # Simulate an out-of-band extra event injected in vault without clearing draft
            v.put(
                'SYN-STALE', 'event',
                {'event_id': 'E2', 'owner_id': 'SYN-STALE', 'journey_id': 'J1', 'revision': 1,
                 'recorded_at': datetime.now(timezone.utc).isoformat(), 'status': 'completed',
                 'time': {'earliest': None, 'latest': None}, 'ai_allowed': True,
                 'audiences': ['private'],
                 'assertions': [{'claim_id': 'A1', 'kind': 'reported_fact', 'text': 'Out of band.', 'source_id': 'E2'}]},
                session_id=s.session_id,
            )
            v.close()

            reopened = open_durable_vault(tmp, 'SYN-STALE', passphrase=PASS_1)
            try:
                s2 = VaultStudy(reopened['vault'], 'SYN-STALE', 1, 'H2', 'X')
                # Stale draft & approval must be invalidated automatically on reopen
                self.assertIsNone(s2.draft)
                self.assertIsNone(s2.s.approval)
                self.assertEqual(s2.s.rows, [])
                self.assertEqual(len(s2.s.current_events()), 2)
            finally:
                reopened['vault'].close()


class SchemaMigrationTests(unittest.TestCase):
    def test_v1_to_v2_migration_preserves_sources_and_invalidates_derived(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / 'legacy.db'
            key = AESGCM.generate_key(bit_length=256)
            ids = _create_legacy_v1_db(db_path, key, owner='SYN-LEGACY')

            # auto_migrate=False must fail closed on v1 DB
            with self.assertRaises(SchemaVersionError):
                Vault(db_path, key, auto_migrate=False)

            v = Vault(db_path, key)
            try:
                info = v.schema_info()
                self.assertEqual(info['user_version'], SCHEMA_VERSION)
                self.assertTrue(info['migration_report']['migrated'])
                self.assertEqual(info['migration_report']['invalidated_derived'], 3)  # role_graph, story, metrics
                # Sources and consents preserved
                self.assertTrue(v.permitted('SYN-LEGACY', 'participation'))
                self.assertTrue(v.permitted('SYN-LEGACY', 'local_ai'))
                self.assertEqual(v.owner_read('SYN-LEGACY', ids['event'])['text'], 'SYN_V1_SOURCE')
                # Derived records invalidated
                for derived_key in ('role_graph', 'story', 'metrics'):
                    with self.assertRaises(KeyError):
                        v.owner_read('SYN-LEGACY', ids[derived_key])
            finally:
                v.close()

    def test_unsupported_future_schema_version_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / 'future.db'
            conn = sqlite3.connect(db_path)
            conn.execute('PRAGMA user_version = 99')
            conn.close()
            with self.assertRaises(SchemaVersionError):
                Vault(db_path, AESGCM.generate_key(bit_length=256))


class RetentionBackupWithdrawalTests(unittest.TestCase):
    def test_retention_purge_expired_cascades(self):
        with tempfile.TemporaryDirectory() as tmp:
            v = Vault(Path(tmp) / 'vault.db', AESGCM.generate_key(bit_length=256))
            try:
                v.register('SYN-RET')
                v.consent('SYN-RET', 'participation', True, 'v1')
                past = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
                future = (datetime.now(timezone.utc) + timedelta(days=30)).isoformat()
                old_ev = v.put('SYN-RET', 'event', {'t': 'old'}, expires_at=past)
                old_story = v.put('SYN-RET', 'story', {'t': 'derived'}, [old_ev], expires_at=future)
                keep_ev = v.put('SYN-RET', 'event', {'t': 'keep'}, expires_at=future)
                removed = v.purge_expired()
                self.assertEqual(removed, 2)
                with self.assertRaises(KeyError):
                    v.owner_read('SYN-RET', old_ev)
                with self.assertRaises(KeyError):
                    v.owner_read('SYN-RET', old_story)
                self.assertEqual(v.owner_read('SYN-RET', keep_ev)['t'], 'keep')
            finally:
                v.close()

    def test_backup_verify_tamper_restore_and_expiry(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            active_dir = base / 'active'
            backup_root = base / 'backups'
            restored_dir = base / 'restored'

            opened = open_durable_vault(active_dir, 'SYN-BKP', passphrase=PASS_1, create_if_missing=True)
            v = opened['vault']
            s = VaultStudy(v, 'SYN-BKP', 1, 'H2', 'X', keystore_path=opened['keystore_path'])
            s.consent('participation', True)
            s.consent('local_ai', True)
            s.add('SYN_BACKUP_EVENT', 'reported_fact')
            s.generate()
            s.review(0, 'accepted')
            s.approve()

            bkp = create_backup(v, backup_root, keystore_path=opened['keystore_path'], retention_days=7)
            manifest = verify_backup(bkp['path'])
            self.assertEqual(manifest['backup_id'], bkp['backup_id'])

            # Restore to a clean directory and reopen
            restore_backup(bkp['path'], restored_dir)
            r_opened = open_durable_vault(restored_dir, 'SYN-BKP', passphrase=PASS_1)
            try:
                rs = VaultStudy(r_opened['vault'], 'SYN-BKP', 1, 'H2', 'X')
                self.assertEqual(rs.s.current_events()[0]['assertions'][0]['text'], 'SYN_BACKUP_EVENT')
                self.assertIsNotNone(rs.s.approval)
            finally:
                r_opened['vault'].close()

            # Tampering backup triggers checksum failure
            tampered_db = bkp['path'] / 'vault.db'
            original_bytes = tampered_db.read_bytes()
            tampered_db.write_bytes(original_bytes + b'X')
            with self.assertRaises(ValueError):
                verify_backup(bkp['path'])
            tampered_db.write_bytes(original_bytes)

            # Purging expired backups removes directory and marks registry purged
            future_cutoff = (datetime.now(timezone.utc) + timedelta(days=10)).isoformat()
            purged = purge_expired_backups(v, as_of=future_cutoff)
            self.assertEqual(purged, [bkp['backup_id']])
            self.assertFalse(bkp['path'].exists())
            self.assertEqual(v.list_backups(active_only=True), [])
            v.close()

    def test_withdrawal_purges_active_single_owner_backup_and_keystore(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            active_dir = base / 'active'
            backup_root = base / 'backups'
            opened = open_durable_vault(active_dir, 'SYN-WD1', passphrase=PASS_1, create_if_missing=True)
            v = opened['vault']
            s = VaultStudy(v, 'SYN-WD1', 1, 'H2', 'X', keystore_path=opened['keystore_path'])
            s.consent('participation', True)
            s.add('SYN_WITHDRAW_SECRET', 'reported_fact')
            bkp = create_backup(v, backup_root, keystore_path=opened['keystore_path'])
            self.assertTrue(bkp['path'].exists())

            report = s.withdraw()
            self.assertEqual(report['active_records_remaining'], 0)
            self.assertTrue(report['keystore_destroyed'])
            self.assertEqual(report['backups'][bkp['backup_id']], 'backup_destroyed')
            self.assertFalse(bkp['path'].exists())
            self.assertFalse(opened['keystore_path'].exists())
            v.close()

    def test_withdrawal_purges_owner_from_multi_owner_backup_preserving_other_owner(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            key = AESGCM.generate_key(bit_length=256)
            v = Vault(base / 'shared.db', key)
            try:
                s1 = VaultStudy(v, 'SYN-ONE', 1, 'H1', 'X')
                s1.consent('participation', True)
                s1.add('SYN_OWNER_ONE_SECRET', 'reported_fact')

                s2 = VaultStudy(v, 'SYN-TWO', 1, 'H2', 'Y')
                s2.consent('participation', True)
                s2.add('SYN_OWNER_TWO_KEEP', 'reported_fact')

                bkp = create_backup(v, base / 'backups')
                report = withdraw_everywhere(v, 'SYN-ONE')
                self.assertEqual(report['active_records_remaining'], 0)
                self.assertEqual(report['backups'][bkp['backup_id']], 'owner_purged_in_place')

                # Backup manifest checksum stays valid after in-place owner purge
                manifest = verify_backup(bkp['path'])
                self.assertIn('SYN-ONE', manifest['purged_owners'])

                # Verify backup DB has 0 records for SYN-ONE and preserves SYN-TWO
                b_vault = Vault(bkp['path'] / 'vault.db', key)
                try:
                    self.assertEqual(b_vault.db.execute("SELECT COUNT(*) FROM records WHERE owner='SYN-ONE'").fetchone()[0], 0)
                    r2 = VaultStudy(b_vault, 'SYN-TWO', 1, 'H2', 'Y')
                    self.assertEqual(r2.s.current_events()[0]['assertions'][0]['text'], 'SYN_OWNER_TWO_KEEP')
                finally:
                    b_vault.close()
            finally:
                v.close()


class RecoverableInterfaceHTTPTests(unittest.TestCase):
    def test_recoverable_errors_backup_and_durable_restart_http(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            vault_dir = base / 'vault'
            backup_dir = base / 'backups'

            def run_server(backend_fn, ready_evt, box):
                opened = open_durable_vault(vault_dir, 'SYN-UI', passphrase=PASS_1, create_if_missing=True)
                v = opened['vault']
                with HTTPServer(('127.0.0.1', 0), Handler) as srv:
                    srv.durable = True
                    srv.keystore_path = opened['keystore_path']
                    srv.backup_dir = backup_dir
                    srv.session = VaultStudy(v, 'SYN-UI', 1, 'H2', 'X', backend_fn, keystore_path=opened['keystore_path'])
                    srv.secret = 'ui-test-secret'
                    srv.capability = secrets.token_urlsafe(32)
                    box['srv'] = srv
                    ready_evt.set()
                    srv.serve_forever()
                v.close()

            def make_client(url):
                cookie = {'v': ''}
                def req(path='/', action=None, **kw):
                    data = None if action is None else urllib.parse.urlencode(dict(token=app.TOKEN, action=action, **kw)).encode()
                    headers = {'Cookie': cookie['v']} if cookie['v'] else {}
                    r = urllib.request.Request(url + path, data=data, headers=headers)
                    try:
                        with urllib.request.urlopen(r, timeout=5) as resp:
                            sc = resp.headers.get('Set-Cookie', '')
                            if sc.startswith('mg='):
                                cookie['v'] = sc.split(';')[0]
                            return resp.status, resp.read().decode()
                    except urllib.error.HTTPError as e:
                        return e.code, e.read().decode()
                return req

            # Round 1: exercise PermissionError, timeout, unavailable, malformed, StorageError, success & backup
            mode = {'kind': 'timeout'}
            def flaky_backend(prompt):
                if mode['kind'] == 'timeout':
                    raise TimeoutError('timed out')
                if mode['kind'] == 'unavailable':
                    raise OSError('connection refused')
                if mode['kind'] == 'malformed':
                    raise json.JSONDecodeError('bad json', '{', 0)
                return {'sentences': [{'text': 'SYN_UI_EVENT', 'ids': ['E1@1:A1'], 'modality': 'reported'}]}, {'backend': 'mock', 'actual_llm': False}

            box1 = {}
            ready1 = threading.Event()
            t1 = threading.Thread(target=run_server, args=(flaky_backend, ready1, box1), daemon=True)
            t1.start()
            self.assertTrue(ready1.wait(5))
            srv1 = box1['srv']
            req1 = make_client(f'http://127.0.0.1:{srv1.server_port}')
            try:
                st, _ = req1(action='login', secret='ui-test-secret')
                self.assertEqual(st, 200)
                self.assertEqual(req1(action='consent', purpose='participation', allowed='yes')[0], 200)
                self.assertEqual(req1(action='add', text='SYN_UI_EVENT', kind='reported_fact', date='')[0], 200)

                # PermissionError returns 403 WITH recoverable HTML UI & preserved event
                st, body = req1(action='generate')
                self.assertEqual(st, 403)
                self.assertIn('SYN_UI_EVENT', body)
                self.assertIn('Persetujuan dan data', body)

                self.assertEqual(req1(action='consent', purpose='local_ai', allowed='yes')[0], 200)

                # Model timeout -> 400 with timeout guidance and preserved source event
                mode['kind'] = 'timeout'
                st, body = req1(action='generate')
                self.assertEqual(st, 400)
                self.assertIn('Waktu tunggu model lokal habis', body)
                self.assertIn('SYN_UI_EVENT', body)

                # Model unavailable -> 400 with Ollama guidance and preserved source event
                mode['kind'] = 'unavailable'
                st, body = req1(action='generate')
                self.assertEqual(st, 400)
                self.assertIn('Model lokal tidak tersedia', body)
                self.assertIn('SYN_UI_EVENT', body)

                # Malformed output -> 400 with format guidance and preserved source event
                mode['kind'] = 'malformed'
                st, body = req1(action='generate')
                self.assertEqual(st, 400)
                self.assertIn('Keluaran model tidak sesuai format', body)
                self.assertIn('SYN_UI_EVENT', body)

                # StorageError -> 503 with recoverable HTML UI and unchanged session
                with patch.object(srv1.session.v, 'put', side_effect=sqlite3.OperationalError('disk error')):
                    st, body = req1(action='add', text='SHOULD_ROLLBACK', kind='reported_fact', date='')
                self.assertEqual(st, 503)
                self.assertIn('Penyimpanan lokal gagal', body)
                self.assertIn('SYN_UI_EVENT', body)
                self.assertNotIn('SHOULD_ROLLBACK', body)

                # Recover & succeed
                mode['kind'] = 'ok'
                self.assertEqual(req1(action='generate')[0], 200)
                self.assertEqual(req1(action='review', i=0, decision='accepted', text='SYN_UI_EVENT')[0], 200)
                self.assertEqual(req1(action='approve')[0], 200)
                st, body = req1(action='backup')
                self.assertEqual(st, 200)
                self.assertIn('Cadangan terenkripsi tersimpan:', body)
            finally:
                srv1.shutdown()
                t1.join(5)

            # Round 2: restart against same durable vault_dir -> session reopened with approval intact
            box2 = {}
            ready2 = threading.Event()
            t2 = threading.Thread(target=run_server, args=(None, ready2, box2), daemon=True)
            t2.start()
            self.assertTrue(ready2.wait(5))
            srv2 = box2['srv']
            req2 = make_client(f'http://127.0.0.1:{srv2.server_port}')
            try:
                st, body = req2(action='login', secret='ui-test-secret')
                self.assertEqual(st, 200)
                self.assertIn('dibuka ulang', body)
                self.assertIn('SYN_UI_EVENT', body)
                self.assertIn('Versi privat disetujui.', body)
            finally:
                srv2.shutdown()
                t2.join(5)


if __name__ == '__main__':
    unittest.main()
