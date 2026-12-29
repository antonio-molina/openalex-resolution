"""Regression cases for overlapping established-profile proposals."""
from itertools import combinations
import unittest

from pilot.established_subsets import compare_case, maximum_cliques, select_components


class Evidence:
    def __init__(self, linked):
        self.linked = set(linked)

    def pair(self, left, right):
        if (left,right) in self.linked:
            return dict(state='compatible',reasons=['compatible_name_affiliation_and_exact_topic'])
        return dict(state='unresolved',reasons=['no_exact_specific_topic_on_corroborating_works'])


class EstablishedSubsets(unittest.TestCase):
    def test_supported_five_survive_single_bridge(self):
        five = tuple('abcde')
        linked = set(combinations(five,2))|{('c','f')}
        evidence = Evidence(linked)
        self.assertEqual(compare_case(evidence,list('abcdef'),set()),('supported_subset',five))
        self.assertEqual(select_components(evidence,[five,('c','f')],set())[0],[five])

    def test_tied_overlap_remains_separate_even_with_unrelated_pair(self):
        evidence = Evidence({('a','b'),('b','c'),('d','e')})
        self.assertEqual(compare_case(evidence,list('abc'),set()),('tied_maximum_subsets',()))
        self.assertEqual(select_components(evidence,[('a','b'),('b','c'),('d','e')],set())[0],[('d','e')])

    def test_reviewed_standalone_trumps_another_local_proposal(self):
        evidence = Evidence({('a','b'),('b','c')})
        self.assertEqual(compare_case(evidence,list('abc'),set(),{'c'}),('supported_subset',('a','b')))
        self.assertEqual(select_components(evidence,[('a','b'),('b','c')],set(),{'c'})[0],[('a','b')])

    def test_matches_brute_force_for_every_five_node_graph(self):
        nodes = tuple('abcde')
        edges = list(combinations(nodes,2))
        for mask in range(1<<len(edges)):
            linked = {edge for i,edge in enumerate(edges) if (mask>>i)&1}
            expected = []
            for n in range(2,len(nodes)+1):
                largest = [clique for clique in combinations(nodes,n)
                           if all(edge in linked for edge in combinations(clique,2))]
                if largest:
                    expected = largest
            self.assertEqual(maximum_cliques(nodes,lambda a,b:(a,b) in linked),expected)


if __name__ == '__main__':
    unittest.main()
