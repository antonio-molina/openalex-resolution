import unittest

from pilot.provisional_resolution import choose_version, key, resolve, singleton

ACCOUNT = '0000-0002-6302-3256'


def byline(w, name='Ana Maria Silva', account=ACCOUNT, **fields):
    return dict(dict(work_id=f'https://openalex.org/W{w}', author_offset=0,
                     source_updated_at='2026-10-01T10:00:00.000000Z',
                     raw_name=name, raw_orcid=account, affiliations=[], doi=f'10.1234/{w}'), **fields)


class ProvisionalResolutionTest(unittest.TestCase):
    def test_journal_beats_newer_repository_and_latest_journal_wins(self):
        versions = [dict(source_updated_at=f'2026-10-0{i}T00:00:00Z', source_type=t)
                    for i,t in enumerate(('journal','journal','repository'),1)]
        self.assertEqual(choose_version(versions),versions[1])
        self.assertEqual(choose_version(versions[1:]),versions[1])
        self.assertEqual(choose_version(versions[2:]),versions[2])
        self.assertIsNone(choose_version([versions[1],dict(versions[1],source_type='repository')]))

    def test_retraction_and_old_unassigned_hold_do_not_block_orcid_match(self):
        row=byline(1,name='Ana M Silva',sensitive=True,historical_sensitive=True,version_guard=True,profile_state='held')
        decisions,_,_=resolve([row],{'existing':[byline(2)]},catalog_complete=True)
        self.assertEqual(decisions[0]['profile_ref'],'existing')
        self.assertFalse(decisions[0]['hold'])
        self.assertTrue(decisions[0]['previous_hold'])
        self.assertEqual(decisions[0]['reason'],'same_orcid_compatible_name')

    def test_unassigned_hold_becomes_singleton_with_no_evidence(self):
        row=byline(1,account=None,profile_state='held')
        decisions,_,_=resolve([row],{},catalog_complete=True)
        self.assertEqual(decisions[0]['profile_ref'],singleton(row))
        self.assertFalse(decisions[0]['hold'])
        self.assertFalse(decisions[0]['automatic_anchor_eligible'])

    def test_provisional_group_splits_on_new_conflict_and_replay_stabilizes(self):
        a,b=byline(1),byline(2,name='Ana M Silva')
        initial,_,state=resolve([b,a],{},catalog_complete=True)
        self.assertEqual(len({d['profile_ref'] for d in initial}),1)
        b['raw_name']='Robert James Smith'
        updated,lineage,state=resolve([a,b],{},catalog_complete=True,previous=state)
        self.assertEqual([d['profile_ref'] for d in updated],[singleton(a),singleton(b)])
        self.assertEqual(lineage[0]['operation'],'split')
        self.assertEqual(lineage[0]['previous_ref'],singleton(a))
        self.assertEqual(resolve([b,a],{},catalog_complete=True,previous=state),(updated,[],state))

    def test_same_account_conflict_cannot_attach_to_existing(self):
        rows=[byline(1),byline(2,name='Robert James Smith')]
        results,_,_=resolve(rows,{'existing':[byline(3)]},catalog_complete=True)
        self.assertTrue(all(r['profile_state']=='provisional' for r in results))
        self.assertTrue(all(r['reason']=='reported_orcid_requires_reconciliation' for r in results))

    def test_same_work_does_not_collapse_multiple_positions(self):
        first,second=byline(1),byline(1,author_offset=1)
        results,_,_=resolve([first,second],{},catalog_complete=True)
        self.assertEqual(len({r['profile_ref'] for r in results}),2)

    def test_trusted_identity_hold_on_existing_profile_still_blocks(self):
        row=byline(1,profile_state='held')
        results,_,_=resolve([row],{'existing':[byline(2,identity_hold=True)]},catalog_complete=True)
        self.assertEqual(results[0]['occurrence'],list(key(row)))
        self.assertEqual(results[0]['profile_state'],'provisional')
        self.assertFalse(results[0]['hold'])

    def test_cross_seed_rule_builds_a_provisional_group_with_distinctive_team(self):
        evidence=dict(account=None,topic='topic',topic_name='Specific research topic',publication_year=2026,
                      affiliations=['Department of Marine Ecology North University'],
                      trusted_distinctive_collaborators=['person:one','person:two'])
        results,_,_=resolve([byline(1,seed='A1',**evidence),byline(2,seed='A2',**evidence)],{},catalog_complete=True)
        self.assertEqual(len({r['profile_ref'] for r in results}),1)
        self.assertTrue(all(r['evidence']['reason']=='name_affiliation_topic_distinctive_team' for r in results))

    def test_cross_seed_rule_does_not_change_trusted_profile_assignments(self):
        evidence=dict(account=None,topic='topic',topic_name='Specific research topic',publication_year=2026,
                      affiliations=['Department of Marine Ecology North University'],
                      trusted_distinctive_collaborators=['person:one','person:two'])
        results,_,_=resolve([byline(1,seed='A1',**evidence)],{'existing':[byline(2,seed='A2',**evidence)]},catalog_complete=True)
        self.assertEqual(results[0]['profile_state'],'provisional')
