"""Operational data lifecycle for local synthetic vaults: durable open, key rotation, backups, retention, and withdrawal.

Not a production backup/DRM/HSM system. Deletion cannot erase unregistered copies
or OS/SSD-level snapshots outside this application's control.
"""
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import sqlite3

from keystore import KeyLifecycleError, KeyStore
from vault import SCHEMA_VERSION, Vault, now

BACKUP_SCHEMA = 'mygrace-backup-v1'


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as handle:
        for chunk in iter(lambda: handle.read(65536), b''):
            h.update(chunk)
    return h.hexdigest()


def _overwrite_and_unlink(path: Path):
    if not path.is_file():
        return
    try:
        size = max(path.stat().st_size, 256)
        with path.open('r+b') as handle:
            handle.write(b'\x00' * size)
            handle.flush()
            os.fsync(handle.fileno())
    except OSError:
        pass
    try:
        path.unlink()
    except OSError:
        pass


def open_durable_vault(
    vault_dir,
    owner: str,
    *,
    passphrase: str | None = None,
    recovery_code: str | None = None,
    new_passphrase: str | None = None,
    create_if_missing: bool = False,
    auto_migrate: bool = True,
):
    """Open, initialize, or recover a durable owner-bound vault directory.

    Returns dict(vault, keystore, vault_path, keystore_path, created, recovered, recovery_code).
    `recovery_code` in the returned dict is non-None only on initial creation or recovery.
    """
    base = Path(vault_dir)
    base.mkdir(parents=True, exist_ok=True)
    ks_path = base / 'keystore.json'
    db_path = base / 'vault.db'
    created = False
    recovered = False
    issued_recovery_code = None

    if recovery_code:
        if not new_passphrase:
            raise ValueError('A new passphrase is required when recovering with a recovery code.')
        ks, active_kid, key_ring, issued_recovery_code = KeyStore.recover(ks_path, owner, recovery_code, new_passphrase)
        recovered = True
    elif ks_path.exists():
        if not passphrase:
            raise KeyLifecycleError('Passphrase required to unlock existing durable vault.')
        ks, active_kid, key_ring = KeyStore.unlock_passphrase(ks_path, owner, passphrase)
    else:
        if db_path.exists():
            raise KeyLifecycleError('Vault database exists without keystore.json; encrypted records are unrecoverable.')
        if not create_if_missing:
            raise KeyLifecycleError('Durable vault does not exist and creation was not requested.')
        if not passphrase:
            raise ValueError('Passphrase required to initialize a durable vault.')
        ks, active_kid, key_ring, issued_recovery_code = KeyStore.create(ks_path, owner, passphrase)
        created = True

    vault = Vault(db_path, key_ring[active_kid], key_id=active_kid, key_ring=key_ring, auto_migrate=auto_migrate)
    return {
        'vault': vault,
        'keystore': ks,
        'vault_path': db_path,
        'keystore_path': ks_path,
        'created': created,
        'recovered': recovered,
        'recovery_code': issued_recovery_code,
    }


def rotate_vault_key(vault: Vault, keystore: KeyStore, passphrase: str, *, recovery_code: str | None = None, drop_old: bool = True):
    """Crash-safe two-phase DEK rotation across keystore and vault.

    Phase 1: Stage new DEK in keystore (old DEK remains usable if interrupted).
    Phase 2: Atomically re-encrypt all vault records under the new DEK.
    Phase 3: Promote new DEK to active in keystore and retire/drop old DEK.
    """
    new_key_id, new_dek, new_recovery = keystore.prepare_rotation(passphrase, recovery_code=recovery_code)
    reencrypted = vault.reencrypt_all(new_key_id, new_dek)
    keystore.commit_rotation(new_key_id, drop_old=drop_old)
    if drop_old:
        vault.key_ring = {new_key_id: new_dek}
        vault.ciphers = {new_key_id: vault.ciphers[new_key_id]}
    return {
        'new_key_id': new_key_id,
        'reencrypted_records': reencrypted,
        'new_recovery_code': new_recovery,
        'rotation_count': int(keystore.doc.get('rotation_count', 0)),
    }


