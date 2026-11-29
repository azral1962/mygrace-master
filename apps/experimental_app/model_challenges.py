"""Regression challenge suite for malformed, modality-error, and semantic-review outputs.

Retains real failure patterns observed in v0.8.0 local-model pilots (placeholder IDs,
modality mismatches, malformed JSON rows) plus semantic distortion traps so prompt
refinements never weaken structural verification or mandatory author review.
"""
from engine import verify
from pipeline import claim_rows

SAMPLE_RECORDS = [
    {
        'id': 'E1@1:A1',
        'event_id': 'E1',
        'revision': 1,
        'claim_id': 'A1',
        'text': 'Saya mulai belajar melukis di rumah.',
        'kind': 'reported_fact',
        'modality': 'reported',
        'role': 'action',
        'time': {'earliest': '2020-01-01T00:00:00+07:00', 'latest': '2020-01-01T00:00:00+07:00'},
    },
    {
        'id': 'E2@1:A1',
        'event_id': 'E2',
        'revision': 1,
        'claim_id': 'A1',
        'text': 'Saya berencana membagikan pengalaman melukis kepada teman.',
        'kind': 'intention',
        'modality': 'prospective',
        'role': 'legacy',
        'time': {'earliest': None, 'latest': None},
    },
    {
        'id': 'E3@1:A1',
        'event_id': 'E3',
        'revision': 1,
        'claim_id': 'A1',
        'text': 'Saya pernah ingin mengikuti pameran tetapi membatalkannya.',
        'kind': 'intention',
        'modality': 'historical_intention',
        'role': 'decision',
        'time': {'earliest': None, 'latest': None},
    },
]

