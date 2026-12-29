import unittest

from pilot.competing_profile_merge import decide, guarded, pair_decision


def byline(number,name,profile_ref,**fields):
    return dict(work_id=f'https://openalex.org/W{number}',source_updated_at='2026-01-01T00:00:00.000000Z',
                author_offset=0,raw_name=name,raw_orcid=None,full_raw_names=[name],publication_year='2025',
                profile_ref=profile_ref,profile_state='grouped',reason_code='cluster_context_corroborated',
                sensitive='false',historical_sensitive='false',version_guard='false',
                affiliations=['Department of Statistics Example University'],topic='T1',topic_name='Sampling theory',
                title=f'Test paper {number}',doi=f'10.1234/fixture.{number}') | fields


class CompetingProfileMergeTests(unittest.TestCase):
    def test_bigquery_false_flags_remain_false(self):
        row=byline(1,'Eleanor Noor Sample','a')
        self.assertFalse(guarded(row))
        self.assertTrue(guarded(dict(row,version_guard='true')))
        self.assertTrue(guarded(dict(row,profile_state='held')))

    def test_name_variant_can_pass_with_affiliation_and_topic(self):
        left=byline(1,'Eleanor Noor Sample','a')
        right=byline(2,'Eleanor N Sample','b')
        outcome=pair_decision([left],[right],set())
        self.assertEqual(outcome['state'],'compatible')
        self.assertEqual(outcome['evidence']['name_operation'],'initials_or_omitted_tokens')
        outcome=pair_decision([left],[dict(right,topic='T2')],set())
        self.assertEqual(outcome['state'],'unresolved')

    def test_transitive_name_bridge_cannot_merge_three_candidates(self):
        a=byline(1,'Eleanor Noor Sample','a')
        b=byline(2,'Eleanor N Sample','b')
        c=byline(3,'Eleanor Noura Sample','c')
        incoming=byline(4,'Eleanor N Sample','standalone',profile_state='unresolved')
        item=dict(case=dict(case_id='test'),profiles=[dict(profile=dict(profile_ref=r,orcid=None)) for r in 'abc'])
        result=decide(item,{'a':[a],'b':[b],'c':[c]},incoming)
        self.assertEqual(result['state'],'unresolved')
        self.assertEqual(result['incoming_final_ref'],'standalone')
        self.assertFalse(result['redirects'])

    def test_doi_or_account_conflict_vetoes_context_match(self):
        a=byline(1,'Eleanor Noor Sample','a')
        b=byline(2,'Eleanor Noor Sample','b',doi=a['doi'])
        result=pair_decision([a],[b],{'0000000300833865','0000000349921831'})
        self.assertEqual(result['state'],'held')
        self.assertIn('conflicting_valid_orcids',result['reasons'])
        self.assertIn('work_or_doi_overlap',result['reasons'])
