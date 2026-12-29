"""Synthetic public fixtures. No account, private sample or cloud connection required."""
import unittest

from pilot.budget import CUMULATIVE_LIMIT_USD
from pilot.evidence import check_blocks, key, orcid
from pilot.extract import budget, statement, SQL
from pilot.panel import render
from pilot.resolve import process, compare_snapshot
from pilot.rules import LEGACY_VERSION, affiliations, complete_link, resolve_block


def occurrence(n, **changes):
    data = dict(id=f'work-{n}',ts='2026-03-01',doi=f'doi-{n}',k=0,n=2,block='sample person',
                raw_name='Sample Person',raw_orcid='0000-0002-1825-0097',account_names=1,
                repeated_account=False,flag=False,kind='article',seed=f'seed-{n}',
                version_flags=[],changes=[],earlier=None,stratum='small',topic='field-1',frequency=2,
                catalog=[dict(id='inst-1',label='Test University',ror='test-ror')],
                raw_affiliations=['Faculty, Test University, City'],collaborators=[])
    return dict(data,**changes)


class PilotTests(unittest.TestCase):
    def test_account(self):
        self.assertEqual(orcid(' https://orcid.org/0000-0002-1825-0097 '),'0000000218250097')
        self.assertEqual(orcid('000000000000001x'),'000000000000001X')
        for s in [None,'','0000-0002-1825-0098','bad']:
            self.assertIsNone(orcid(s))

    def test_blocks(self):
        a,b = occurrence(1),occurrence(2)
        count = {'sample person':2}
        check_blocks([a,b],count)
        for group in [[a],[a,a],[a,dict(a,ts='2026-04-01')]]:
            with self.assertRaises(ValueError):
                check_blocks(group,count)

    def test_institution(self):
        x = occurrence(1)
        self.assertEqual(affiliations(x)[0]['corroborated'],'test-ror')
        x['catalog'].append(dict(x['catalog'][0],id='inst-2'))
        self.assertIsNone(affiliations(x)[0]['corroborated'])
        self.assertEqual(affiliations(occurrence(1,raw_affiliations=[])),[])

    def test_contradictions_and_guards(self):
        for other in [occurrence(1,k=1),occurrence(2,flag=True),occurrence(2,kind='retraction'),
                      occurrence(2,version_flags=['affiliation_review']),occurrence(2,account_names=2),
                      occurrence(2,repeated_account=True),occurrence(2,raw_orcid='000000000000001X'),
                      occurrence(2,doi='doi-1'),occurrence(2,raw_orcid=None)]:
            _,_,m=resolve_block([occurrence(1),other])
            self.assertEqual(len(set(m.values())),2)

    def test_same_valid_orcid_and_full_name_are_sufficient(self):
        rows = [occurrence(1, raw_affiliations=[], catalog=[], topic='a'),
                occurrence(2, raw_orcid='https://orcid.org/0000-0002-1825-0097',
                           raw_affiliations=[], catalog=[], topic='b')]
        _, pairs, membership = resolve_block(rows)
        edge = next(iter(pairs.values()))
        self.assertEqual(edge['reason'], 'account_full_name')
        self.assertTrue(edge['compatible'])
        self.assertEqual(len(set(membership.values())), 1)
        self.assertEqual(len(set(resolve_block(rows, version=LEGACY_VERSION)[2].values())), 2)
        self.assertEqual(len(set(resolve_block(rows, mask=True)[2].values())), 2)

    def test_same_orcid_with_short_name_or_invalid_checksum_stays_separate(self):
        for changes in (dict(block='s person'), dict(raw_orcid='0000-0002-1825-0098')):
            rows = [occurrence(i, raw_affiliations=[], catalog=[], **changes) for i in (1, 2)]
            self.assertEqual(len(set(resolve_block(rows)[2].values())), 2)
        with self.assertRaises(ValueError):
            resolve_block([occurrence(1),occurrence(2,block='other person')])

    def test_nontransitive(self):
        edges={(1,2):True,(2,3):True,(1,3):False}
        pairs={p:dict(compatible=v,same_account=False,shared_team=[]) for p,v in edges.items()}
        result=complete_link([1,2,3],pairs)
        self.assertNotEqual(result[1],result[3])
        self.assertEqual(len(set(result.values())),2)

    def test_holdout_and_seed_independence(self):
        rows=[occurrence(1),occurrence(2)]
        _,_,full=resolve_block(rows)
        self.assertEqual(len(set(full.values())),1)
        self.assertEqual(len(set(resolve_block(rows,True)[2].values())),2)
        self.assertEqual(full,resolve_block([dict(x,seed=None) for x in reversed(rows)])[2])
        self.assertEqual(process(rows),process(list(reversed(rows))))

    def test_new_work_then_revision(self):
        a,b,c = [occurrence(i) for i in range(3)]
        first=process([a,b])
        updated=process([dict(x,frequency=3) for x in (a,b,c)])
        self.assertEqual(updated['report']['grouped'],3)
        diff=compare_snapshot(first['assignments'],updated['assignments'])
        self.assertEqual(diff['added'],[key(c)])
        self.assertEqual(len(diff['regrouped']),2)
        revision=dict(c,ts='2026-04-01',earlier=c['ts'],version_flags=['byline_review'])
        refreshed=process([dict(x,frequency=3) for x in (a,b,revision)])
        self.assertEqual(refreshed['report']['grouped'],2)
        diff=compare_snapshot(updated['assignments'],refreshed['assignments'])
        self.assertEqual(diff['retired'],[key(c)])
        self.assertEqual(diff['added'],[key(revision)])

    def test_large_teams_and_accounts(self):
        team=[dict(block='one colleague',frequency=4),dict(block='two colleague',frequency=7)]
        a=occurrence(1,collaborators=team)
        b=occurrence(2,collaborators=team,raw_orcid='000000000000001X')
        _,pairs,_=resolve_block([a,b])
        self.assertEqual(next(iter(pairs.values()))['reason'],'multiple_account_review')
        self.assertEqual(len(set(resolve_block([a,dict(b,n=31,raw_orcid=None)])[2].values())),2)

    def test_panel_and_limits(self):
        panel=render([dict(block="test o'example",stratum='small')])
        self.assertNotIn("o'example",panel)
        self.assertFalse(budget(101*2**30,0,23.38)[1])
        self.assertFalse(budget(10**8,15,23.38)[1])
        self.assertEqual(CUMULATIVE_LIMIT_USD,300)
        self.assertTrue(budget(10**8,2,94)[1])
        self.assertFalse(budget(10**8,2,CUMULATIVE_LIMIT_USD-6)[1])
        self.assertTrue(budget(10**8,0,23.38)[1])
        for path in SQL.glob('*.sql'):
            statement(path)
