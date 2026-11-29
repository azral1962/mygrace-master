"""Local synthetic-only key lifecycle, envelope wrapping, recovery, and rotation.

Not institutional KMS or production HSM security. All keys govern synthetic
local vaults only. Never log or return raw key material in user interfaces.
"""
import base64
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import secrets

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

KEYSTORE_SCHEMA = 'mygrace-keystore-v1'
OWNER_RE = re.compile(r'SYN-[A-Za-z0-9-]{1,24}')
MIN_PASSPHRASE_LEN = 12
DEFAULT_SCRYPT = {'n': 16384, 'r': 8, 'p': 1, 'dklen': 32}


class KeyLifecycleError(PermissionError):
    """Explicit key ownership, unlock, recovery, loss, or rotation failure."""


def _now():
    return datetime.now(timezone.utc).isoformat()


def _b64e(data: bytes) -> str:
    return base64.b64encode(data).decode('ascii')


def _b64d(text: str) -> bytes:
    return base64.b64decode(text.encode('ascii'))


def _check_owner(owner: str):
    if not isinstance(owner, str) or not OWNER_RE.fullmatch(owner):
        raise ValueError('Synthetic owner ID (SYN-...) required for keystore.')


def _check_passphrase(passphrase: str):
    if not isinstance(passphrase, str) or len(passphrase) < MIN_PASSPHRASE_LEN:
        raise ValueError(f'Passphrase must be at least {MIN_PASSPHRASE_LEN} characters.')


def _derive_kek(secret_text: str, salt: bytes, params: dict) -> bytes:
    return hashlib.scrypt(
        secret_text.encode('utf-8'),
        salt=salt,
        n=int(params['n']),
        r=int(params['r']),
        p=int(params['p']),
        dklen=int(params.get('dklen', 32)),
    )


def _wrap_dek(dek: bytes, secret_text: str, owner: str, slot: str, key_id: str, version: int, params: dict) -> dict:
    salt = os.urandom(16)
    kek = _derive_kek(secret_text, salt, params)
    nonce = os.urandom(12)
    aad = json.dumps([KEYSTORE_SCHEMA, owner, 'dek-wrap', slot, key_id, version]).encode('utf-8')
    wrapped = AESGCM(kek).encrypt(nonce, dek, aad)
    return {
        'kdf': 'scrypt',
        'kdf_params': dict(params),
        'salt': _b64e(salt),
        'nonce': _b64e(nonce),
        'wrapped': _b64e(wrapped),
        'updated_at': _now(),
    }


def _unwrap_dek(slot_doc: dict, secret_text: str, owner: str, slot: str, key_id: str, version: int) -> bytes:
    if slot_doc.get('kdf') != 'scrypt':
        raise KeyLifecycleError('Unsupported keystore KDF.')
    params = slot_doc['kdf_params']
    salt = _b64d(slot_doc['salt'])
    nonce = _b64d(slot_doc['nonce'])
    wrapped = _b64d(slot_doc['wrapped'])
    kek = _derive_kek(secret_text, salt, params)
    aad = json.dumps([KEYSTORE_SCHEMA, owner, 'dek-wrap', slot, key_id, version]).encode('utf-8')
    try:
        return AESGCM(kek).decrypt(nonce, wrapped, aad)
    except InvalidTag as exc:
        raise KeyLifecycleError(f'Invalid {slot} credential or tampered keystore.') from exc


def generate_recovery_code() -> str:
    """Generate a 160-bit formatted recovery code returned once at creation/recovery."""
    raw = secrets.token_hex(20).upper()
    groups = [raw[i:i + 4] for i in range(0, len(raw), 4)]
    return 'MGR-' + '-'.join(groups)


def _normalize_recovery_code(code: str) -> str:
    if not isinstance(code, str) or not code.strip():
        raise KeyLifecycleError('Recovery code is required.')
    return code.strip().upper()


def _atomic_write_json(path: Path, doc: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.parent / f'.{path.name}.{secrets.token_hex(8)}.tmp'
    data = json.dumps(doc, ensure_ascii=False, indent=2, sort_keys=True).encode('utf-8')
    try:
        with tmp.open('wb') as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
        os.replace(tmp, path)
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass


def _read_doc(path: Path) -> dict:
    if not path.is_file():
        raise KeyLifecycleError('Keystore missing; encrypted vault cannot be recovered without a valid keystore.')
    try:
        doc = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError) as exc:
        raise KeyLifecycleError('Keystore corrupted or unreadable; vault keys lost.') from exc
    if not isinstance(doc, dict) or doc.get('schema') != KEYSTORE_SCHEMA:
        raise KeyLifecycleError('Unsupported or corrupted keystore schema.')
    if doc.get('destroyed'):
        raise KeyLifecycleError('Keystore has been destroyed; data is permanently unrecoverable.')
    return doc