def create_backup(vault: Vault, backup_root, *, keystore_path=None, retention_days: int = 30, now_dt: datetime | None = None) -> dict:
    """Create a consistent SQLite online backup + keystore snapshot with SHA-256 manifest."""
    ts = now_dt or datetime.now(timezone.utc)
    backup_id = f"bkp-{ts.strftime('%Y%m%dT%H%M%SZ')}-{secrets.token_hex(4)}"
    dest = Path(backup_root) / backup_id
    dest.mkdir(parents=True, exist_ok=False)
    dst_db = dest / 'vault.db'
    dst_conn = sqlite3.connect(dst_db)
    try:
        vault.db.backup(dst_conn)
    finally:
        dst_conn.close()
    try:
        os.chmod(dst_db, 0o600)
    except OSError:
        pass

    files = {'vault.db': _sha256_file(dst_db)}
    if keystore_path is not None and Path(keystore_path).is_file():
        dst_ks = dest / 'keystore.json'
        shutil.copy2(keystore_path, dst_ks)
        try:
            os.chmod(dst_ks, 0o600)
        except OSError:
            pass
        files['keystore.json'] = _sha256_file(dst_ks)

    expires_at = (ts + timedelta(days=retention_days)).isoformat() if retention_days is not None else None
    manifest = {
        'schema': BACKUP_SCHEMA,
        'backup_id': backup_id,
        'synthetic_only': True,
        'schema_version': SCHEMA_VERSION,
        'created_at': ts.isoformat(),
        'expires_at': expires_at,
        'files': files,
        'purged_owners': [],
    }
    manifest_path = dest / 'backup_manifest.json'
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True), encoding='utf-8')
    vault.register_backup(backup_id, dest, files['vault.db'], expires_at=expires_at)
    return {'backup_id': backup_id, 'path': dest, 'manifest': manifest}


def verify_backup(backup_dir) -> dict:
    """Verify backup manifest integrity and file SHA-256 digests."""
    dest = Path(backup_dir)
    manifest_path = dest / 'backup_manifest.json'
    if not manifest_path.is_file():
        raise ValueError('Backup manifest missing.')
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    if manifest.get('schema') != BACKUP_SCHEMA:
        raise ValueError('Unsupported backup manifest schema.')
    files = manifest.get('files', {})
    if 'vault.db' not in files:
        raise ValueError('Backup manifest missing vault.db digest.')
    for name, expected in files.items():
        target = dest / name
        if not target.is_file():
            raise ValueError(f'Backup file missing: {name}')
        actual = _sha256_file(target)
        if actual != expected:
            raise ValueError(f'Backup checksum mismatch for {name}')
    return manifest


def restore_backup(backup_dir, target_dir, *, overwrite: bool = False) -> dict:
    """Verify a backup and restore vault.db (+ keystore.json if present) into target_dir."""
    manifest = verify_backup(backup_dir)
    src = Path(backup_dir)
    dst = Path(target_dir)
    dst.mkdir(parents=True, exist_ok=True)
    for name in manifest['files']:
        out_path = dst / name
        if out_path.exists() and not overwrite:
            raise FileExistsError(f'Target file already exists: {out_path}')
    restored = []
    for name in manifest['files']:
        out_path = dst / name
        tmp = dst / f'.restore-{name}-{secrets.token_hex(6)}.tmp'
        shutil.copy2(src / name, tmp)
        os.replace(tmp, out_path)
        try:
            os.chmod(out_path, 0o600)
        except OSError:
            pass
        restored.append(name)
    return {'backup_id': manifest['backup_id'], 'target_dir': dst, 'restored_files': restored}


def _purge_backup_dir(backup_dir: Path):
    if not backup_dir.exists():
        return
    for item in sorted(backup_dir.rglob('*'), reverse=True):
        if item.is_file():
            _overwrite_and_unlink(item)
        elif item.is_dir():
            try:
                item.rmdir()
            except OSError:
                pass
    try:
        backup_dir.rmdir()
    except OSError:
        pass


def purge_expired_backups(vault: Vault, *, as_of: str | None = None) -> list[str]:
    """Delete expired backup copies and mark them purged in the active vault registry."""
    cutoff = as_of or now()
    purged = []
    for entry in vault.list_backups(active_only=True):
        exp = entry.get('expires_at')
        if exp and exp <= cutoff:
            _purge_backup_dir(Path(entry['path']))
            vault.mark_backup_purged(entry['backup_id'])
            purged.append(entry['backup_id'])
    return purged


