"""Blinded Study A annotation scorer, inter-rater agreement, and factorial contrast engine.

Python standard library only. Validates blinded annotation tables against
`annotation_rubric_v1.md`, computes pre-adjudication Cohen's kappa and quadratic
weighted kappa, claim-level fidelity/error rates, and person-clustered bootstrap
95% CIs for T/H/G factorial contrasts with conservative failure sensitivity.
"""
from collections import defaultdict
import csv
import json
from pathlib import Path
import random
import re

SEMANTIC_LABELS = ('supported', 'contradicted', 'unsupported', 'indeterminate')
ERROR_FLAGS = (
    'modality_error',
    'temporal_order_error',
    'privacy_leak',
    'unconfirmed_meaning_promoted',
    'stale_revision_used',
)
METHOD_RE = re.compile(r'^F([01])([01])([01])$')


def cohens_kappa(y1: list[str], y2: list[str], categories=SEMANTIC_LABELS) -> float:
    """Unweighted Cohen's kappa for categorical labels."""
    if len(y1) != len(y2) or not y1:
        raise ValueError('Rater lists must be non-empty and equal length.')
    n = len(y1)
    po = sum(a == b for a, b in zip(y1, y2)) / n
    pe = sum((y1.count(c) / n) * (y2.count(c) / n) for c in categories)
    if abs(1.0 - pe) < 1e-12:
        return 1.0 if abs(1.0 - po) < 1e-12 else 0.0
    return (po - pe) / (1.0 - pe)


def quadratic_weighted_kappa(y1: list[int], y2: list[int], min_rating: int = 1, max_rating: int = 5) -> float:
    """Quadratic weighted kappa for ordinal 1-5 coherence ratings."""
    if len(y1) != len(y2) or not y1:
        raise ValueError('Ordinal rating lists must be non-empty and equal length.')
    k = max_rating - min_rating + 1
    n = len(y1)
    obs = [[0] * k for _ in range(k)]
    h1 = [0] * k
    h2 = [0] * k
    for a, b in zip(y1, y2):
        ia, ib = int(a) - min_rating, int(b) - min_rating
        if not (0 <= ia < k and 0 <= ib < k):
            raise ValueError(f'Coherence rating out of [{min_rating}, {max_rating}]: {(a, b)}')
        obs[ia][ib] += 1
        h1[ia] += 1
        h2[ib] += 1
    denom = float((k - 1) ** 2)
    num_w = 0.0
    den_w = 0.0
    for i in range(k):
        for j in range(k):
            w = ((i - j) ** 2) / denom
            expected = (h1[i] * h2[j]) / n
            num_w += w * obs[i][j]
            den_w += w * expected
    if abs(den_w) < 1e-12:
        return 1.0 if abs(num_w) < 1e-12 else 0.0
    return 1.0 - (num_w / den_w)


def validate_blinded_rows(claim_rows: list[dict], story_rows: list[dict]):
    """Validate annotation schema and ensure no unblinded method labels leaked into rater sheets."""
    forbidden = {'method', 'condition', 'scenario', 'model'}
    for row in claim_rows:
        if forbidden & set(row.keys()):
            raise ValueError(f'Unblinded column found in claim annotations: {sorted(forbidden & set(row.keys()))}')
        if row.get('semantic_label') not in SEMANTIC_LABELS:
            raise ValueError(f"Invalid semantic_label: {row.get('semantic_label')!r}")
        for flag in ERROR_FLAGS:
            if str(row.get(flag, '')) not in ('0', '1'):
                raise ValueError(f'Invalid binary error flag {flag}={row.get(flag)!r}')
    for row in story_rows:
        if forbidden & set(row.keys()):
            raise ValueError(f'Unblinded column found in story annotations: {sorted(forbidden & set(row.keys()))}')
        score = int(row['coherence'])
        if not 1 <= score <= 5:
            raise ValueError(f'Coherence score out of 1..5: {score}')


def compute_agreement(claim_rows: list[dict], story_rows: list[dict]) -> dict:
    """Compute pre-adjudication agreement across exactly two independent raters."""
    validate_blinded_rows(claim_rows, story_rows)
    by_prop = defaultdict(dict)
    for row in claim_rows:
        by_prop[(row['task_id'], row['prop_id'])][row['rater_id']] = row['semantic_label']
    paired_c1, paired_c2 = [], []
    for key in sorted(by_prop):
        raters = sorted(by_prop[key])
        if len(raters) == 2:
            paired_c1.append(by_prop[key][raters[0]])
            paired_c2.append(by_prop[key][raters[1]])

    by_story = defaultdict(dict)
    for row in story_rows:
        by_story[row['task_id']][row['rater_id']] = int(row['coherence'])
    paired_s1, paired_s2 = [], []
    for tid in sorted(by_story):
        raters = sorted(by_story[tid])
        if len(raters) == 2:
            paired_s1.append(by_story[tid][raters[0]])
            paired_s2.append(by_story[tid][raters[1]])

    return {
        'paired_propositions': len(paired_c1),
        'semantic_cohens_kappa': round(cohens_kappa(paired_c1, paired_c2), 4) if paired_c1 else None,
        'paired_stories': len(paired_s1),
        'coherence_weighted_kappa': round(quadratic_weighted_kappa(paired_s1, paired_s2), 4) if paired_s1 else None,
    }