class KeyStore:
    """Owner-bound local envelope keystore supporting passphrase, recovery, rotation, and erasure."""

    def __init__(self, path, doc: dict):
        self.path = Path(path)
        self.doc = doc

    @property
    def owner(self) -> str:
        return self.doc['owner']

    @property
    def active_key_id(self) -> str:
        return self.doc['active_key_id']

    @property
    def active_version(self) -> int:
        return int(self.doc['keys'][self.active_key_id]['version'])

    @classmethod
    def inspect(cls, path) -> dict:
        doc = _read_doc(Path(path))
        active = doc['active_key_id']
        return {
            'schema': doc['schema'],
            'owner': doc['owner'],
            'active_key_id': active,
            'active_version': int(doc['keys'][active]['version']),
            'key_ids': sorted(doc['keys'].keys()),
            'rotation_count': int(doc.get('rotation_count', 0)),
            'recovery_count': int(doc.get('recovery_count', 0)),
            'destroyed': bool(doc.get('destroyed', False)),
        }

    @classmethod
    def create(cls, path, owner: str, passphrase: str, *, kdf_params: dict | None = None):
        path = Path(path)
        if path.exists():
            raise FileExistsError(f'Keystore already exists at {path}')
        _check_owner(owner)
        _check_passphrase(passphrase)
        params = dict(kdf_params or DEFAULT_SCRYPT)
        dek = AESGCM.generate_key(bit_length=256)
        key_id = f'dek-v1-{secrets.token_hex(6)}'
        recovery_code = generate_recovery_code()
        now = _now()
        doc = {
            'schema': KEYSTORE_SCHEMA,
            'owner': owner,
            'created_at': now,
            'updated_at': now,
            'active_key_id': key_id,
            'rotation_count': 0,
            'recovery_count': 0,
            'destroyed': False,
            'keys': {
                key_id: {
                    'version': 1,
                    'status': 'active',
                    'created_at': now,
                    'slots': {
                        'passphrase': _wrap_dek(dek, passphrase, owner, 'passphrase', key_id, 1, params),
                        'recovery': _wrap_dek(dek, recovery_code, owner, 'recovery', key_id, 1, params),
                    },
                }
            },
        }
        _atomic_write_json(path, doc)
        return cls(path, doc), key_id, {key_id: dek}, recovery_code

    @classmethod
    def unlock_passphrase(cls, path, owner: str, passphrase: str):
        _check_owner(owner)
        if not isinstance(passphrase, str) or not passphrase:
            raise KeyLifecycleError('Passphrase required to unlock keystore.')
        doc = _read_doc(Path(path))
        if doc.get('owner') != owner:
            raise KeyLifecycleError('Keystore owner mismatch; refusing cross-owner key access.')
        key_ring = {}
        for key_id, meta in doc['keys'].items():
            if meta.get('status') == 'revoked':
                continue
            key_ring[key_id] = _unwrap_dek(meta['slots']['passphrase'], passphrase, owner, 'passphrase', key_id, int(meta['version']))
        active_key_id = doc['active_key_id']
        if active_key_id not in key_ring:
            raise KeyLifecycleError('Active DEK unavailable in keystore.')
        return cls(path, doc), active_key_id, key_ring

    @classmethod
    def recover(cls, path, owner: str, recovery_code: str, new_passphrase: str, *, kdf_params: dict | None = None):
        """Recover DEKs via recovery code, set new passphrase, and rotate recovery code."""
        _check_owner(owner)
        _check_passphrase(new_passphrase)
        normalized = _normalize_recovery_code(recovery_code)
        path = Path(path)
        doc = _read_doc(path)
        if doc.get('owner') != owner:
            raise KeyLifecycleError('Keystore owner mismatch; recovery refused.')
        params = dict(kdf_params or DEFAULT_SCRYPT)
        new_recovery_code = generate_recovery_code()
        key_ring = {}
        for key_id, meta in doc['keys'].items():
            if meta.get('status') == 'revoked':
                continue
            version = int(meta['version'])
            dek = _unwrap_dek(meta['slots']['recovery'], normalized, owner, 'recovery', key_id, version)
            key_ring[key_id] = dek
            meta['slots']['passphrase'] = _wrap_dek(dek, new_passphrase, owner, 'passphrase', key_id, version, params)
            meta['slots']['recovery'] = _wrap_dek(dek, new_recovery_code, owner, 'recovery', key_id, version, params)
        active_key_id = doc['active_key_id']
        if active_key_id not in key_ring:
            raise KeyLifecycleError('Active DEK unavailable during recovery.')
        doc['recovery_count'] = int(doc.get('recovery_count', 0)) + 1
        doc['updated_at'] = _now()
        _atomic_write_json(path, doc)
        return cls(path, doc), active_key_id, key_ring, new_recovery_code

    def prepare_rotation(self, passphrase: str, recovery_code: str | None = None, *, kdf_params: dict | None = None):
        """Stage a new DEK in the keystore while retaining the previous active DEK for crash-safe re-encryption."""
        if self.doc.get('destroyed'):
            raise KeyLifecycleError('Cannot rotate a destroyed keystore.')
        # Verify caller owns the current passphrase before minting a new DEK.
        active_meta = self.doc['keys'][self.active_key_id]
        _unwrap_dek(active_meta['slots']['passphrase'], passphrase, self.owner, 'passphrase', self.active_key_id, int(active_meta['version']))
        if recovery_code is not None:
            normalized_recovery = _normalize_recovery_code(recovery_code)
            _unwrap_dek(active_meta['slots']['recovery'], normalized_recovery, self.owner, 'recovery', self.active_key_id, int(active_meta['version']))
        else:
            normalized_recovery = None
        params = dict(kdf_params or active_meta['slots']['passphrase']['kdf_params'])
        next_version = max(int(m['version']) for m in self.doc['keys'].values()) + 1
        new_key_id = f'dek-v{next_version}-{secrets.token_hex(6)}'
        new_dek = AESGCM.generate_key(bit_length=256)
        new_recovery_code = generate_recovery_code() if normalized_recovery is None else normalized_recovery
        # Re-wrap existing keys with the new recovery code too when rotating without old recovery code.
        if normalized_recovery is None:
            for old_id, old_meta in self.doc['keys'].items():
                if old_meta.get('status') == 'revoked':
                    continue
                old_dek = _unwrap_dek(old_meta['slots']['passphrase'], passphrase, self.owner, 'passphrase', old_id, int(old_meta['version']))
                old_meta['slots']['recovery'] = _wrap_dek(old_dek, new_recovery_code, self.owner, 'recovery', old_id, int(old_meta['version']), params)
        self.doc['keys'][new_key_id] = {
            'version': next_version,
            'status': 'staged',
            'created_at': _now(),
            'slots': {
                'passphrase': _wrap_dek(new_dek, passphrase, self.owner, 'passphrase', new_key_id, next_version, params),
                'recovery': _wrap_dek(new_dek, new_recovery_code, self.owner, 'recovery', new_key_id, next_version, params),
            },
        }
        self.doc['updated_at'] = _now()
        _atomic_write_json(self.path, self.doc)
        return new_key_id, new_dek, (new_recovery_code if normalized_recovery is None else None)

    def commit_rotation(self, new_key_id: str, *, drop_old: bool = True):
        """Promote staged DEK to active after vault re-encryption completes."""
        if new_key_id not in self.doc['keys']:
            raise KeyLifecycleError('Unknown staged key ID.')
        old_ids = [kid for kid in self.doc['keys'] if kid != new_key_id]
        self.doc['keys'][new_key_id]['status'] = 'active'
        self.doc['active_key_id'] = new_key_id
        for old_id in old_ids:
            if drop_old:
                del self.doc['keys'][old_id]
            else:
                self.doc['keys'][old_id]['status'] = 'retired'
        self.doc['rotation_count'] = int(self.doc.get('rotation_count', 0)) + 1
        self.doc['updated_at'] = _now()
        _atomic_write_json(self.path, self.doc)

    def destroy(self):
        """Permanently destroy wrapped key material and remove the keystore file."""
        self.doc['keys'] = {}
        self.doc['active_key_id'] = ''
        self.doc['destroyed'] = True
        self.doc['updated_at'] = _now()
        if self.path.exists():
            try:
                size = max(self.path.stat().st_size, 256)
                with self.path.open('r+b') as handle:
                    handle.write(b'\x00' * size)
                    handle.flush()
                    os.fsync(handle.fileno())
            except OSError:
                pass
            try:
                self.path.unlink()
            except OSError:
                pass
