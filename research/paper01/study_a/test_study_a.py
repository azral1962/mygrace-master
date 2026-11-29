"""Synthetic dry-run unit tests for Study A blinded scorer & pilot runner (no real LLM or human ratings)."""
import json
from pathlib import Path
import tempfile
import unittest

from run_factorial_pilot import run_pilot
from score_annotations import (
    cohens_kappa,
    compute_agreement,
    quadratic_weighted_kappa,
    score_adjudicated,
    validate_blinded_rows,
)


class StudyAScorerTests(unittest.TestCase):
    def test_kappa_metrics(self):
        labels = ['supported', 'supported', 'contradicted', 'unsupported', 'indeterminate']
        self.assertAlmostEqual(cohens_kappa(labels, labels), 1.0)
        self.assertAlmostEqual(quadratic_weighted_kappa([1, 2, 3, 4, 5], [1, 2, 3, 4, 5]), 1.0)
        # Disagreement reduces kappa cleanly below 1.0
        k = quadratic_weighted_kappa([1, 2, 3, 4, 5], [2, 2, 3, 4, 4])
        self.assertTrue(0.5 < k < 1.0)

    def test_blinding_rejects_leaked_method_column(self):
        bad_claim = [{
            'task_id': 'STDA-1', 'prop_id': 'P1', 'rater_id': 'R1',
            'semantic_label': 'supported', 'method': 'F111',
            'modality_error': '0', 'temporal_order_error': '0',
            'privacy_leak': '0', 'unconfirmed_meaning_promoted': '0',
            'stale_revision_used': '0',
        }]
        with self.assertRaises(ValueError):
            validate_blinded_rows(bad_claim, [])

    def test_agreement_and_factorial_scoring_with_failure_sensitivity(self):
        # Synthetic 4-person x 8-cell fixture (one failed generation on P0/F111)
        methods = [f'F{t}{h}{g}' for t in (0, 1) for h in (0, 1) for g in (0, 1)]
        method_key = []
        raw_claims, raw_stories = [], []
        adj_claims, adj_stories = [], []
        idx = 0
        for p in range(4):
            pid = f'P2-{p:04d}'
            for m in methods:
                idx += 1
                tid = f'STDA-{idx:04d}'
                failed = (p == 0 and m == 'F111')
                method_key.append({
                    'task_id': tid, 'case_id': f'{pid}-J0',
                    'person_id': pid, 'method': m,
                    'status': 'failed' if failed else 'ok',
                })
                if failed:
                    continue
                h_on = (m[2] == '1')
                coh = 4 if h_on else 3
                adj_stories.append({'task_id': tid, 'coherence': coh})
                for rater, delta in (('R1', 0), ('R2', 0 if idx % 3 else 1)):
                    raw_stories.append({'task_id': tid, 'rater_id': rater, 'coherence': min(5, coh + delta)})
                for prop in ('P1', 'P2'):
                    row = {
                        'task_id': tid, 'prop_id': prop, 'semantic_label': 'supported',
                        'modality_error': '0', 'temporal_order_error': '0',
                        'privacy_leak': '0', 'unconfirmed_meaning_promoted': '0',
                        'stale_revision_used': '0',
                    }
                    adj_claims.append(row)
                    for rater in ('R1', 'R2'):
                        raw_claims.append({'rater_id': rater, **row})

        agree = compute_agreement(raw_claims, raw_stories)
        self.assertEqual(agree['paired_stories'], 31)
        self.assertAlmostEqual(agree['semantic_cohens_kappa'], 1.0)
        self.assertGreater(agree['coherence_weighted_kappa'], 0.5)

        scored = score_adjudicated(method_key, adj_claims, adj_stories, resamples=500, seed=2026)
        self.assertEqual(scored['total_tasks'], 32)
        self.assertEqual(scored['failed_tasks'], 1)
        self.assertTrue(scored['h_fidelity_noninferior'])
        # Factor H increases observed coherence by +1.0 across all 4 persons
        self.assertAlmostEqual(scored['observed']['coherence']['H']['mean'], 1.0)
        # Conservative sensitivity penalizes the single F111 failure (H=1)
        self.assertLess(
            scored['conservative_failure_sensitivity']['coherence']['H']['mean'],
            scored['observed']['coherence']['H']['mean'],
        )

    def test_pilot_runner_guards_heldout_test_and_emits_blinded_package(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            auth = base / 'authorized.jsonl'
            sample_case = {
                'case_id': 'P2-0002-J0',
                'owner_id': 'P2-0002',
                'split': 'dev',
                'audience': 'family',
                'as_of': '2026-11-29T00:00:00+00:00',
                'events': [
                    {
                        'event_id': 'P2-0002-J0-E00',
                        'owner_id': 'P2-0002',
                        'journey_id': 'P2-0002-J0',
                        'revision': 1,
                        'status': 'completed',
                        'recorded_at': '2020-01-02T00:00:00+00:00',
                        'time': {'earliest': '2020-01-01T00:00:00+00:00', 'latest': '2020-01-01T00:00:00+00:00'},
                        'ai_allowed': True,
                        'audiences': ['self', 'family'],
                        'assertions': [{'claim_id': 'A0', 'kind': 'reported_fact', 'text': 'Saya mencatat resep kue.', 'source_id': 'S0'}],
                        'relates_to': None,
                    }
                ],
            }
            auth.write_text(json.dumps(sample_case) + '\n', encoding='utf-8')

            # Must refuse held-out test split by default
            with self.assertRaises(ValueError):
                run_pilot(auth, base / 'blocked', model='mock', base='http://mock', split='test', limit=1)

            calls = {'n': 0}
            def mock_backend(prompt_text, records, model, base_url):
                calls['n'] += 1
                if calls['n'] == 1:
                    raise ValueError('Incomplete generation: done=True, reason=length')
                return (
                    {'sentences': [{'text': records[0]['text'], 'ids': [records[0]['id']], 'modality': records[0]['modality']}]},
                    {'backend': 'mock', 'actual_llm': False, 'digest': 'mockdigest', 'latency_seconds': 0.01, 'input_tokens': 100, 'output_tokens': 20},
                )

            out = base / 'pilot_out'
            summary = run_pilot(auth, out, model='mock-model', base='http://mock', split='dev', limit=1, seed=2026, backend_fn=mock_backend)
            self.assertEqual(summary['total_runs'], 8)
            self.assertEqual(summary['completed_runs'], 7)
            self.assertEqual(summary['failed_runs'], 1)
            self.assertEqual(summary['verification_counts'].get('exact_source'), 7)
            # Blinded rater templates must never leak method or model names
            for fname in ('blinded_tasks.jsonl', 'rater_story_template.csv', 'rater_claim_template.csv'):
                text = (out / fname).read_text(encoding='utf-8')
                for forbidden in ('F000', 'F111', 'mock-model'):
                    self.assertNotIn(forbidden, text)


if __name__ == '__main__':
    unittest.main()
