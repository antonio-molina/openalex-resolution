from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from pilot.authorship_review import connect_store, save_decision
from pilot.authorship_review_cases import SEED_CANDIDATE_REASON, prepare_batch, provisional_ref, seed_candidate_refs
from pilot.automation_first import resolve_automatically
from test_incremental_review import fixture


class AutomationFirstTests(unittest.TestCase):
    def test_seed_lookup_can_return_competing_profiles_without_a_usable_orcid(self):
        index = {'openalex-seed': {'profile-b', 'profile-a'}}
        row = dict(seed='openalex-seed', raw_orcid=None)
        self.assertEqual(seed_candidate_refs(row, index), ('profile-a', 'profile-b'))
        self.assertEqual(seed_candidate_refs(dict(row, raw_orcid='0000-0002-1825-0097'), index), ())

    def test_seed_only_candidate_does_not_assign_or_trigger_inference(self):
        batch, _ = fixture('Amina Noor Rahman', 'Amina Noor Rahman')
        item = batch['cases'][0]
        item['raw_author'].update(orcid=None, name=None, seed='openalex-seed')
        item['candidates'][0]['reasons'] = [SEED_CANDIDATE_REASON]
        result, = resolve_automatically(batch, adjudicate=None)
        self.assertTrue(result['heuristic'][0]['retrieved_only_by_openalex_id'])
        self.assertEqual(result['action'], 'provisional_profile')
        self.assertEqual(result['ai']['status'], 'no_unblocked_candidate')

    def test_ai_link_without_calibrated_evidence_stays_provisional(self):
        batch, _ = fixture('Amina Noor Rahman', 'Amina Noor Rahman')
        batch['cases'][0]['raw_author']['orcid'] = None
        received = []

        def ai(features):
            received.extend(features)
            return dict(status='completed', verdict='LINK', suggested_profile_ref='profile-a')

        row, = resolve_automatically(batch, adjudicate=ai)
        self.assertTrue(received[0]['exact_full_name'])
        self.assertEqual(row['action'], 'provisional_profile')
        self.assertFalse(row['automatic_anchor_eligible'])
        self.assertTrue(row['needs_review'])
        self.assertEqual(row['review_reason'], 'no_valid_raw_orcid')

    def test_confirm_separate_keeps_reference_and_reuses_review(self):
        batch, case = fixture('Amina Noor Rahman')
        reference = provisional_ref(case)
        row, = resolve_automatically(batch, adjudicate=None)
        self.assertEqual(row['profile_ref'], reference)
        review = dict(batch, automation_review={case['case_id']: {'profile_ref': reference}})
        prepared, = prepare_batch(review).values()
        self.assertEqual(prepared['evidence_sha256'], case['evidence_sha256'])
        with TemporaryDirectory() as folder, connect_store(Path(folder)/'review.sqlite3') as store:
            saved = save_decision(store, prepared, review['batch_id'], dict(
                action='create_profile', reviewer='Synthetic tester', rationale='Confirmed separate.',
                evidence_sha256=prepared['evidence_sha256']))
            self.assertEqual(saved['profile_ref'], reference)
            applied, = resolve_automatically(batch, store, adjudicate=None)
            self.assertEqual((applied['profile_ref'], applied['reason'], applied['needs_review']),
                             (reference, 'saved_review', False))

    def test_protected_case_never_calls_ai_even_with_candidate(self):
        batch, _ = fixture('Amina Noor Rahman', 'Amina Noor Rahman')
        batch['cases'][0]['review_flags'] = ['sensitive']
        row, = resolve_automatically(batch, adjudicate=None)
        self.assertTrue(row['hold'])
        self.assertEqual(row['ai']['status'], 'protected_hold')
        self.assertTrue(row['profile_ref'].startswith('scitility-provisional:'))

    def test_complete_search_and_valid_account_allow_new_profile(self):
        batch, _ = fixture('Amina Noor Rahman')
        batch['cases'][0]['candidate_search_complete'] = True
        row, = resolve_automatically(batch, adjudicate=None)
        self.assertEqual((row['action'], row['profile_state'], row['needs_review']),
                         ('new_profile', 'new', False))
