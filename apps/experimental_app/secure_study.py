"""Local synthetic-only integration with durable sessions and atomic vault coordination.

One trusted process, one writer. Never grants implicit consent on reopen.
"""
from copy import deepcopy
import csv
from datetime import datetime, timedelta, timezone
import io
import secrets
import sqlite3
import time

from engine import digest, load_store, prepare
from lifecycle import withdraw_everywhere
from pipeline import prepare_generation
from study import FIELDS, Study
from vault import StorageError

GENERATION_FAILURE_CODES = {'generation_error', 'model_timeout', 'model_unavailable', 'malformed_output'}
MISSING_REASONS = ['', 'generation_error', 'defer_stop', 'all_rejected', 'quarantine', 'withdrawn', 'other']


class VaultStudy:
    def __init__(self, vault, participant, period, condition, topic, backend_fn=None, *, keystore_path=None, retention_days=None):
        self.v = vault
        self.owner = participant
        self.keystore_path = keystore_path
        self.retention_days = retention_days
        self.s = Study(participant, period, condition, topic, backend_fn)
        if not self.v.db.execute('SELECT 1 FROM subjects WHERE id=?', (participant,)).fetchone():
            self.v.register(participant)
        self.v.active(participant)
        self.events = []
        self.draft = None
        self.metric = None
        self.state_id = None
        self.withdrawn = False
        self.reopened = False

        existing = self.v.get_session(participant, period)
        if existing is not None:
            if existing['condition'] != condition or existing['topic_set'] != topic:
                raise ValueError('Alokasi kondisi atau topik tidak cocok dengan sesi sintetis yang tersimpan.')
            if existing['status'] == 'withdrawn':
                self.withdrawn = True
                self.s.finished = True
                raise PermissionError('withdrawn')
            self.session_id = existing['session_id']
            self.reopened = True
            self._hydrate_from_vault(existing)
        else:
            self.session_id = f'SES-{participant}-P{period}-{secrets.token_hex(4)}'
            self.v.upsert_session(
                self.session_id, self.owner, period, condition, topic, 'active',
                state_record_id=None, draft_record_id=None, metric_record_id=None,
            )

    def _expires_at(self):
        if self.retention_days is None:
            return None
        return (datetime.now(timezone.utc) + timedelta(days=self.retention_days)).isoformat()

    def _snapshot(self):
        return {
            'events': list(self.events),
            'draft': self.draft,
            'metric': self.metric,
            'state_id': self.state_id,
            'withdrawn': self.withdrawn,
            'study': {
                'events': deepcopy(self.s.events),
                'rows': deepcopy(self.s.rows),
                'records': deepcopy(self.s.records),
                'approval': self.s.approval,
                'context_info': deepcopy(self.s.context_info),
                'review_started': self.s.review_started,
                'review_ended': self.s.review_ended,
                'telemetry': deepcopy(self.s.telemetry),
                'generation_manifest': deepcopy(self.s.generation_manifest),
                'prepared': deepcopy(self.s.prepared),
                'scores': deepcopy(self.s.scores),
                'failure': self.s.failure,
                'corrections': self.s.corrections,
                'questions': self.s.questions,
                'finished': self.s.finished,
                'started': self.s.started,
                'ended': getattr(self.s, 'ended', None),
                'assistance': getattr(self.s, 'assistance', ''),
            },
        }

    def _restore(self, snap):
        self.events = snap['events']
        self.draft = snap['draft']
        self.metric = snap['metric']
        self.state_id = snap['state_id']
        self.withdrawn = snap['withdrawn']
        st = snap['study']
        self.s.events = st['events']
        self.s.rows = st['rows']
        self.s.records = st['records']
        self.s.approval = st['approval']
        self.s.context_info = st['context_info']
        self.s.review_started = st['review_started']
        self.s.review_ended = st['review_ended']
        self.s.telemetry = st['telemetry']
        self.s.generation_manifest = st['generation_manifest']
        self.s.prepared = st['prepared']
        self.s.scores = st['scores']
        self.s.failure = st['failure']
        self.s.corrections = st['corrections']
        self.s.questions = st['questions']
        self.s.finished = st['finished']
        self.s.started = st['started']
        if st['ended'] is not None:
            self.s.ended = st['ended']
        elif hasattr(self.s, 'ended'):
            delattr(self.s, 'ended')
        self.s.assistance = st['assistance']

    def _clear_study_draft_mem(self):
        self.s.rows = []
        self.s.records = []
        self.s.context_info = {}
        self.s.approval = None
        self.s.review_started = None
        self.s.review_ended = None
        self.s.telemetry = {}
        self.s.generation_manifest = {}
        self.s.prepared = None

    def _hydrate_from_vault(self, row):
        """Reload persisted synthetic session state strictly within existing granted consents."""
        self.events = self.v.list_session_events(self.owner, self.session_id)
        self.state_id = row['state_record_id']
        self.draft = row['draft_record_id']
        self.metric = row['metric_record_id']
        if row['status'] == 'finished':
            self.s.finished = True
        self._clear_study_draft_mem()
        self.s.events = []

        if not self.v.permitted(self.owner, 'participation'):
            # Strict no-implicit-consent boundary: keep encrypted records unloaded until granted.
            return

        if self.events:
            self.s.events = self._load()

        if self.state_id:
            try:
                cp = self.v.owner_read(self.owner, self.state_id)
            except KeyError:
                self.state_id = None
                cp = None
            if cp:
                self.s.questions = int(cp.get('questions', 0))
                self.s.corrections = int(cp.get('corrections', 0))
                self.s.finished = bool(cp.get('finished', self.s.finished))
                self.s.failure = cp.get('failure', '')
                self.s.assistance = cp.get('assistance', '')
                self.s.scores = dict(cp.get('scores', {}))
                elapsed = float(cp.get('elapsed_seconds', 0.0))
                self.s.started = time.monotonic() - max(elapsed, 0.0)
                if self.s.finished:
                    self.s.ended = time.monotonic()
                rev_elapsed = cp.get('review_elapsed_seconds')
                if rev_elapsed is not None:
                    self.s.review_started = time.monotonic() - max(float(rev_elapsed), 0.0)
                    if cp.get('review_ended'):
                        self.s.review_ended = time.monotonic()

        if self.draft and self.v.permitted(self.owner, 'local_ai'):
            try:
                payload = self.v.owner_read(self.owner, self.draft)
            except KeyError:
                self.draft = None
                payload = None
            if payload:
                manifest = payload.get('generation_manifest') or {}
                rows = payload.get('rows') or []
                approval = payload.get('approval')
                story_text = '\n\n'.join(r['text'] for r in rows if r.get('decision') == 'accepted')
                source_ok = bool(manifest) and manifest.get('source_sha256') == digest(self.s.events)
                approval_ok = (approval is None) or (approval == digest([self.s.events, rows, story_text]))
                if source_ok and approval_ok:
                    self.s.rows = rows
                    self.s.approval = approval
                    self.s.context_info = payload.get('context') or {}
                    self.s.generation_manifest = manifest
                    self.s.telemetry = manifest.get('backend') or {}
                    ctx = manifest.get('context')
                    if ctx and self.s.events:
                        store = load_store(dict(events=self.s.events))
                        records, _ = prepare(store, **ctx)
                        self.s.records = records
                        self.s.prepared = prepare_generation(store, ctx, self.s.meta['condition'])
                    if self.s.review_started is None:
                        self.s.review_started = time.monotonic()
                else:
                    # Stale or inconsistent draft detected on reopen -> invalidate atomically.
                    with self.v.transaction():
                        self._delete_draft_in_tx()
                        self._persist_session_in_tx()

    def _checkpoint_payload(self):
        now_mono = time.monotonic()
        elapsed = (getattr(self.s, 'ended', now_mono) - self.s.started)
        rev_elapsed = None
        if self.s.review_started is not None:
            end_ref = self.s.review_ended if self.s.review_ended is not None else now_mono
            rev_elapsed = max(end_ref - self.s.review_started, 0.0)
        return {
            'session_id': self.session_id,
            'questions': self.s.questions,
            'corrections': self.s.corrections,
            'finished': self.s.finished,
            'failure': self.s.failure,
            'assistance': getattr(self.s, 'assistance', ''),
            'scores': dict(self.s.scores),
            'elapsed_seconds': round(max(elapsed, 0.0), 3),
            'review_elapsed_seconds': round(rev_elapsed, 3) if rev_elapsed is not None else None,
            'review_ended': self.s.review_ended is not None,
        }

    def _persist_session_in_tx(self):
        """Save encrypted session checkpoint (when participation is permitted) and update sessions row."""
        status = 'withdrawn' if self.withdrawn else ('finished' if self.s.finished else 'active')
        old_state = self.state_id
        if self.v.permitted(self.owner, 'participation'):
            new_state = self.v.put(
                self.owner, 'session', self._checkpoint_payload(),
                session_id=self.session_id, expires_at=self._expires_at(),
            )
            self.state_id = new_state
            self.v.upsert_session(
                self.session_id, self.owner, self.s.meta['period'],
                self.s.meta['condition'], self.s.meta['topic_set'], status,
                state_record_id=self.state_id, draft_record_id=self.draft, metric_record_id=self.metric,
            )
            if old_state:
                self.v.delete(self.owner, old_state)
        else:
            self.v.upsert_session(
                self.session_id, self.owner, self.s.meta['period'],
                self.s.meta['condition'], self.s.meta['topic_set'], status,
                state_record_id=self.state_id, draft_record_id=self.draft, metric_record_id=self.metric,
            )

    def _delete_draft_in_tx(self):
        if self.draft:
            self.v.delete(self.owner, self.draft)
            self.draft = None
            if self.metric and not self.v.db.execute(
                'SELECT 1 FROM records WHERE owner=? AND id=?', (self.owner, self.metric)
            ).fetchone():
                self.metric = None
        self._clear_study_draft_mem()

    def _save_draft_in_tx(self):
        self._require('local_ai')
        old = self.draft
        self.draft = self.v.put(
            self.owner, 'story',
            {
                'rows': self.s.rows,
                'approval': self.s.approval,
                'story': self.s.story(),
                'context': self.s.context_info,
                'generation_manifest': self.s.generation_manifest,
            },
            self.events,
            session_id=self.session_id,
            expires_at=self._expires_at(),
        )
        if old:
            self.v.delete(self.owner, old)
            if self.metric and not self.v.db.execute(
                'SELECT 1 FROM records WHERE owner=? AND id=?', (self.owner, self.metric)
            ).fetchone():
                self.metric = None

    def _wrap_storage(self, fn):
        snap = self._snapshot()
        try:
            with self.v.transaction():
                return fn()
        except PermissionError:
            self._restore(snap)
            raise
        except (sqlite3.Error, OSError, StorageError) as exc:
            self._restore(snap)
            raise StorageError('Penyimpanan lokal gagal; perubahan terakhir dibatalkan dan kondisi sesi sebelumnya tetap aman.') from exc
        except Exception:
            self._restore(snap)
            raise

    def consent(self, purpose, allowed):
        if self.withdrawn:
            raise PermissionError('withdrawn')

        def op():
            self.v.consent(self.owner, purpose, allowed, 'synthetic-v1')
            if not allowed and purpose in ('participation', 'local_ai'):
                self._delete_draft_in_tx()
                self.s.events = []
                self.s.records = []
            if not allowed and purpose in ('participation', 'research_metrics'):
                if self.metric:
                    self.v.delete(self.owner, self.metric)
                    self.metric = None
                self.s.scores = {}
            self._persist_session_in_tx()
            if allowed and purpose in ('participation', 'local_ai'):
                row = self.v.get_session(self.owner, self.s.meta['period'])
                if row:
                    self._hydrate_from_vault(row)

        self._wrap_storage(op)

    def _clear_draft(self):
        def op():
            self._delete_draft_in_tx()
            self._persist_session_in_tx()
        self._wrap_storage(op)

    def _require(self, p='participation'):
        self.v.require(self.owner, p)

    def _load(self, p=None):
        self._require(p or 'participation')
        return [self.v.read(self.owner, i, p) if p else self.v.owner_read(self.owner, i) for i in self.events]

    def add(self, text, kind, date=''):
        def op():
            self._require()
            self.s.active()
            self.s.events = self._load()
            self.s.add(text, kind, date)
            r = self.v.put(
                self.owner, 'event', self.s.events[-1],
                session_id=self.session_id, expires_at=self._expires_at(),
            )
            self.events.append(r)
            self._delete_draft_in_tx()
            self._persist_session_in_tx()
        self._wrap_storage(op)

    def correct(self, event_id, text):
        def op():
            self._require()
            self.s.active()
            self.s.events = self._load()
            self.s.correct(event_id, text)
            r = self.v.put(
                self.owner, 'event', self.s.events[-1],
                session_id=self.session_id, expires_at=self._expires_at(),
            )
            self.events.append(r)
            self._delete_draft_in_tx()
            self._persist_session_in_tx()
        self._wrap_storage(op)

    def generate(self):
        self._require('local_ai')
        self.s.active()
        loaded = self._load('local_ai')
        snap = self._snapshot()
        self.s.events = loaded
        try:
            self.s.generate()
        except ValueError:
            # Model / output failure: atomically clear any stale draft & persist failure state while preserving events.
            fail_code = self.s.failure or 'generation_error'
            self._restore(snap)
            self.s.events = loaded
            self.s.failure = fail_code
            try:
                with self.v.transaction():
                    self._delete_draft_in_tx()
                    self.s.failure = fail_code
                    self._persist_session_in_tx()
            except (sqlite3.Error, OSError, StorageError):
                pass
            raise

        try:
            with self.v.transaction():
                self._require('local_ai')
                self._save_draft_in_tx()
                self._persist_session_in_tx()
        except PermissionError:
            self._restore(snap)
            raise
        except (sqlite3.Error, OSError, StorageError) as exc:
            self._restore(snap)
            raise StorageError('Gagal menyimpan draf ke brankas lokal; perubahan dibatalkan dan sesi sebelumnya tetap terjaga.') from exc
        except Exception:
            self._restore(snap)
            raise

    def review(self, *args):
        def op():
            self._require('local_ai')
            self.s.review(*args)
            self._save_draft_in_tx()
            self._persist_session_in_tx()
        self._wrap_storage(op)

    def approve(self):
        def op():
            self._require('local_ai')
            self.s.events = self._load('local_ai')
            text = self.s.approve()
            self._save_draft_in_tx()
            self._persist_session_in_tx()
            return text
        return self._wrap_storage(op)

    def provenance(self):
        self._require('local_ai')
        if not self.draft:
            raise PermissionError('no current draft')
        return self.v.owner_read(self.owner, self.draft)['generation_manifest']

    def remove(self):
        def op():
            self._require()
            self.s.active()
            self._delete_draft_in_tx()
            if self.state_id:
                self.v.delete(self.owner, self.state_id)
                self.state_id = None
            for r in list(self.events):
                self.v.delete(self.owner, r)
            self.events = []
            self.s.remove()
            self.v.upsert_session(
                self.session_id, self.owner, self.s.meta['period'],
                self.s.meta['condition'], self.s.meta['topic_set'], 'active',
                state_record_id=None, draft_record_id=None, metric_record_id=self.metric,
            )
        self._wrap_storage(op)

    def finish(self, scores, reason='', assistance=''):
        def op():
            self._require('participation')
            # Map granular generation error codes to the bounded categorical metric code.
            effective_reason = reason or self.s.failure
            if effective_reason in GENERATION_FAILURE_CODES:
                effective_reason = 'generation_error'
            reasons = set(MISSING_REASONS)
            clean_reason = effective_reason if effective_reason in reasons else 'other'
            clean_assistance = 'yes' if assistance else ''
            self.s.finish(scores, clean_reason, clean_assistance)
            if self.v.permitted(self.owner, 'research_metrics'):
                row = next(csv.DictReader(io.StringIO(self.s.export())))
                payload = {
                    k: (v if k in ('condition', 'topic_set') else float(v) if k in ('total_seconds', 'review_seconds') else int(v))
                    for k, v in row.items()
                    if k not in ('participant_id', 'missing_reason', 'assistance') and v != ''
                }
                payload['missing_reason_code'] = MISSING_REASONS.index(
                    row['missing_reason'] if row['missing_reason'] in reasons else 'other'
                )
                payload['assistance_code'] = int(bool(clean_assistance))
                self.metric = self.v.put(
                    self.owner, 'metrics', payload,
                    self.events + ([self.draft] if self.draft else []),
                    session_id=self.session_id,
                    expires_at=self._expires_at(),
                )
            else:
                self.metric = None
            self._persist_session_in_tx()
        self._wrap_storage(op)

    def export(self):
        self._require('research_metrics')
        if not self.metric:
            raise PermissionError('no authorized metrics')
        m = self.v.read(self.owner, self.metric, 'research_metrics')
        m['participant_id'] = self.owner
        m['missing_reason'] = MISSING_REASONS[m.pop('missing_reason_code')]
        m['assistance'] = 'yes' if m.pop('assistance_code') else ''
        f = io.StringIO()
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerow(m)
        return f.getvalue()

    def withdraw(self, *, backup_paths=()):
        report = withdraw_everywhere(
            self.v, self.owner, keystore_path=self.keystore_path, backup_paths=backup_paths
        )
        self.withdrawn = True
        self.events = []
        self.draft = None
        self.metric = None
        self.state_id = None
        self.s.events = []
        self.s.rows = []
        self.s.records = []
        self.s.context_info = {}
        self.s.approval = None
        self.s.telemetry = {}
        self.s.scores = {}
        self.s.finished = True
        self.s.generation_manifest = {}
        self.s.prepared = None
        return report
