"""Single local session, synthetic only. Session capability is NOT institutional authentication."""
import argparse
import json
import os
from pathlib import Path
import secrets
import tempfile
import urllib.parse
from http.server import HTTPServer

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

import app as legacy
from lifecycle import create_backup, open_durable_vault, rotate_vault_key
from live import generate
from secure_study import VaultStudy
from study import QUESTIONS
from vault import StorageError, Vault


def _read_secret_source(env_name, file_path):
    if file_path:
        return Path(file_path).read_text(encoding='utf-8').strip()
    if env_name:
        return os.getenv(env_name, '').strip()
    return ''


class Handler(legacy.Handler):
    def valid_host(self):
        return self.headers.get('Host') == f'127.0.0.1:{self.server.server_port}'

    def authorized(self):
        return secrets.compare_digest(self.headers.get('Cookie', ''), 'mg=' + self.server.capability)

    def send(self, text, typ='text/html; charset=utf-8', status=200, cookie=None):
        self.send_response(status)
        self.send_header('Content-Type', typ)
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'same-origin')
        self.send_header('Content-Security-Policy', "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'")
        if cookie:
            self.send_header('Set-Cookie', cookie)
        self.end_headers()
        self.wfile.write(text.encode())

    def _storage_banner(self, x):
        mode = 'tahan restart (lokal terenkripsi)' if getattr(self.server, 'durable', False) else 'sementara (ephemeral)'
        reopened = ' · dibuka ulang' if x.reopened else ''
        return (
            '<p class="notice">Penyimpanan: ' + legacy.esc(mode) + reopened
            + ' · Sesi: ' + legacy.esc(x.session_id)
            + ' · Kunci aktif: ' + legacy.esc(x.v.key_id) + '</p>'
        )

    def render(self, error='', notice=''):
        x = self.server.session
        if x.withdrawn:
            return legacy.shell('MyGRACE — Sesi ditarik', '<h1>Sesi sintetis ditarik.</h1><p class="notice" role="status">Seluruh catatan sesi pada brankas lokal telah dihapus.</p>')
        consent = ''.join(
            legacy.form(
                'consent',
                f'<input type="hidden" name="purpose" value="{p}"><p>{p}: '
                f'{"diizinkan" if x.v.permitted(x.owner, p) else "tidak diizinkan"}</p>'
                + '<label>Pilihan izin (' + p + ') '
                + legacy.select('allowed', [('no', 'Cabut / tidak setuju'), ('yes', 'Setuju')])
                + '</label>'
                + legacy.button('Simpan izin'),
            )
            for p in ('participation', 'local_ai', 'research_metrics')
        )
        backup_html = ''
        if getattr(self.server, 'backup_dir', None):
            backup_html = legacy.form('backup', legacy.button('Simpan cadangan terenkripsi'))
        banner = self._storage_banner(x)
        if notice:
            banner += '<p class="notice" role="status" aria-live="polite">' + legacy.esc(notice) + '</p>'
        if not x.v.permitted(x.owner, 'participation'):
            err_html = ('<p role="alert" aria-live="assertive" class="alert">' + legacy.esc(error) + '</p>') if error else ''
            return legacy.shell(
                'MyGRACE — Izin sintetis',
                '<h1>MyGRACE — izin sintetis</h1>' + banner + err_html + consent
                + legacy.form('withdraw', legacy.button('Tarik sesi dan hapus data')),
            )
        legacy.state = x.s
        try:
            page = legacy.page(error)
        finally:
            legacy.state = None
        # Remove legacy reset action; server enforces action allowlist regardless of UI.
        page = page.replace(legacy.form('reset', legacy.button('Hapus sesi dari memori / mulai ulang')), '')
        page = page.replace('<main id="main" tabindex="-1">', '<main id="main" tabindex="-1">' + banner, 1)
        return page.replace(
            '</main>',
            '<h2>Persetujuan dan data</h2>' + consent + backup_html
            + legacy.form('withdraw', legacy.button('Tarik sesi dan hapus data')) + '</main>',
        )

    def do_GET(self):
        if not self.valid_host():
            return self.send('Forbidden', status=403)
        if not self.authorized():
            if self.path != '/':
                return self.send('Forbidden', status=403)
            return self.send(
                legacy.shell(
                    'MyGRACE — Akses lokal sintetis',
                    '<h1>MyGRACE — akses lokal sintetis</h1>'
                    + '<p class="notice">Hanya data fiktif. Masukkan kode akses operator dari terminal lokal.</p>'
                    + legacy.form('login', '<label>Kode akses operator <input name="secret" type="password" autocomplete="off" required></label>' + legacy.button('Masuk')),
                )
            )
        if self.path == '/export':
            try:
                return self.send(self.server.session.export(), 'text/csv; charset=utf-8')
            except Exception:
                return self.send('Export blocked', status=403)
        if self.path == '/provenance':
            try:
                return self.send(json.dumps(self.server.session.provenance(), ensure_ascii=False, indent=2), 'application/json; charset=utf-8')
            except Exception:
                return self.send('Provenance unavailable', status=403)
        if self.path == '/':
            return self.send(self.render())
        self.send('Not found', status=404)

    def do_POST(self):
        if not self.valid_host() or self.path != '/':
            return self.send('Forbidden', status=403)
        if self.headers.get('Origin') not in (None, f'http://127.0.0.1:{self.server.server_port}'):
            return self.send('Forbidden', status=403)
        try:
            n = int(self.headers.get('Content-Length', '0'))
            if not 0 < n <= 20000:
                raise ValueError('Ukuran permintaan tidak valid.')
            d = {k: v[-1] for k, v in urllib.parse.parse_qs(self.rfile.read(n).decode(), keep_blank_values=True).items()}
            a = d['action']
            x = self.server.session
            if not secrets.compare_digest(d.get('token', ''), legacy.TOKEN):
                return self.send('Forbidden', status=403)
            if a == 'login':
                if not secrets.compare_digest(d.get('secret', ''), self.server.secret):
                    return self.send('Forbidden', status=403)
                self.server.capability = secrets.token_urlsafe(32)
                return self.send(self.render(), cookie='mg=' + self.server.capability + '; HttpOnly; SameSite=Strict; Path=/')
            if not self.authorized():
                return self.send('Forbidden', status=403)
            notice = ''
            if a == 'consent':
                if d['purpose'] not in ('participation', 'local_ai', 'research_metrics') or d['allowed'] not in ('yes', 'no'):
                    raise ValueError('Parameter izin tidak valid.')
                x.consent(d['purpose'], d['allowed'] == 'yes')
            elif a == 'withdraw':
                x.withdraw()
                self.server.capability = secrets.token_urlsafe(32)
                return self.send('Sesi ditarik.', cookie='mg=; Max-Age=0; HttpOnly; SameSite=Strict; Path=/')
            elif a == 'backup':
                backup_dir = getattr(self.server, 'backup_dir', None)
                if not backup_dir:
                    raise ValueError('Direktori cadangan tidak dikonfigurasi.')
                info = create_backup(x.v, backup_dir, keystore_path=getattr(self.server, 'keystore_path', None))
                notice = f"Cadangan terenkripsi tersimpan: {info['backup_id']}"
            elif a == 'add':
                x.add(d['text'], d['kind'], d['date'])
            elif a == 'correct':
                x.correct(d['event_id'], d['text'])
            elif a == 'remove':
                x.remove()
            elif a == 'generate':
                x.generate()
            elif a == 'review':
                x.review(int(d['i']), d['decision'], d.get('text'))
            elif a == 'approve':
                x.approve()
            elif a == 'finish':
                x.finish({k: d.get(k, '') for k in QUESTIONS}, d.get('reason', ''), d.get('assistance', ''))
            else:
                raise ValueError('Aksi tidak dikenal.')
            self.send(self.render(notice=notice))
        except PermissionError:
            if self.authorized() and not self.server.session.withdrawn:
                self.send(self.render('Izin yang diperlukan belum aktif atau aksi ditolak. Periksa bagian Persetujuan dan data.'), status=403)
            else:
                self.send('Izin tidak tersedia.', status=403)
        except StorageError as exc:
            self.send(self.render(str(exc)) if self.authorized() else 'Penyimpanan lokal bermasalah.', status=503)
        except Exception as exc:
            message = str(exc) if isinstance(exc, ValueError) else 'Permintaan gagal. Kondisi sesi sebelumnya tetap terjaga.'
            self.send(self.render(message) if self.authorized() else 'Permintaan gagal.', status=400)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--participant', default='SYN-001')
    p.add_argument('--period', type=int, default=1)
    p.add_argument('--condition', choices=['H1', 'H2'], default='H1')
    p.add_argument('--topic', choices=['X', 'Y'], default='X')
    p.add_argument('--model', default=os.getenv('MYGRACE_MODEL', ''))
    p.add_argument('--port', type=int, default=8765)
    p.add_argument('--vault-dir', default='', help='Enable durable owner-bound encrypted storage in this directory.')
    p.add_argument('--passphrase-env', default='MYGRACE_VAULT_PASSPHRASE')
    p.add_argument('--passphrase-file', default='')
    p.add_argument('--recovery-code-env', default='')
    p.add_argument('--new-passphrase-env', default='')
    p.add_argument('--recovery-code-out', default='', help='Optional file path (0600) to store a newly issued recovery code.')
    p.add_argument('--backup-dir', default='', help='Optional directory for verified encrypted backups.')
    p.add_argument('--rotate-key', action='store_true', help='Rotate durable DEK on startup before serving.')
    p.add_argument('--retention-days', type=int, default=None)
    args = p.parse_args()

    model = args.model
    legacy.MODE = 'ollama' if model else 'fixture'
    backend_fn = (lambda prompt_text: generate(prompt_text, model)) if model else None

    if args.vault_dir:
        passphrase = _read_secret_source(args.passphrase_env, args.passphrase_file)
        recovery_code = _read_secret_source(args.recovery_code_env, '') if args.recovery_code_env else ''
        new_passphrase = _read_secret_source(args.new_passphrase_env, '') if args.new_passphrase_env else ''
        opened = open_durable_vault(
            args.vault_dir,
            args.participant,
            passphrase=passphrase or None,
            recovery_code=recovery_code or None,
            new_passphrase=new_passphrase or None,
            create_if_missing=True,
        )
        v = opened['vault']
        ks = opened['keystore']
        ks_path = opened['keystore_path']
        try:
            if opened['recovery_code'] and args.recovery_code_out:
                out_file = Path(args.recovery_code_out)
                out_file.parent.mkdir(parents=True, exist_ok=True)
                out_file.write_text(opened['recovery_code'] + '\n', encoding='utf-8')
                try:
                    os.chmod(out_file, 0o600)
                except OSError:
                    pass
            if args.rotate_key:
                active_pass = new_passphrase or passphrase
                rotate_vault_key(v, ks, active_pass)
            with HTTPServer(('127.0.0.1', args.port), Handler) as srv:
                srv.durable = True
                srv.keystore_path = ks_path
                srv.backup_dir = Path(args.backup_dir) if args.backup_dir else None
                srv.session = VaultStudy(
                    v, args.participant, args.period, args.condition, args.topic,
                    backend_fn, keystore_path=ks_path, retention_days=args.retention_days,
                )
                srv.secret = secrets.token_urlsafe(24)
                srv.capability = secrets.token_urlsafe(32)
                print(f'Synthetic-only: http://127.0.0.1:{srv.server_port}\nOperator access code:', srv.secret, flush=True)
                try:
                    srv.serve_forever()
                except KeyboardInterrupt:
                    pass
        finally:
            v.close()
    else:
        # Ephemeral key and directory by default; this is not a durable personal vault deployment.
        with tempfile.TemporaryDirectory(prefix='mygrace-synthetic-') as d:
            v = Vault(os.path.join(d, 'vault.db'), AESGCM.generate_key(bit_length=256))
            with HTTPServer(('127.0.0.1', args.port), Handler) as srv:
                srv.durable = False
                srv.keystore_path = None
                srv.backup_dir = Path(args.backup_dir) if args.backup_dir else None
                srv.session = VaultStudy(
                    v, args.participant, args.period, args.condition, args.topic,
                    backend_fn, retention_days=args.retention_days,
                )
                srv.secret = secrets.token_urlsafe(24)
                srv.capability = secrets.token_urlsafe(32)
                print(f'Synthetic-only: http://127.0.0.1:{srv.server_port}\nOperator access code:', srv.secret, flush=True)
                try:
                    srv.serve_forever()
                except KeyboardInterrupt:
                    pass
                finally:
                    v.close()


if __name__ == '__main__':
    main()
