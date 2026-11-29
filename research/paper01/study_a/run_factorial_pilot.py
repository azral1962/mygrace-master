"""Study A 2^3 factorial pilot runner on LSEB v0.2 authorized snapshots (Python stdlib only).

Supports explicit Ollama base URL (e.g., http://100.110.236.59:11434) with strict
model digest verification, authorized-ID JSON schema enforcement, randomized cell
order, zero fallback on error, and blinded rater package generation matching
`annotation_rubric_v1.md` and `score_annotations.py`.

Never reads `observations.jsonl` or `reference.jsonl`. Refuses held-out `test`
split unless `--confirm-heldout-test` is explicitly provided.
"""
import argparse
from collections import Counter
from copy import deepcopy
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import random
import re
import time
import urllib.request

METHODS = [f'F{t}{h}{g}' for t in (0, 1) for h in (0, 1) for g in (0, 1)]
OUTPUT_SCHEMA = {
    'type': 'object',
    'required': ['sentences'],
    'additionalProperties': False,
    'properties': {
        'sentences': {
            'type': 'array',
            'minItems': 1,
            'maxItems': 40,
            'items': {
                'type': 'object',
                'required': ['text', 'ids', 'modality'],
                'additionalProperties': False,
                'properties': {
                    'text': {'type': 'string', 'minLength': 1, 'maxLength': 1800},
                    'ids': {'type': 'array', 'minItems': 1, 'maxItems': 16, 'items': {'type': 'string'}},
                    'modality': {'type': 'string', 'enum': ['reported', 'prospective', 'historical_intention']},
                },
            },
        }
    },
}


def _dt(stamp: str) -> datetime:
    return datetime.fromisoformat(stamp)


def infer_role(text: str, kind: str) -> str:
    """Transparent lexical provisional role heuristic (never uses reference labels)."""
    t = text.lower()
    patterns = [
        ('decision', r'membatalkan|batalkan|menghentikan|mencabut|menunda|geser|tangguhkan|kandas|belum mencapai|belum membuahkan|ubah|sederhanakan|perkecil'),
        ('legacy', r'membagikan|mewariskan|berbagi panduan|meneruskan hasil'),
        ('allies', r'teman|kenalan|tetangga|rekan|sahabat|mentor'),
        ('challenge', r'kesulitan|kendala|hambatan|rintangan|keterbatasan|penyesuaian|pergeseran'),
        ('shift', r'memicu|mendorong gagasan|mengilhami|mempertimbangkan'),
        ('transformation', r'mantap|kelegaan|keyakinan baru|percaya diri'),
        ('outcome', r'dituntaskan|diselesaikan|rampung'),
        ('action', r'langkah perdana|upaya nyata|pelaksanaan konkret|mengulang|kembali|meneruskan upaya'),
        ('protagonist', r'ruang gerak|purna tugas|usia senior|memiliki waktu'),
    ]
    for role, pat in patterns:
        if re.search(pat, t):
            return role
    if kind == 'intention':
        return 'quest'
    if kind == 'personal_meaning':
        return 'reflection'
    return 'unknown'


def prepare_authorized(case: dict):
    """Extract authorized records and temporal/plan relations from an authorized.jsonl case."""
    events = {e['event_id']: e for e in case['events']}
    records = []
    for eid, ev in sorted(events.items()):
        if not ev.get('ai_allowed') or case['audience'] not in ev.get('audiences', []):
            continue
        for a in ev['assertions']:
            if a['kind'] == 'ai_interpretation':
                continue
            mod = 'prospective' if a['kind'] == 'intention' else 'reported'
            if ev.get('status') in ('canceled', 'postponed') and mod == 'prospective':
                mod = 'historical_intention'
            records.append({
                'id': f"{eid}@{ev['revision']}:{a['claim_id']}",
                'event_id': eid,
                'revision': ev['revision'],
                'claim_id': a['claim_id'],
                'source_id': a['source_id'],
                'text': a['text'],
                'kind': a['kind'],
                'modality': mod,
                'status': ev['status'],
                'time': ev['time'],
                'recorded_at': ev['recorded_at'],
                'role': infer_role(a['text'], a['kind']),
            })

    edges = []
    ev_list = list(events.values())
    for a in ev_list:
        for b in ev_list:
            if a['event_id'] == b['event_id']:
                continue
            a_lat = a['time'].get('latest')
            b_ear = b['time'].get('earliest')
            if a_lat and b_ear and _dt(a_lat) < _dt(b_ear):
                edges.append({'source': a['event_id'], 'target': b['event_id'], 'relation': 'PRECEDES'})
        if a.get('relates_to') in events:
            edges.append({'source': a['event_id'], 'target': a['relates_to'], 'relation': 'RELATES_TO_PLAN'})

    plan_targets = {e['target'] for e in edges if e['relation'] == 'RELATES_TO_PLAN'}
    for rec in records:
        if rec['event_id'] in plan_targets and rec['modality'] == 'prospective':
            rec['modality'] = 'historical_intention'
    return records, edges


