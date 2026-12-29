import unittest

from pilot.profile_outward_merge_plan import complete_groups, history_block, choose_survivor


def member(ref, w, account=None):
    return dict(ref=ref, w=w, paper=f'd:test/{w}', profile_state='grouped', account=account)


def pair(a, b, strength=2, account=None):
    return dict(a=a,b=b,decision='recurring_affiliation_and_related_topics',
                left_account=account,right_account=None,left_affiliation_papers=strength,
                right_affiliation_papers=strength,left_collaborator_papers=0,right_collaborator_papers=0)


class OutwardMergePlan(unittest.TestCase):
    def test_prefers_extendable_complete_group_around_orcid(self):
        history={r:[member(r,i,'account' if r=='a' else None)] for i,r in enumerate('abcde',1)}
        pairs=[pair('a','b',3,'account'),pair('a','c',2,'account'),pair('b','c'),
               pair('a','d',2,'account'),pair('b','d'),pair('a','e',2,'account'),
               pair('b','e'),pair('d','e')]
        groups,_=complete_groups(pairs,history,set())
        self.assertEqual(groups,[('a','b','d','e')])
        self.assertEqual(choose_survivor(groups[0],history),'a')

    def test_never_crosses_same_work_or_verified_separation(self):
        history={'a':[member('a',1)],'b':[member('b',1)],'c':[member('c',3)]}
        self.assertEqual(history_block(('a','b'),history,set(),2),'overlapping_paper_or_distinct_positions')
        result,_=complete_groups([pair('a','b'),pair('a','c')],history,{('a','c')})
        self.assertEqual(result,[])
