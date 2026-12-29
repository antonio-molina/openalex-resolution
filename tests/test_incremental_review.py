"""Specific regressions for the incremental decision and replay rules."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from pilot.authorship_review import connect_store, save_decision
from pilot.authorship_review_cases import prepare_batch
from pilot.compatible_names import compare
from pilot.incremental_review import resolve_batch

ACCOUNT = '0000-0002-1825-0097'


def fixture(name, candidate_name=None):
    item = dict(
        paper={'work_id': 'https://openalex.org/W123', 'date': '2026-03-16'},
        source_updated_at='2026-04-02T10:01:02.123456Z', author_offset=0,
        raw_author={'name': name, 'orcid': ACCOUNT}, raw_affiliations=[], candidates=[],
    )
    if candidate_name:
        item['candidates'].append(dict(profile_ref='profile-a', name=candidate_name, orcid=ACCOUNT,
                                       state='grouped', aliases=[], affiliations=[], works=[]))
    batch = dict(schema_version=1, batch_id='fixture', snapshot='fixture-source',
                 catalog_revision='r1', cases=[item])
    case = next(iter(prepare_batch(batch).values()))
    batch['account_context'] = {case['case_id']: {'scope_checked': True}}
    return batch, case


class IncrementalTests(unittest.TestCase):
    def test_generic_variants_link(self):
        for name, candidate, reason in [
            ('Amina N Rahman', 'Amina Noor Rahman', 'initials_or_omitted_tokens'),
            ('Zhang Wei', 'Wei Zhang', 'token_order'),
            ('Maria Luisa Fernandez', 'María-Luisa Fernández', 'diacritics'),
            ('Antonio J Molina', 'Antonio Jose Molina Gutierrez', 'initials_or_omitted_tokens'),
        ]:
            with self.subTest(name=name):
                batch, _ = fixture(name, candidate)
                row, = resolve_batch(batch)
                self.assertEqual((row['action'], row['profile_ref'], row['reason']),
                                 ('existing_profile', 'profile-a', reason))

    def test_conflict_and_indeterminate_cases(self):
        batch, _ = fixture('Claudia Maria Gomez', 'Antonio Jose Molina')
        self.assertEqual(resolve_batch(batch)[0]['action'], 'hold')
        self.assertEqual(compare('Eleanor Thompson', 'Elenor Thompson'),
                         ('unknown', 'one_token_edit_requires_review'))
        self.assertEqual(compare('Sarah Chen', 'Sarah Chan')[0], 'unknown')
        self.assertEqual(compare('Алексей Иванов', 'Aleksei Ivanov')[0], 'unknown')
        batch, _ = fixture('Jessica L Lee', 'Jessica Laura Lee')
        batch['cases'][0]['candidates'][0]['aliases'] = ['Jonathan Luke Lee']
        self.assertNotEqual(resolve_batch(batch)[0]['action'], 'existing_profile')

    def test_new_ref_stable_and_saved_review_reused(self):
        batch, case = fixture('Amina Noor Rahman')
        first, = resolve_batch(batch)
        self.assertEqual(first['action'], 'new_profile')
        self.assertEqual(first, resolve_batch(batch)[0])
        with TemporaryDirectory() as temporary:
            path = Path(temporary)/'decisions.sqlite3'
            with connect_store(path) as db:
                saved = save_decision(db, case, 'fixture', dict(
                    action='create_profile', reviewer='Synthetic tester', rationale='Confirmed from fixture.',
                    evidence_sha256=case['evidence_sha256']))
            with connect_store(path) as db:
                applied, = resolve_batch(batch, db)
                self.assertEqual((applied['reason'], applied['profile_ref'], applied['explanation']),
                                 ('saved_review', saved['profile_ref'], 'Confirmed from fixture.'))
                changed = dict(batch, catalog_revision='r2')
                self.assertEqual(resolve_batch(changed, db)[0]['reason'], 'stale_review')

    def test_same_work_does_not_get_second_assignment(self):
        batch, _ = fixture('Amina Noor Rahman', 'Amina Noor Rahman')
        batch['cases'][0]['candidates'][0]['works'].append(batch['cases'][0]['paper'])
        row, = resolve_batch(batch)
        self.assertEqual((row['action'], row['reason']), ('hold', 'candidate_protected'))