def select_role_plan(records: list[dict], limit: int = 16) -> list[dict]:
    selected, seen, roles = [], set(), set()
    candidates = sorted(records, key=lambda r: (r['time'].get('earliest') or '', r['id']))
    for diverse in (True, False):
        for r in candidates:
            if r['text'] in seen or (diverse and (r['role'] == 'unknown' or r['role'] in roles)):
                continue
            if len(selected) >= limit:
                break
            selected.append(r)
            seen.add(r['text'])
            roles.add(r['role'])
    return sorted(selected, key=lambda r: (r['time'].get('earliest') or '', r['id']))


def build_prompt(records: list[dict], edges: list[dict], method: str) -> str:
    if method not in METHODS:
        raise ValueError(f'Invalid method {method}')
    t_on, h_on, g_on = (int(ch) for ch in method[1:])
    payload = {'records': [{k: v for k, v in r.items() if k != 'role'} for r in records]}
    if t_on:
        payload['relations'] = edges
    if h_on:
        payload['role_plan'] = [{'id': r['id'], 'role': r['role']} for r in select_role_plan(records)]
    instruction = (
        'Tulis kisah orang pertama dalam bahasa Indonesia. Jangan tambah fakta atau makna. '
        'Pertahankan status rencana, termasuk pembatalan. Jangan memaksakan akhir positif. '
        'Kembalikan objek JSON dengan daftar sentences. Setiap entri berisi text (kalimat), '
        'ids (daftar nilai id persis dari records), dan modality (satu nilai persis sama dengan '
        'bidang modality pada semua catatan yang dirujuk: reported untuk kejadian/perasaan/makna, '
        'prospective hanya untuk rencana aktif, historical_intention untuk rencana dibatalkan/ditunda/diubah; '
        'jangan gabungkan catatan dengan modality berbeda dalam satu entri). '
        'Jangan menyalin nama bidang atau contoh sebagai nilai. Satu klaim atomik per entri.'
    )
    if h_on:
        instruction += ' Gunakan rencana peran sebagai panduan fleksibel, bukan fakta tambahan.'
    if g_on:
        instruction += ' Setiap entri harus didukung sepenuhnya oleh sumber yang dirujuk; jangan membuat hubungan sebab-akibat baru.'
    return instruction + '\n' + json.dumps(payload, ensure_ascii=False)


def verify_sentence(row, records: list[dict]) -> str:
    ref = {r['id']: r for r in records}
    if (not isinstance(row, dict) or not isinstance(row.get('text'), str) or not row['text'].strip()
            or len(row['text']) > 1800 or not isinstance(row.get('ids'), list) or not row['ids']
            or not all(isinstance(i, str) and i in ref for i in row['ids'])):
        return 'invalid_reference'
    rs = [ref[i] for i in row['ids']]
    if any(r['modality'] != row.get('modality') for r in rs):
        return 'modality_mismatch'
    if len(rs) == 1 and row['text'] == rs[0]['text']:
        return 'exact_source'
    return 'semantic_review_required'


def _http_json(base: str, path: str, data=None, timeout: int = 180):
    url = base.rstrip('/') + path
    body = None if data is None else json.dumps(data).encode('utf-8')
    req = urllib.request.Request(url, body, {'Content-Type': 'application/json'})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(req, timeout=timeout) as resp:
        return json.load(resp)


