from datetime import date
import unittest

from pilot.adjudication_context import catalog_affiliation
from pilot.adjudication_rich_evidence import gate_can_link, observed_affiliations


class RichEvidenceTests(unittest.TestCase):
    def test_observed_date_interval_requires_distinct_dated_papers(self):
        affiliation = 'Division of Clinical Medicine, Case University'
        peers = [
            dict(doi='10.1/first', pub='2025-01-01', raw_affiliations=[affiliation]),
            dict(doi='10.1/first', pub='2025-01-01', raw_affiliations=[affiliation]),
            dict(doi='10.1/second', pub='2025-03-01', raw_affiliations=[affiliation]),
        ]
        self.assertEqual(observed_affiliations(peers[:2]),[])
        profile = dict(affiliations=observed_affiliations(peers))
        tokens = {('division','of','clinical','medicine','case','university')}
        self.assertEqual(catalog_affiliation(profile,tokens,date(2025,2,1)),'observed_date_match')
        self.assertEqual(catalog_affiliation(profile,tokens,date(2025,6,1)),'match_timing_unconfirmed')
        self.assertEqual(catalog_affiliation(profile,set(),date(2025,2,1)),'unavailable')

    def test_context_can_support_gate_only_with_both_signals_and_complete_search(self):
        profile = dict(exact_full_name=True,compatible_full_name=True,name_operation='normalized_name',
                       account_relation='unavailable',publisher_position='unavailable',
                       public_work_claim='unavailable',public_employment=None,
                       catalog_affiliation='observed_date_match',rare_collaborators_repeated=0,peers=[])
        context = dict(candidates=[profile],case=dict(search_complete=True,shortlist_truncated=False))
        self.assertFalse(gate_can_link(context,0))
        profile['rare_collaborators_repeated'] = 1
        self.assertTrue(gate_can_link(context,0))
        context['case']['search_complete'] = False
        self.assertFalse(gate_can_link(context,0))