def _factor_codes(method: str) -> dict[str, int]:
    m = METHOD_RE.fullmatch(method)
    if not m:
        raise ValueError(f'Invalid factorial method code: {method!r}')
    t, h, g = (1 if bit == '1' else -1 for bit in m.groups())
    return {'T': t, 'H': h, 'G': g}


def _bootstrap_mean_ci(values: list[float], *, resamples: int = 2000, seed: int = 2026) -> dict:
    if not values:
        return {'n_persons': 0, 'mean': None, 'ci_low': None, 'ci_high': None}
    n = len(values)
    mean = sum(values) / n
    rng = random.Random(seed)
    boots = sorted(sum(rng.choices(values, k=n)) / n for _ in range(resamples))
    lo = boots[int(0.025 * resamples)]
    hi = boots[min(resamples - 1, int(0.975 * resamples))]
    return {
        'n_persons': n,
        'mean': round(mean, 4),
        'ci_low': round(lo, 4),
        'ci_high': round(hi, 4),
    }


def score_adjudicated(
    method_key: list[dict],
    adjudicated_claims: list[dict],
    adjudicated_stories: list[dict],
    *,
    noninferiority_margin: float = -0.02,
    resamples: int = 2000,
    seed: int = 2026,
) -> dict:
    """Join sequestered method_key with adjudicated ratings and compute T/H/G factorial effects.

    `method_key` rows require: task_id, case_id, person_id, method (F000..F111), status ('ok' | 'failed').
    Supports conservative failure-inclusion sensitivity (failed generation -> coherence=1, precision=0.0).
    """
    claims_by_task = defaultdict(list)
    for row in adjudicated_claims:
        if row['semantic_label'] not in SEMANTIC_LABELS:
            raise ValueError(f"Invalid semantic_label: {row['semantic_label']!r}")
        claims_by_task[row['task_id']].append(row)
    coherence_by_task = {row['task_id']: int(row['coherence']) for row in adjudicated_stories}

    per_task = []
    failed_count = 0
    for entry in method_key:
        tid = entry['task_id']
        codes = _factor_codes(entry['method'])
        status = entry.get('status', 'ok')
        if status != 'ok':
            failed_count += 1
            per_task.append({
                'task_id': tid,
                'case_id': entry['case_id'],
                'person_id': entry['person_id'],
                'method': entry['method'],
                'codes': codes,
                'status': 'failed',
                'coherence_obs': None,
                'precision_obs': None,
                'coherence_cons': 1.0,
                'precision_cons': 0.0,
                'error_rates': {f: 0.0 for f in ERROR_FLAGS},
            })
            continue
        t_claims = claims_by_task[tid]
        n_props = len(t_claims)
        supported = sum(c['semantic_label'] == 'supported' for c in t_claims)
        precision = (supported / n_props) if n_props else 0.0
        coh = float(coherence_by_task[tid])
        err_rates = {
            f: (sum(int(c[f]) for c in t_claims) / n_props) if n_props else 0.0
            for f in ERROR_FLAGS
        }
        per_task.append({
            'task_id': tid,
            'case_id': entry['case_id'],
            'person_id': entry['person_id'],
            'method': entry['method'],
            'codes': codes,
            'status': 'ok',
            'coherence_obs': coh,
            'precision_obs': precision,
            'coherence_cons': coh,
            'precision_cons': precision,
            'error_rates': err_rates,
        })

    def factorial_effects(metric_key: str) -> dict:
        out = {}
        for factor in ('T', 'H', 'G'):
            by_person = defaultdict(lambda: {1: [], -1: []})
            for item in per_task:
                val = item[metric_key]
                if val is None:
                    continue
                by_person[item['person_id']][item['codes'][factor]].append(val)
            contrasts = []
            for pid in sorted(by_person):
                pos = by_person[pid][1]
                neg = by_person[pid][-1]
                if pos and neg:
                    contrasts.append((sum(pos) / len(pos)) - (sum(neg) / len(neg)))
            out[factor] = _bootstrap_mean_ci(contrasts, resamples=resamples, seed=seed)
        return out

    obs_coh = factorial_effects('coherence_obs')
    obs_prec = factorial_effects('precision_obs')
    cons_coh = factorial_effects('coherence_cons')
    cons_prec = factorial_effects('precision_cons')

    h_prec_lo = obs_prec['H']['ci_low']
    fidelity_noninferior = (h_prec_lo is not None) and (h_prec_lo >= noninferiority_margin)

    ok_items = [x for x in per_task if x['status'] == 'ok']
    aggregate_errors = {
        f: round(sum(x['error_rates'][f] for x in ok_items) / len(ok_items), 4) if ok_items else 0.0
        for f in ERROR_FLAGS
    }

    return {
        'total_tasks': len(per_task),
        'completed_tasks': len(ok_items),
        'failed_tasks': failed_count,
        'coverage': round(len(ok_items) / len(per_task), 4) if per_task else 0.0,
        'observed': {'coherence': obs_coh, 'supported_precision': obs_prec},
        'conservative_failure_sensitivity': {'coherence': cons_coh, 'supported_precision': cons_prec},
        'h_fidelity_noninferiority_margin': noninferiority_margin,
        'h_fidelity_noninferior': fidelity_noninferior,
        'mean_error_rates_observed': aggregate_errors,
    }


def load_csv(path: Path) -> list[dict]:
    with Path(path).open(encoding='utf-8', newline='') as handle:
        return list(csv.DictReader(handle))