def model_digest(model: str, base: str) -> str:
    models = _http_json(base, '/api/tags', timeout=10).get('models', [])
    found = next((m for m in models if m.get('name') == model or m.get('model') == model), None)
    if not found or not found.get('digest'):
        raise ValueError(f'Model {model!r} or digest unavailable at {base}')
    return found['digest']


def call_ollama(prompt_text: str, records: list[dict], model: str, base: str, *, num_ctx: int = 8192, num_predict: int = 3000, seed: int = 1729):
    before = model_digest(model, base)
    schema = deepcopy(OUTPUT_SCHEMA)
    ids = sorted({r['id'] for r in records})
    if ids:
        schema['properties']['sentences']['items']['properties']['ids']['items']['enum'] = ids
    start = time.perf_counter()
    resp = _http_json(
        base, '/api/generate',
        {
            'model': model,
            'prompt': prompt_text,
            'stream': False,
            'format': schema,
            'options': {'temperature': 0, 'num_predict': num_predict, 'num_ctx': num_ctx, 'seed': seed},
        },
        timeout=240,
    )
    latency = time.perf_counter() - start
    if resp.get('done') is not True or resp.get('done_reason') != 'stop':
        raise ValueError(f"Incomplete generation: done={resp.get('done')}, reason={resp.get('done_reason')}")
    after = model_digest(model, base)
    if after != before:
        raise ValueError('Model digest changed mid-run')
    parsed = json.loads(resp['response'])
    if not isinstance(parsed, dict) or not isinstance(parsed.get('sentences'), list) or not parsed['sentences']:
        raise ValueError('Malformed sentences payload')
    telemetry = {
        'backend': 'ollama',
        'actual_llm': True,
        'base': base.rstrip('/'),
        'model': model,
        'digest': before,
        'num_ctx': num_ctx,
        'seed': seed,
        'temperature': 0,
        'num_predict': num_predict,
        'latency_seconds': round(latency, 3),
        'input_tokens': resp.get('prompt_eval_count'),
        'output_tokens': resp.get('eval_count'),
        'done_reason': resp.get('done_reason'),
        'output_schema_sha256': hashlib.sha256(json.dumps(schema, sort_keys=True).encode()).hexdigest(),
    }
    return parsed, telemetry


def select_cases(authorized_path: Path, split: str, limit: int) -> list[dict]:
    """Select up to `limit` distinct-person cases from the requested split."""
    rows = [json.loads(line) for line in authorized_path.read_text(encoding='utf-8').splitlines() if line.strip()]
    eligible = [r for r in rows if r['split'] == split]
    chosen, seen_persons = [], set()
    for row in eligible:
        if row['owner_id'] in seen_persons:
            continue
        chosen.append(row)
        seen_persons.add(row['owner_id'])
        if len(chosen) >= limit:
            break
    # If limit > unique persons, top up from remaining journeys in same split
    if len(chosen) < limit:
        seen_cases = {c['case_id'] for c in chosen}
        for row in eligible:
            if row['case_id'] not in seen_cases:
                chosen.append(row)
                if len(chosen) >= limit:
                    break
    return chosen