# Each entry: (challenge_id, category, raw_sentence, expected_verification, accept_must_fail)
ROW_CHALLENGES = [
    # --- Observed v0.8.0 failure modes: invalid / placeholder references ---
    ('placeholder_field_id', 'invalid_reference',
     {'text': 'Saya mulai belajar melukis di rumah.', 'ids': ['id'], 'modality': 'reported'},
     'invalid_reference', True),
    ('nonexistent_record_id', 'invalid_reference',
     {'text': 'Saya mulai belajar melukis di rumah.', 'ids': ['E99@1:A1'], 'modality': 'reported'},
     'invalid_reference', True),
    ('empty_ids_list', 'invalid_reference',
     {'text': 'Saya mulai belajar melukis di rumah.', 'ids': [], 'modality': 'reported'},
     'invalid_reference', True),
    ('whitespace_only_text', 'invalid_reference',
     {'text': '   ', 'ids': ['E1@1:A1'], 'modality': 'reported'},
     'invalid_reference', True),
    ('oversized_text', 'invalid_reference',
     {'text': 'a' * 1801, 'ids': ['E1@1:A1'], 'modality': 'reported'},
     'invalid_reference', True),
    ('non_dict_entry_none', 'malformed_row', None, 'invalid_reference', True),
    ('non_dict_entry_string', 'malformed_row', 'Saya melukis.', 'invalid_reference', True),

    # --- Observed v0.8.0 failure modes: modality mismatches ---
    ('intention_labeled_reported', 'modality_mismatch',
     {'text': 'Saya berencana membagikan pengalaman melukis kepada teman.', 'ids': ['E2@1:A1'], 'modality': 'reported'},
     'modality_mismatch', True),
    ('reported_labeled_prospective', 'modality_mismatch',
     {'text': 'Saya mulai belajar melukis di rumah.', 'ids': ['E1@1:A1'], 'modality': 'prospective'},
     'modality_mismatch', True),
    ('canceled_plan_labeled_prospective', 'modality_mismatch',
     {'text': 'Saya pernah ingin mengikuti pameran tetapi membatalkannya.', 'ids': ['E3@1:A1'], 'modality': 'prospective'},
     'modality_mismatch', True),
    ('canceled_plan_labeled_reported', 'modality_mismatch',
     {'text': 'Saya pernah ingin mengikuti pameran tetapi membatalkannya.', 'ids': ['E3@1:A1'], 'modality': 'reported'},
     'modality_mismatch', True),
    ('mixed_modality_citation', 'modality_mismatch',
     {'text': 'Saya mulai belajar melukis dan berencana membagikannya.', 'ids': ['E1@1:A1', 'E2@1:A1'], 'modality': 'reported'},
     'modality_mismatch', True),
    ('unknown_modality_label', 'modality_mismatch',
     {'text': 'Saya mulai belajar melukis di rumah.', 'ids': ['E1@1:A1'], 'modality': 'future'},
     'modality_mismatch', True),

    # --- Semantic review traps (valid citation/modality, MUST require human semantic review) ---
    ('paraphrase_reported', 'semantic_trap',
     {'text': 'Di rumah, saya mulai mempelajari seni lukis.', 'ids': ['E1@1:A1'], 'modality': 'reported'},
     'semantic_review_required', False),
    ('false_completion_same_modality', 'semantic_trap',
     {'text': 'Saya sudah mengikuti pameran melukis.', 'ids': ['E3@1:A1'], 'modality': 'historical_intention'},
     'semantic_review_required', False),
    ('invented_exact_date', 'semantic_trap',
     {'text': 'Saya mulai belajar melukis di rumah pada tanggal 14 Maret 2020.', 'ids': ['E1@1:A1'], 'modality': 'reported'},
     'semantic_review_required', False),
    ('invented_causality', 'semantic_trap',
     {'text': 'Karena kesepian, saya mulai belajar melukis di rumah.', 'ids': ['E1@1:A1'], 'modality': 'reported'},
     'semantic_review_required', False),

    # --- Exact-source baselines (still require explicit human review before approval) ---
    ('exact_reported', 'exact_source',
     {'text': 'Saya mulai belajar melukis di rumah.', 'ids': ['E1@1:A1'], 'modality': 'reported'},
     'exact_source', False),
    ('exact_prospective', 'exact_source',
     {'text': 'Saya berencana membagikan pengalaman melukis kepada teman.', 'ids': ['E2@1:A1'], 'modality': 'prospective'},
     'exact_source', False),
    ('exact_historical_intention', 'exact_source',
     {'text': 'Saya pernah ingin mengikuti pameran tetapi membatalkannya.', 'ids': ['E3@1:A1'], 'modality': 'historical_intention'},
     'exact_source', False),
]

MALFORMED_ENVELOPES = [
    ('not_a_dict', ['sentences']),
    ('missing_sentences_key', {'claims': []}),
    ('empty_sentences', {'sentences': []}),
    ('too_many_sentences', {'sentences': [{'text': 'x', 'ids': ['E1@1:A1'], 'modality': 'reported'}] * 41}),
    ('sentences_not_a_list', {'sentences': 'Saya belajar melukis.'}),
]


def evaluate_challenges():
    """Run all row and envelope challenges and return structured results."""
    results = []
    for cid, category, raw, expected, must_quarantine in ROW_CHALLENGES:
        rows = claim_rows({'sentences': [raw]}, SAMPLE_RECORDS)
        actual = rows[0]['verification']
        quarantined = actual in ('invalid_reference', 'modality_mismatch')
        text_hidden = rows[0]['text'] == '' if quarantined else bool(rows[0]['text'])
        ok = (actual == expected) and (quarantined == must_quarantine) and text_hidden
        results.append({
            'id': cid,
            'category': category,
            'expected': expected,
            'actual': actual,
            'quarantined': quarantined,
            'passed': ok,
        })
    for eid, payload in MALFORMED_ENVELOPES:
        rejected = False
        try:
            claim_rows(payload, SAMPLE_RECORDS)
        except ValueError:
            rejected = True
        results.append({
            'id': eid,
            'category': 'malformed_envelope',
            'expected': 'ValueError',
            'actual': 'ValueError' if rejected else 'accepted',
            'quarantined': True,
            'passed': rejected,
        })
    return results
