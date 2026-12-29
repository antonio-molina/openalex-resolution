import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from pilot.adjudication_citations import canonical_response
from pilot.adjudication_context import compare_context
from pilot.adjudication_prompt import PROMPT_LIMIT, compact_evidence, validated_response
from pilot.automation_vertex import VertexAdjudicator


def candidate(*, authenticated=False):
    peer = dict(year_gap=1,raw_affiliation_match=True,rare_collaborator_overlap=2,same_topic=True,same_venue=None)
    return dict(candidate_ref='do-not-send-profile-id',exact_full_name=True,compatible_full_name=True,
                raw_name='do-not-send-person-name',
                rich_context=dict(name_operation='normalized_name',compatible_aliases=0,uncertain_aliases=0,
                                  candidate_works=20,closest_known_work_gap=0,comparable_peers=5,
                                  rare_collaborators_repeated=2,account_relation='unavailable',
                                  public_work_claim='third_party',
                                  publisher_position='authenticated_position' if authenticated else 'unconfirmed',
                                  public_employment=None,catalog_affiliation='observed_date_match',peers=[peer]*5))


def case_context(candidates, complete=True, omitted=0):
    for profile in candidates:
        profile['case_context'] = dict(search_complete=complete,shortlist_truncated=bool(omitted),
            has_usable_raw_orcid=False,has_raw_affiliation=True,
            candidate_count=len(candidates)+omitted,eligible_candidate_count=len(candidates)+omitted)
    return candidates


def link(signal='PUBLISHER_POSITION', peer=-1):
    return dict(verdict='LINK',candidate=0,reason='UNIQUE_CORROBORATION',evidence=[
        dict(candidate=0,peer=-1,signal='NAME'),dict(candidate=0,peer=peer,signal=signal)])


class AdjudicationPromptTests(unittest.TestCase):
    def test_authentication_at_exact_position_is_usable(self):
        features = compact_evidence(case_context([candidate(authenticated=True),candidate()], complete=False))
        self.assertEqual(validated_response(link(),features)['candidate'],0)
        features['candidates'][1]['publisher_position'] = 'authenticated_position'
        with self.assertRaises(ValueError):
            validated_response(link(),features)

    def test_names_and_shared_teams_alone_do_not_decide(self):
        features = compact_evidence(case_context([candidate(),candidate()]))
        with self.assertRaises(ValueError):
            validated_response(link('COLLABORATORS',0),features)
        with self.assertRaises(ValueError):
            validated_response(link(),features)
        with self.assertRaises(ValueError):
            validated_response(dict(verdict='KEEP_SEPARATE',candidate=-1,reason='VERIFIED_DISTINCTION',
                                    evidence=[]),features)
        abstention = dict(verdict='INSUFFICIENT_EVIDENCE',candidate=-1,reason='CORRELATED_CONTEXT',evidence=[])
        self.assertEqual(validated_response(abstention,features),abstention)

    def test_name_and_profile_level_citations_are_explicit(self):
        features = compact_evidence(case_context([candidate(authenticated=True)]))
        response = dict(verdict='LINK',candidate=0,name_candidate=0,reason='UNIQUE_CORROBORATION',
                        profile_evidence=[dict(candidate=0,signal='PUBLISHER_POSITION')],paper_evidence=[])
        self.assertEqual(validated_response(canonical_response(response),features),link())
        with self.assertRaises(KeyError):
            canonical_response({k:v for k,v in response.items() if k!='name_candidate'})
        with self.assertRaisesRegex(ValueError,'Required name citation'):
            canonical_response(dict(response,name_candidate=1))
        scoped = dict(candidate=0,peer=0,signal='RECURRING_COLLABORATORS')
        with self.assertRaisesRegex(ValueError,'Invalid profile-level citation'):
            canonical_response(dict(response,profile_evidence=[scoped]))
        with self.assertRaisesRegex(ValueError,'Invalid paper-level citation'):
            canonical_response(dict(response,paper_evidence=[scoped]))

    def test_second_candidate_is_addressed_by_candidate_index(self):
        features = compact_evidence(case_context([candidate(),candidate(authenticated=True)]))
        response = dict(verdict='LINK',candidate=1,name_candidate=1,reason='UNIQUE_CORROBORATION',
                        profile_evidence=[dict(candidate=1,signal='PUBLISHER_POSITION')],
                        paper_evidence=[dict(candidate=1,peer=2,signal='RAW_AFFILIATION')])
        self.assertEqual(validated_response(canonical_response(response),features)['evidence'],[
            dict(candidate=1,peer=-1,signal='NAME'),
            dict(candidate=1,peer=-1,signal='PUBLISHER_POSITION'),
            dict(candidate=1,peer=2,signal='RAW_AFFILIATION')])
        response['paper_evidence'][0]['candidate'] = 0
        with self.assertRaisesRegex(ValueError,'Link lacks consistent name support'):
            validated_response(canonical_response(response),features)

    def test_citation_adapter_preserves_grounding_checks(self):
        features = compact_evidence(case_context([candidate()]))
        response = dict(verdict='LINK',candidate=0,name_candidate=0,reason='UNIQUE_CORROBORATION',
                        profile_evidence=[],paper_evidence=[dict(candidate=0,peer=4,signal='RAW_AFFILIATION')])
        with self.assertRaisesRegex(ValueError,'Link lacks corroboration'):
            validated_response(canonical_response(response),features)
        response['profile_evidence'] = [dict(candidate=0,signal='RECURRING_COLLABORATORS')]
        valid = validated_response(canonical_response(response),features)
        self.assertEqual([x['peer'] for x in valid['evidence']],[-1,-1,4])
        features['candidates'][0]['peers'].pop()
        with self.assertRaisesRegex(ValueError,'Invalid peer evidence ordinal'):
            validated_response(canonical_response(response),features)
        response['paper_evidence'] = []
        features['candidates'][0]['exact_full_name'] = False
        features['candidates'][0]['compatible_full_name'] = False
        with self.assertRaisesRegex(ValueError,'Evidence citation is not supported'):
            validated_response(canonical_response(response),features)

    def test_dense_request_fits_and_only_comparisons_are_sent(self):
        features = case_context([candidate() for _ in range(12)],complete=False,omitted=2)
        with TemporaryDirectory() as folder:
            model = VertexAdjudicator(Path(folder)/'receipts',previews=Path(folder)/'preview')
            body = json.dumps(model.request_body(features))
            self.assertLessEqual(len(body.encode()),PROMPT_LIMIT)
            self.assertNotIn('do-not-send',body)
            self.assertIn('shortlist_truncated',body)
            self.assertEqual(model(features)['status'],'not_run')
            self.assertEqual(len(list((Path(folder)/'preview').glob('*.json'))),1)

    def test_missing_peer_evidence_is_distinct_from_observed_non_match(self):
        case = dict(paper=dict(work_id='work-x',date='2026-03-16',venue='journal'),
            raw_author=dict(name='A Person',orcid=None),
            raw_affiliations=['Department of Literature Example University'])
        profile = dict(name='A Person',aliases=[],orcid=None,affiliations=[],works=[{'work_id':'work-y'}])
        peer = dict(id='work-y',pub='2025-03-01',venue='different',topic=None,n=2,collaborators=[],
                    raw_affiliations=['Department of Mathematics Other University'])
        result = compare_context(case,profile,None,[peer],({},{ }))
        self.assertIsNone(result['peers'][0]['rare_collaborator_overlap'])
        self.assertFalse(result['peers'][0]['raw_affiliation_match'])
        self.assertFalse(result['peers'][0]['same_venue'])
