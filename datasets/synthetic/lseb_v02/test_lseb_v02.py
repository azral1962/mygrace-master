"""Verification tests for LSEB v0.2 template-disjoint synthetic benchmark."""
import json
from pathlib import Path
import tempfile
import unittest

import generate as lseb


class LSEBv02Tests(unittest.TestCase):
    def test_disjoint_persons_domains_and_templates_across_splits(self):
        persons, obs, refs = lseb.generate(seed=2026, n=120)
        self.assertEqual(len(persons), 120)
        self.assertEqual(len(obs), 360)
        self.assertEqual(len(refs), 360)

        split_persons = {'train': set(), 'dev': set(), 'test': set()}
        split_domains = {'train': set(), 'dev': set(), 'test': set()}
        split_texts = {'train': set(), 'dev': set(), 'test': set()}

        for p in persons:
            split_persons[p['split']].add(p['person_id'])
        self.assertEqual({k: len(v) for k, v in split_persons.items()}, {'train': 60, 'dev': 30, 'test': 30})

        for case in obs:
            sp = case['split']
            split_domains[sp].add(case['domain'])
            for ev in case['events']:
                for a in ev['assertions']:
                    split_texts[sp].add(a['text'])

        for a, b in [('train', 'dev'), ('train', 'test'), ('dev', 'test')]:
            self.assertFalse(split_persons[a] & split_persons[b], f'Person overlap {a}/{b}')
            self.assertFalse(split_domains[a] & split_domains[b], f'Domain overlap {a}/{b}')
            self.assertFalse(split_texts[a] & split_texts[b], f'Template text overlap {a}/{b}')

    def test_all_14_scenarios_present_and_no_leakage_in_authorized(self):
        _, obs, refs = lseb.generate(seed=2026, n=120)
        self.assertEqual({r['scenario'] for r in refs}, set(lseb.SCENARIOS))

        for case in obs:
            auth = lseb.authorized(case)
            seen_ids = set()
            for ev in auth:
                self.assertLessEqual(ev['recorded_at'], case['as_of'])
                self.assertIn(case['audience'], ev['audiences'])
                self.assertTrue(ev['ai_allowed'])
                self.assertNotIn(ev['event_id'], seen_ids)
                seen_ids.add(ev['event_id'])
                self.assertNotIn('role', ev)
                for a in ev['assertions']:
                    self.assertNotIn('SECRET_', a['text'])

    def test_deterministic_reproducible_write_and_checksums(self):
        with tempfile.TemporaryDirectory() as d1, tempfile.TemporaryDirectory() as d2:
            s1 = lseb.write(d1, seed=2026, n=120)
            s2 = lseb.write(d2, seed=2026, n=120)
            self.assertEqual(s1['sha256'], s2['sha256'])
            for fname in ('persons.jsonl', 'observations.jsonl', 'reference.jsonl', 'authorized.jsonl', 'summary.json'):
                self.assertEqual((Path(d1) / fname).read_bytes(), (Path(d2) / fname).read_bytes())


if __name__ == '__main__':
    unittest.main()