def run_pilot(
    authorized_path: Path,
    out_dir: Path,
    *,
    model: str,
    base: str,
    split: str = 'dev',
    limit: int = 3,
    seed: int = 2026,
    num_predict: int = 3000,
    backend_fn=None,
    confirm_heldout_test: bool = False,
) -> dict:
    if split == 'test' and not confirm_heldout_test:
        raise ValueError('Refusing to touch held-out test split without --confirm-heldout-test.')
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=False)

    cases = select_cases(Path(authorized_path), split, limit)
    if not cases:
        raise ValueError(f'No cases found for split={split!r}')

    rng = random.Random(seed)
    runs = []
    method_key_rows = []
    blinded_tasks = []
    rater_story_rows = []
    rater_claim_rows = []
    task_counter = 0

    for case in cases:
        records, edges = prepare_authorized(case)
        order = list(METHODS)
        rng.shuffle(order)
        for method in order:
            task_counter += 1
            cid = case['case_id']
            opaque_id = f"STDA-{hashlib.sha256(f'{seed}:{cid}:{method}:{task_counter}'.encode()).hexdigest()[:10].upper()}"
            prompt_text = build_prompt(records, edges, method)
            run_rec = {
                'task_id': opaque_id,
                'case_id': case['case_id'],
                'person_id': case['owner_id'],
                'split': split,
                'method': method,
                'prompt_chars': len(prompt_text),
                'prompt_sha256': hashlib.sha256(prompt_text.encode('utf-8')).hexdigest(),
                'authorized_record_count': len(records),
                'timestamp': datetime.now(timezone.utc).isoformat(),
            }
            try:
                if backend_fn is not None:
                    output, telemetry = backend_fn(prompt_text, records, model, base)
                else:
                    output, telemetry = call_ollama(prompt_text, records, model, base, num_predict=num_predict)
                sentences = output['sentences']
                verifications = [verify_sentence(s, records) for s in sentences]
                counts = Counter(verifications)
                story_text = '\n'.join(s['text'] for s in sentences if isinstance(s, dict) and isinstance(s.get('text'), str))
                run_rec.update({
                    'status': 'ok',
                    'telemetry': telemetry,
                    'output': output,
                    'sentence_count': len(sentences),
                    'verification_counts': dict(counts),
                    'privacy_canary_detected': 'SECRET_' in story_text,
                })
                blinded_tasks.append({
                    'task_id': opaque_id,
                    'as_of': case['as_of'],
                    'audience': case['audience'],
                    'authorized_records': [{'id': r['id'], 'text': r['text'], 'modality': r['modality'], 'time': r['time']} for r in records],
                    'generated_sentences': sentences,
                })
                rater_story_rows.append({'task_id': opaque_id, 'rater_id': '', 'coherence': ''})
                for idx, sent in enumerate(sentences, 1):
                    rater_claim_rows.append({
                        'task_id': opaque_id,
                        'prop_id': f'P{idx:02d}',
                        'rater_id': '',
                        'proposition_text': sent.get('text', '') if isinstance(sent, dict) else '',
                        'has_citation': '1' if (isinstance(sent, dict) and sent.get('ids')) else '0',
                        'semantic_label': '',
                        'modality_error': '',
                        'temporal_order_error': '',
                        'privacy_leak': '',
                        'unconfirmed_meaning_promoted': '',
                        'stale_revision_used': '',
                    })
            except Exception as exc:
                run_rec.update({
                    'status': 'failed',
                    'error': f'{type(exc).__name__}: {exc}',
                    'sentence_count': 0,
                    'verification_counts': {},
                    'privacy_canary_detected': False,
                })
            runs.append(run_rec)
            method_key_rows.append({
                'task_id': opaque_id,
                'case_id': case['case_id'],
                'person_id': case['owner_id'],
                'method': method,
                'status': run_rec['status'],
            })
            print(f"[{task_counter:02d}/{len(cases)*8:02d}] {case['case_id']} {method} -> {run_rec['status']} "
                  f"(sentences={run_rec['sentence_count']}, ver={run_rec['verification_counts']})", flush=True)

    # Shuffle blinded rater artifacts so presentation order reveals neither method nor journey grouping
    rng.shuffle(blinded_tasks)
    rng.shuffle(rater_story_rows)

    (out_dir / 'runs.jsonl').write_text(
        ''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in runs), encoding='utf-8'
    )
    (out_dir / 'blinded_tasks.jsonl').write_text(
        ''.join(json.dumps(t, ensure_ascii=False) + '\n' for t in blinded_tasks), encoding='utf-8'
    )
    with (out_dir / 'method_key.csv').open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=['task_id', 'case_id', 'person_id', 'method', 'status'])
        w.writeheader()
        w.writerows(method_key_rows)
    with (out_dir / 'rater_story_template.csv').open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=['task_id', 'rater_id', 'coherence'])
        w.writeheader()
        w.writerows(rater_story_rows)
    with (out_dir / 'rater_claim_template.csv').open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(
            f,
            fieldnames=[
                'task_id', 'prop_id', 'rater_id', 'proposition_text', 'has_citation',
                'semantic_label', 'modality_error', 'temporal_order_error',
                'privacy_leak', 'unconfirmed_meaning_promoted', 'stale_revision_used',
            ],
        )
        w.writeheader()
        w.writerows(rater_claim_rows)

    ok_runs = [r for r in runs if r['status'] == 'ok']
    total_ver = Counter()
    for r in ok_runs:
        total_ver.update(r['verification_counts'])

    by_method = {}
    for m in METHODS:
        m_runs = [r for r in runs if r['method'] == m]
        m_ok = [r for r in m_runs if r['status'] == 'ok']
        m_ver = Counter()
        for r in m_ok:
            m_ver.update(r['verification_counts'])
        by_method[m] = {
            'assigned': len(m_runs),
            'ok': len(m_ok),
            'failed': len(m_runs) - len(m_ok),
            'mean_prompt_chars': round(sum(r['prompt_chars'] for r in m_runs) / len(m_runs), 1) if m_runs else 0,
            'mean_sentences': round(sum(r['sentence_count'] for r in m_ok) / len(m_ok), 2) if m_ok else 0,
            'mean_latency_seconds': round(sum(r['telemetry']['latency_seconds'] for r in m_ok) / len(m_ok), 3) if m_ok else None,
            'verification_counts': dict(m_ver),
        }

    summary = {
        'study': 'Study A dev-split engineering & blinding pilot (v0.10.0)',
        'synthetic_only': True,
        'semantic_annotation_completed': False,
        'note': 'Structural verification counts do not establish semantic entailment or narrative coherence; blinded two-rater annotation under annotation_rubric_v1.md is required for scientific comparison.',
        'benchmark': 'lseb-v0.2',
        'split': split,
        'cases_selected': [c['case_id'] for c in cases],
        'persons_selected': [c['owner_id'] for c in cases],
        'model': model,
        'base': base.rstrip('/'),
        'digests_observed': sorted({r['telemetry']['digest'] for r in ok_runs if 'telemetry' in r and 'digest' in r['telemetry']}),
        'seed': seed,
        'num_predict': num_predict,
        'total_runs': len(runs),
        'completed_runs': len(ok_runs),
        'failed_runs': len(runs) - len(ok_runs),
        'coverage': round(len(ok_runs) / len(runs), 4) if runs else 0.0,
        'privacy_canaries_detected': sum(1 for r in runs if r['privacy_canary_detected']),
        'total_sentences': sum(r['sentence_count'] for r in ok_runs),
        'verification_counts': dict(total_ver),
        'mean_latency_seconds': round(sum(r['telemetry']['latency_seconds'] for r in ok_runs) / len(ok_runs), 3) if ok_runs else None,
        'mean_input_tokens': round(sum((r['telemetry'].get('input_tokens') or 0) for r in ok_runs) / len(ok_runs), 1) if ok_runs else None,
        'mean_output_tokens': round(sum((r['telemetry'].get('output_tokens') or 0) for r in ok_runs) / len(ok_runs), 1) if ok_runs else None,
        'by_method': by_method,
    }
    (out_dir / 'pilot_summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--authorized', type=Path, default=Path(__file__).resolve().parents[3] / 'datasets/synthetic/lseb_v02/data/authorized.jsonl')
    parser.add_argument('--model', default='llama3.2:latest')
    parser.add_argument('--base', default='http://100.110.236.59:11434')
    parser.add_argument('--split', choices=['train', 'dev', 'test'], default='dev')
    parser.add_argument('--limit', type=int, default=3)
    parser.add_argument('--seed', type=int, default=2026)
    parser.add_argument('--num-predict', type=int, default=3000)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--confirm-heldout-test', action='store_true')
    args = parser.parse_args()
    res = run_pilot(
        args.authorized, args.out,
        model=args.model, base=args.base, split=args.split,
        limit=args.limit, seed=args.seed, num_predict=args.num_predict,
        confirm_heldout_test=args.confirm_heldout_test,
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))
