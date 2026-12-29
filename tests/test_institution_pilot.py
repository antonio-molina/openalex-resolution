import sqlite3
import tempfile
import unittest
from pathlib import Path

from pilot.institution_extract import IMPORTER, RETRACTIONS, importer_where
from pilot.institution_resolve import Institutions, decide, temporal_status
from pilot.institution_scale_archive import BUNDLE, lookup


def institution(id,name,ror=None):
    return dict(id=id,display_name=name,ror=ror,country_code=None,aliases=[],lineage=[])


class InstitutionPilotTests(unittest.TestCase):
    def setUp(self):
        self.context = dict(state='grouped',scope=dict(publication_date='2022-05-01',is_retracted=False,
                                                      retraction_notice=False,indexed_retraction_doi=False))

    def test_importer_where_keeps_both_retractions_doi_columns(self):
        predicate = importer_where(IMPORTER)
        self.assertIn("primary_location.source.type != 'repository'",predicate)
        self.assertIn("publication_date >= '2014-01-01'",predicate)
        self.assertIn("OR (type IN ('retraction')",predicate)
        self.assertEqual(predicate.count(RETRACTIONS),2)
        self.assertIn('SELECT original_paper_doi',predicate)
        self.assertIn('SELECT retraction_doi',predicate)

    def test_a_published_hold_keeps_a_plausible_institution_on_hold(self):
        catalog = Institutions([institution('I1','Example University')])
        item = dict(raw='School of Science, Example University',linked_ids=['I1'])
        self.assertEqual(decide(item,self.context,[],catalog)['proposal'],'I1')
        held = decide(item,dict(self.context,state='grouped_on_hold'),[],catalog)
        self.assertEqual(held['reason'],'profile_identity_on_hold')
        self.assertIsNone(held['proposal'])

    def test_direct_link_and_raw_name_disagreement_requires_review(self):
        catalog = Institutions([institution('I1','Example University'),institution('I2','Example Hospital')])
        decision = decide(dict(raw='Example Hospital',linked_ids=['I1']),self.context,[],catalog)
        self.assertEqual(decision['reason'],'raw_name_and_source_link_disagree')
        self.assertEqual(decision['candidates'],['I1','I2'])
        self.assertIsNone(decision['proposal'])

    def test_dated_owner_ror_can_corroborate_an_explicit_raw_institution(self):
        catalog = Institutions([institution('I1','Example Research Foundation','https://ror.org/012345678')])
        appointment = dict(institution_id='I1',organization='Example University',owner_asserted=True,
                           organization_match_basis='orcid_ror',put_code=1,start={'year':{'value':'2020'}},
                           end={'year':{'value':'2023'}})
        raw = dict(raw='Science Department, Example University',linked_ids=[])
        self.assertIsNone(decide(raw,self.context,[],catalog)['proposal'])
        self.assertEqual(decide(raw,self.context,[appointment],catalog)['reason'],'raw_name_and_dated_public_orcid')
        self.assertIsNone(decide(raw,self.context,[dict(appointment,end=None)],catalog)['proposal'])
        self.assertIsNone(decide(raw,self.context,[dict(appointment,owner_asserted=False)],catalog)['proposal'])

    def test_scaled_archive_preserves_multiple_raw_offsets_and_missing_positions(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            with sqlite3.connect(root/BUNDLE) as db:
                db.execute('CREATE TABLE work_decisions(work_num INTEGER,source_updated_at TEXT,authorships INTEGER,affiliations TEXT)')
                db.execute('INSERT INTO work_decisions VALUES (1,?,3,?)',(
                    '2026-09-01T00:00:00.000000Z','0|0,2|1|L|I11|;2|0||C||I12,I13',
                ))
            positions = lookup(root,'https://openalex.org/W1')['positions']
            self.assertEqual(len(positions),3)
            self.assertEqual(positions[0]['claims'][0]['raw_offsets'],[0,2])
            self.assertEqual(positions[0]['claims'][0]['linked_offsets'],[1])
            self.assertEqual(positions[0]['claims'][0]['candidates'],['I11'])
            self.assertEqual(positions[1]['claims'][0]['reason'],'missing_raw_affiliation')
            self.assertIsNone(positions[2]['claims'][0]['proposal'])
            self.assertEqual(positions[2]['claims'][0]['candidates'],['I12','I13'])

    def test_partial_date_bounds_preserve_uncertainty(self):
        starts = {'year':{'value':'2022'}}
        ends = {'year':{'value':'2023'}}
        self.assertEqual(temporal_status('2022-03-01',starts,ends),'uncertain')
        self.assertEqual(temporal_status('2021-12-01',starts,ends),'outside')


if __name__=='__main__':
    unittest.main()
