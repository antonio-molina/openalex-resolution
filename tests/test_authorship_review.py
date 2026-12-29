"""Regression coverage for ordering and replay of documented review decisions."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from pilot.authorship_review import DecisionConflict, connect_store, decision_for, save_decision
from pilot.authorship_review_cases import prepare_batch


def batch():
    works = [{'work_id': f'W{n}', 'date': f'2025-01-0{n}' if n else None} for n in range(7)]
    candidate = dict(profile_ref='profile-a', name='A Person', works=works,
                     affiliations=[{'name': 'Example University'}])
    item = dict(paper={'work_id': 'W7', 'title': 'A publication'}, raw_author={'name': 'A Person'},
                raw_affiliations=['Example University'], source_updated_at='2026-01-02T03:04:05.123456Z',
                author_offset=1, candidates=[candidate])
    return dict(schema_version=1, batch_id='fixture', snapshot='source', catalog_revision='r1', cases=[item])


class ReviewTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.store_path = Path(temp.name)/'decisions.sqlite3'
        self.case = next(iter(prepare_batch(batch()).values()))

    def request(self, case, action='create_profile', **changes):
        return dict(dict(action=action, reviewer='Reviewer', rationale='Confirmed byline evidence.',
                         evidence_sha256=case['evidence_sha256']), **changes)

    def test_latest_works_and_exact_timestamp(self):
        candidate = self.case['candidates'][0]
        self.assertEqual([x['work_id'] for x in candidate['works']], ['W6','W5','W4','W3','W2'])
        self.assertEqual(candidate['dated_works'], 6)
        alternate = batch()
        alternate['cases'][0]['source_updated_at'] = '2026-01-02T04:04:05.123456+01:00'
        self.assertEqual(self.case, next(iter(prepare_batch(alternate).values())))

    def test_assign_only_to_displayed_candidate(self):
        with connect_store(self.store_path) as db:
            with self.assertRaises(ValueError):
                save_decision(db, self.case, 'fixture',
                              self.request(self.case, 'assign_candidate', profile_ref='other'))
            chosen = save_decision(db, self.case, 'fixture',
                                   self.request(self.case, 'assign_candidate', profile_ref='profile-a'))
            self.assertEqual(chosen['profile_ref'], 'profile-a')
            self.assertIsNone(chosen['new_profile'])

    def test_new_profile_and_safe_rereview(self):
        request = self.request(self.case)
        with connect_store(self.store_path) as db:
            first = save_decision(db, self.case, 'fixture', request)
        revised_input = batch()
        revised_input['catalog_revision'] = 'r2'
        revised = next(iter(prepare_batch(revised_input).values()))
        with connect_store(self.store_path) as db:
            self.assertEqual(first, decision_for(db, self.case))
            self.assertEqual(first, save_decision(db, self.case, 'fixture', request))
            with self.assertRaises(DecisionConflict):
                decision_for(db, revised)
            with self.assertRaises(DecisionConflict):
                save_decision(db, revised, 'fixture-2', self.request(revised))
            second = save_decision(db, revised, 'fixture-2',
                                   self.request(revised, supersedes=first['decision_id']))
            self.assertEqual(second['profile_ref'], first['profile_ref'])
            self.assertEqual(second['supersedes'], first['decision_id'])
            self.assertEqual(db.execute('SELECT COUNT(*) FROM authorship_decisions_v1').fetchone()[0], 2)


if __name__ == '__main__':
    unittest.main()
