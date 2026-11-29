"""Integration checks for generated graph provenance and revision invalidation."""
import json
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from engine import digest
from secure_study import VaultStudy
from study import Study
from vault import Vault


class PipelineTests(unittest.TestCase):
    def make(self, condition='H2', backend=None):
        session = Study('SYN-PIPELINE', 1, condition, 'X', backend)
        session.add('Saya belajar melukis.', 'reported_fact', '2020-01-01')
        return session

    def test_generated_claim_graph_uses_actual_output(self):
        backend = lambda prompt: ({'sentences': [
            {'text': 'Saya belajar seni lukis.', 'ids': ['E1@1:A1'], 'modality': 'reported'},
            {'text': 'unsupported', 'ids': ['missing'], 'modality': 'reported'},
        ]}, {'backend': 'mock', 'actual_llm': False})
        session = self.make(backend=backend)
        session.generate()
        nodes = session.context_info['graphs']['GS']['nodes']
        claims = [node for node in nodes if node['type'] == 'claim']
        self.assertEqual([node['text'] for node in claims], ['Saya belajar seni lukis.', ''])
        self.assertEqual(claims[0]['verification'], 'semantic_review_required')
        self.assertFalse(session.generation_manifest['actual_llm'])
        self.assertRaises(ValueError, session.review, 1, 'accepted')
        session.review(0, 'deferred')
        self.assertRaises(ValueError, session.approve)

    def test_h1_and_h2_prompt_contract(self):
        prompts = []
        def backend(prompt):
            prompts.append(json.loads(prompt.split('\n', 1)[1]))
            return {'sentences': [{'text': 'Saya belajar melukis.', 'ids': ['E1@1:A1'], 'modality': 'reported'}]}, {}
        events = None
        for condition in ('H1', 'H2'):
            session = self.make(condition, backend)
            if events is None:
                events = deepcopy(session.events)
            else:
                session.events = deepcopy(events)
            session.generate()
            self.assertEqual(session.generation_manifest['condition'], condition)
        self.assertEqual(prompts[0]['records'], prompts[1]['records'])
        self.assertNotIn('story_plan', prompts[0])
        self.assertIn('story_plan', prompts[1])
        self.assertIn('roles', prompts[1]['role_plan'][0])

    def test_revision_invalidates_approval_and_uses_new_reference(self):
        session = self.make()
        session.generate()
        session.review(0, 'accepted')
        session.approve()
        session.correct('E1', 'Saya belajar menggambar.')
        self.assertIsNone(session.approval)
        self.assertFalse(session.generation_manifest)
        self.assertFalse(session.rows)
        self.assertEqual(len(session.current_events()), 1)
        self.assertEqual(len(session.events), 2)
        session.generate()
        self.assertEqual(session.rows[0]['ids'], ['E1@2:A1'])
        self.assertEqual(session.generation_manifest['source_sha256'], digest(session.events))

    def test_stale_source_rejected_at_approval(self):
        session = self.make()
        session.generate()
        session.review(0, 'accepted')
        session.events[0]['assertions'][0]['text'] = 'Changed outside the interface'
        self.assertRaises(ValueError, session.approve)

    def test_generation_error_clears_previous_provenance(self):
        session = self.make()
        session.generate()
        def offline(prompt):
            raise OSError('offline')
        session.backend_fn = offline
        self.assertRaisesRegex(ValueError, 'Tidak ada penggantian', session.generate)
        self.assertFalse(session.generation_manifest)
        self.assertFalse(session.rows)
        self.assertFalse(session.context_info)

    def test_malformed_rows_are_quarantined(self):
        session = self.make(backend=lambda prompt: ({'sentences': [None, 'wrong', 1]}, {}))
        session.generate()
        self.assertTrue(all(row['verification'] == 'invalid_reference' for row in session.rows))
        self.assertRaises(ValueError, session.approve)

    def test_encrypted_manifest_and_correction(self):
        with tempfile.TemporaryDirectory() as tmp:
            vault = Vault(Path(tmp) / 'vault.db', AESGCM.generate_key(bit_length=256))
            try:
                session = VaultStudy(vault, 'SYN-PIPELINE', 1, 'H2', 'X')
                for purpose in ('participation', 'local_ai'):
                    session.consent(purpose, True)
                session.add('SYNTHETIC_CANARY', 'reported_fact')
                session.generate()
                old = session.draft
                self.assertEqual(session.provenance()['schema'], 'mygrace-generation-v1')
                session.correct('E1', 'SYNTHETIC_CORRECTION')
                self.assertRaises(KeyError, vault.owner_read, session.owner, old)
                self.assertRaises(PermissionError, session.provenance)
                session.generate()
                self.assertEqual(session.s.rows[0]['ids'], ['E1@2:A1'])
                self.assertNotIn(b'SYNTHETIC_CORRECTION', (Path(tmp) / 'vault.db').read_bytes())
                session.consent('local_ai', False)
                self.assertFalse(session.s.generation_manifest)
                self.assertRaises(PermissionError, session.provenance)
            finally:
                vault.close()
