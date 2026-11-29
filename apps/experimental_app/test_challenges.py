"""Regression tests for model output challenges and hardened prompt instructions."""
import unittest

from engine import prompt
from model_challenges import MALFORMED_ENVELOPES, ROW_CHALLENGES, SAMPLE_RECORDS, evaluate_challenges
from study import Study


class ModelChallengeTests(unittest.TestCase):
    def test_all_row_and_envelope_challenges_pass(self):
        results = evaluate_challenges()
        self.assertEqual(len(results), len(ROW_CHALLENGES) + len(MALFORMED_ENVELOPES))
        failures = [r for r in results if not r['passed']]
        self.assertEqual(failures, [], f'Challenge regressions: {failures}')

    def test_quarantined_challenges_cannot_be_accepted_in_study(self):
        quarantined_cases = [raw for _, _, raw, _, must_q in ROW_CHALLENGES if must_q]
        for raw in quarantined_cases:
            s = Study('SYN-CHAL', 1, 'H2', 'X', backend_fn=lambda p, r=raw: ({'sentences': [r]}, {'backend': 'challenge'}))
            s.add('Saya mulai belajar melukis di rumah.', 'reported_fact')
            s.add('Saya berencana membagikan pengalaman melukis kepada teman.', 'intention')
            s.generate()
            self.assertIn(s.rows[0]['verification'], ('invalid_reference', 'modality_mismatch'))
            self.assertEqual(s.rows[0]['text'], '')
            with self.assertRaises(ValueError):
                s.review(0, 'accepted')
            with self.assertRaises(ValueError):
                s.review(0, 'deferred')
            # Rejecting is allowed, and approval still requires at least one accepted claim
            s.review(0, 'rejected')
            with self.assertRaises(ValueError):
                s.approve()

    def test_prompt_instructions_clarify_modality_without_weakening_rules(self):
        for method in ('F000', 'F111'):
            text = prompt(SAMPLE_RECORDS, [], method)
            self.assertIn('reported', text)
            self.assertIn('prospective', text)
            self.assertIn('historical_intention', text)
            self.assertIn('jangan gabungkan catatan dengan modality berbeda', text)
            self.assertIn('Jangan tambah fakta atau makna', text)


if __name__ == '__main__':
    unittest.main()
