"""Synthetic dry-run unit tests for Study A blinded scorer (no real LLM or human ratings)."""
import unittest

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


if __name__ == '__main__':
    unittest.main()
