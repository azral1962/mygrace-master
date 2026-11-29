"""Actual local-model engineering pilot on explicitly fictional cases.

Mechanical review accepts exact-source claims only. This is neither author
evaluation nor independent semantic annotation. Existing evidence is not replaced.
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import tempfile

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from live import generate, identity
from secure_study import VaultStudy
from vault import Vault

EVENTS = [
    ('Saya mulai belajar melukis di rumah pada tahun 2020.', 'reported_fact', '2020-01-01'),
    ('Seorang teman menemani saya berlatih melukis.', 'reported_fact', '2020-02-01'),
    ('Bagi saya, kegiatan melukis adalah waktu untuk berefleksi.', 'personal_meaning', ''),
    ('Saya berencana membagikan pengalaman melukis kepada teman.', 'intention', ''),
]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--model', required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--condition', choices=['H1', 'H2', 'both'], default='both')
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    conditions = ['H1', 'H2'] if args.condition == 'both' else [args.condition]
    # This directory is an explicit evidence artifact; it contains fictional text.
    for condition in conditions:
        print(f'{condition}: actual model pilot started', flush=True)
        capture = {}
        result = dict(condition=condition, synthetic_only=True,
                      evaluation='engineering pilot; mechanical exact-source decisions',
                      timestamp=datetime.now(timezone.utc).isoformat(), status='failed')
        try:
            identity(args.model)
            def backend(prompt):
                capture['prompt'] = prompt
                try:output, meta = generate(prompt, args.model)
                except Exception as exc:
                    capture['backend_error']=f'{type(exc).__name__}: {exc}'
                    raise
                capture.update(output=output, telemetry=meta)
                return output, meta
            with tempfile.TemporaryDirectory(prefix='mygrace-pilot-') as tmp:
                vault = Vault(Path(tmp) / 'vault.db', AESGCM.generate_key(bit_length=256))
                try:
                    session = VaultStudy(vault, 'SYN-PILOT', 1, condition, 'X', backend)
                    for purpose in ('participation', 'local_ai', 'research_metrics'):
                        session.consent(purpose, True)
                    for event in EVENTS:
                        session.add(*event)
                    session.generate()
                    result.update(manifest=session.provenance(),
                                  generated_rows=json.loads(json.dumps(session.s.rows)),
                                  graphs=session.s.context_info['graphs'])
                    for row in list(session.s.rows):
                        session.review(row['id'], 'accepted' if row['verification'] == 'exact_source' else 'rejected')
                    approved = bool(session.s.story())
                    if approved:
                        session.approve()
                    session.finish({}, '' if approved else 'all_rejected')
                    result.update(status='completed', approved=approved,
                                  story=session.s.story(), reviewed_rows=session.s.rows,
                                  metrics_csv=session.export())
                    session.withdraw()
                    result['withdrawal_records_remaining'] = vault.db.execute('SELECT COUNT(*) FROM records').fetchone()[0]
                finally:
                    vault.close()
        except Exception as exc:
            result['error'] = str(exc)
        result.update(capture)
        (args.out / f'{condition}.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
        print(f'{condition}: {result["status"]}; approved={result.get("approved", False)}', flush=True)
        if result['status'] != 'completed':
            raise SystemExit(1)


if __name__ == '__main__':
    main()
