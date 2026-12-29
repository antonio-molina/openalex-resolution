"""Whole-component regressions for the broader topic corpus draft."""
import unittest

from pilot.competing_profile_scale_score import Unions, component_decisions, position


class ProfileEvidence:
    def __init__(self, pairs, accounts=None):
        self.pairs = pairs
        self.accounts = accounts or {}

    def pair(self, left, right):
        return {'state': 'compatible' if (left,right) in self.pairs else 'unresolved'}

    def profile(self, ref):
        return None, None, None, self.accounts.get(ref,set())

    def winner(self, refs):
        return refs[0]


class CompetingScaleTest(unittest.TestCase):
    def test_overlapping_contests_need_direct_pair_support(self):
        groups=Unions()
        groups.add(['A','B'])
        groups.add(['B','C'])
        evidence=ProfileEvidence({('A','B'),('B','C')})
        survivor,failed,_=component_decisions(evidence,groups)
        self.assertEqual(survivor,{})
        self.assertEqual(failed,{'A','B','C'})
        evidence.pairs.add(('A','C'))
        survivor,failed,_=component_decisions(evidence,groups)
        self.assertEqual(survivor,{'A':'A','B':'A','C':'A'})
        self.assertEqual(failed,set())

    def test_compact_evidence_preserves_original_offsets_and_duplicate_guard(self):
        source=dict(full_raw_names=['Ana Marin','Ana Marin','John James'],
                    focal_byline=[dict(k=1,account='original',raw=['Institute of Applied Physics'])])
        row=position(123,1,'original_ref','grouped','existing',source)
        self.assertEqual(row['raw_orcid'],'original')
        self.assertEqual(row['author_offset'],1)
        self.assertEqual(row['affiliations'],['Institute of Applied Physics'])
        self.assertTrue(row['_frozen_guarded'])


if __name__=='__main__':
    unittest.main()
