import unittest

from pilot.cross_id_history_validate import crossref_position_evidence, separately_authenticated_coauthors


class IndependentNegativeTest(unittest.TestCase):
    def test_different_accounts_need_independently_authenticated_coauthor_positions(self):
        left = dict(doi='10.1000/a', raw_name='Alex James Martin')
        right = dict(doi='10.1000/b', raw_name='Alex John Martin')
        first = dict(first='Alex James', last='Martin', account='first', authenticated=True)
        second = dict(first='Alex John', last='Martin', account='second', authenticated=True)
        public = {'10.1000/a': [dict(source='paper-a', authors=[first])],
                  '10.1000/b': [dict(source='paper-b', authors=[second])]}
        self.assertEqual(separately_authenticated_coauthors(left, right, public), [])
        public['10.1000/a'][0]['authors'].append(dict(second, authenticated=False))
        self.assertEqual(separately_authenticated_coauthors(left, right, public), [])
        public['10.1000/a'][0]['authors'][-1] = second
        self.assertEqual(separately_authenticated_coauthors(left, right, public), ['paper-a'])

    def test_publisher_affiliation_contact_must_be_unique_on_the_paper(self):
        payload = {'message': {'items': [{'DOI': '10.1000/a', 'author': [
            {'given': 'Alex', 'affiliation': [{'name': 'shared@example.org personal@example.org'}]},
            {'given': 'Sam', 'affiliation': [{'name': 'shared@example.org'}]},
        ]}]}}
        projected = crossref_position_evidence(payload)['10.1000/a']['authors']
        self.assertEqual([len(a['unique_contacts']) for a in projected], [1, 0])
        self.assertNotIn('@', str(projected))