def _withdraw_from_backup_copy(backup_dir: Path, owner: str) -> str:
    """Remove withdrawn owner data from a backup copy; destroy single-owner backup+keystore entirely."""
    if not backup_dir.exists():
        return 'already_absent'
    db_path = backup_dir / 'vault.db'
    ks_path = backup_dir / 'keystore.json'
    manifest_path = backup_dir / 'backup_manifest.json'

    # If the backup's keystore belongs exclusively to this owner, purge the entire backup copy.
    if ks_path.is_file():
        try:
            ks_doc = json.loads(ks_path.read_text(encoding='utf-8'))
            if ks_doc.get('owner') == owner:
                _purge_backup_dir(backup_dir)
                return 'backup_destroyed'
        except (OSError, ValueError):
            pass

    if not db_path.is_file():
        return 'already_absent'

    conn = sqlite3.connect(db_path, isolation_level=None)
    try:
        conn.execute('PRAGMA foreign_keys=ON')
        conn.execute('PRAGMA secure_delete=ON')
        subjects = [r[0] for r in conn.execute('SELECT id FROM subjects').fetchall()]
        if owner not in subjects:
            return 'owner_not_present'
        if subjects == [owner]:
            conn.close()
            _purge_backup_dir(backup_dir)
            return 'backup_destroyed'
        conn.execute('BEGIN IMMEDIATE')
        try:
            tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if 'sessions' in tables:
                conn.execute(
                    "UPDATE sessions SET status='withdrawn', state_record_id=NULL, draft_record_id=NULL, metric_record_id=NULL, updated_at=? WHERE owner=?",
                    (now(), owner),
                )
            conn.execute('DELETE FROM deps WHERE parent IN (SELECT id FROM records WHERE owner=?) OR child IN (SELECT id FROM records WHERE owner=?)', (owner, owner))
            conn.execute('DELETE FROM records WHERE owner=?', (owner,))
            conn.execute('DELETE FROM consent WHERE owner=?', (owner,))
            conn.execute('UPDATE subjects SET active=0 WHERE id=?', (owner,))
            conn.execute('INSERT INTO audit(owner,action,purpose,stamp) VALUES(?,?,?,?)', (owner, 'withdraw_backup', '', now()))
            conn.execute('COMMIT')
        except Exception:
            conn.execute('ROLLBACK')
            raise
        conn.execute('VACUUM')
    finally:
        try:
            conn.close()
        except sqlite3.Error:
            pass

    if manifest_path.is_file():
        try:
            manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
            manifest.setdefault('files', {})['vault.db'] = _sha256_file(db_path)
            purged_owners = set(manifest.get('purged_owners', []))
            purged_owners.add(owner)
            manifest['purged_owners'] = sorted(purged_owners)
            manifest['updated_at'] = now()
            manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True), encoding='utf-8')
        except (OSError, ValueError):
            pass
    return 'owner_purged_in_place'


def withdraw_everywhere(vault: Vault, owner: str, *, keystore_path=None, backup_paths=()) -> dict:
    """Withdraw a synthetic owner across the active vault, registered backups, and single-owner keystore."""
    backups = vault.list_backups(active_only=True)
    vault.withdraw(owner)

    backup_results = {}
    seen_paths = set()
    for entry in backups:
        bpath = Path(entry['path'])
        seen_paths.add(bpath.resolve())
        outcome = _withdraw_from_backup_copy(bpath, owner)
        backup_results[entry['backup_id']] = outcome
        if outcome in ('backup_destroyed', 'already_absent'):
            vault.mark_backup_purged(entry['backup_id'])

    for extra in backup_paths:
        bpath = Path(extra)
        if bpath.resolve() in seen_paths:
            continue
        backup_results[str(bpath)] = _withdraw_from_backup_copy(bpath, owner)

    keystore_destroyed = False
    if keystore_path is not None:
        ks_path = Path(keystore_path)
        if ks_path.is_file():
            try:
                ks_doc = json.loads(ks_path.read_text(encoding='utf-8'))
                if ks_doc.get('owner') == owner:
                    KeyStore(ks_path, ks_doc).destroy()
                    keystore_destroyed = True
            except (OSError, ValueError):
                pass

    return {
        'owner': owner,
        'active_records_remaining': vault.db.execute('SELECT COUNT(*) FROM records WHERE owner=?', (owner,)).fetchone()[0],
        'backups': backup_results,
        'keystore_destroyed': keystore_destroyed,
    }
