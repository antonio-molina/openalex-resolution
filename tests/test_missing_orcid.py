"""Regression checks for feature masking and conservative candidate handling."""
import unittest

from pilot.missing_orcid import blind, propose, score


def row(work, *, team=None, flags=None):
    return dict(id=work, ts='2026-04-04 10:00:00', k='0', doi='10.1/'+work, raw_name='Example Author',
                n='5', kind='article', flag=False,
                collaborators=[{'block': name, 'frequency': '2'} for name in (team or ('aerial baker', 'sylvia hall'))],
                raw_affiliations=['Faculty of Example Studies, Sample University'],
                version_flags=flags or [])


class MissingOrcidTests(unittest.TestCase):
    def test_account_fields_do_not_enter_scorer(self):
        raw = row('W1')
        enriched = dict(raw, raw_orcid='0000-0002-1825-0097', compact='0000000218250097',
                        account_names=1, seed='A123', topic='T123', catalog=[{'id':'I123'}],
                        version_flags=['byline_review', 'global_orcid_review'])
        self.assertEqual(blind(raw), blind(enriched))

    def test_shared_team_and_affiliation_propose(self):
        a,b = blind(row('W1')),blind(row('W2'))
        result = propose([a,b])[a['occurrence']]
        self.assertEqual(result['candidate'], b['occurrence'])
        self.assertEqual(result['support']['rule'], 'exact_raw_affiliation_and_team')
        self.assertEqual(score(result,a['occurrence'],{}), 'unverified')

    def test_protection_and_cross_candidate_consistency(self):
        previous = blind(row('W1', team=['aerial baker','sylvia hall','louis chen','maria jones']))
        a = blind(row('W2'))
        b = blind(row('W3', team=['louis chen','maria jones']))
        self.assertEqual(propose([previous,a,b])[previous['occurrence']]['reason'],
                         'candidate_set_lacks_whole_group_support')
        protected = blind(row('W4', flags=['earlier_sensitive']))
        self.assertEqual(propose([protected,a])[a['occurrence']]['outcome'], 'unresolved')
