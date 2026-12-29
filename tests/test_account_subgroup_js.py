import json
from shutil import which
import subprocess
import unittest

from pilot.account_subgroups import SQL
from pilot.provisional_seed_scale_udf import name_source


ACCOUNT='0000000218255621'


def profile(n, name, state='provisional', title=None, work=None):
    row=dict(w=str(work or n),k=0,ts='2026-09-24',doi=f'10.1000/p{n}',published='2026-09-23',
             title_key=title,name=name,account=ACCOUNT)
    return dict(ref=f'R{n:04d}',state=state,n=1,repeated=False,works=1,postings=1,members=[row])


@unittest.skipUnless(which('node'),'Node.js is required for JavaScript rule parity')
class AccountSubgroupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        definitions=name_source()+'\n'+(SQL/'cluster.js').read_text()
        cls.script=("const fs=require('fs');const score=(payload)=>{\n"+definitions+
                    "\n};console.log(score(fs.readFileSync(0,'utf8')));")

    def decide(self, profiles, cohort='bridge_pilot'):
        payload=dict(profiles=profiles,account=ACCOUNT,cohort=cohort,postings=len(profiles),refs=len(profiles))
        process=subprocess.run(['node','-e',self.script],input=json.dumps(payload),
                               capture_output=True,text=True,check=True)
        return json.loads(process.stdout)

    def test_strong_subgroup_survives_an_ambiguous_initial(self):
        names=('Carlos Julio Mendez','Carlos Julio Mendez','Carlos J Mendez','Carlos Julian Mendez')
        r=self.decide([profile(i+1,name) for i,name in enumerate(names)])
        self.assertEqual('proposed',r['reason'])
        self.assertEqual(1,r['ambiguous_bridges'])
        self.assertEqual([('R0001',['R0002'])],[(g['target'],[p['source'] for p in g['routes']]) for g in r['clusters']])

    def test_can_cluster_above_previous_account_limit(self):
        r=self.decide([profile(i+1,'Carlos Julio Mendez') for i in range(256)],'account_bound')
        self.assertEqual('provisional',r['clusters'][0]['state'])
        self.assertEqual(255,len(r['clusters'][0]['routes']))

    def test_duplicate_doi_never_creates_merge_support(self):
        a=profile(1,'Carlos Julio Mendez',title='same')
        b=profile(2,'Carlos Julio Mendez',title='same')
        b['members'][0]['doi']=a['members'][0]['doi']
        r=self.decide([a,b])
        self.assertEqual('duplicate_evidence_between_fragments',r['reason'])
        self.assertFalse(r['clusters'])

    def test_duplicate_titles_do_not_override_distinct_dois(self):
        r=self.decide([profile(1,'Carlos Julio Mendez',title='same'),
                       profile(2,'Carlos Julio Mendez',title='same')])
        self.assertEqual('proposed',r['reason'])
        self.assertEqual(1,len(r['clusters'][0]['routes']))

    def test_repeated_account_on_work_defers_entire_account(self):
        r=self.decide([profile(1,'Carlos Julio Mendez',work=5),profile(2,'Carlos Julio Mendez',work=5)])
        self.assertEqual('account_repeated_on_work',r['reason'])
        self.assertFalse(r['clusters'])

    def test_distinct_components_cannot_attach_to_same_established_bridge(self):
        r=self.decide([profile(1,'Carlos Julio Mendez'),profile(2,'Carlos Julio Mendez'),
                       profile(3,'Carlos Julian Mendez'),profile(4,'Carlos J Mendez','grouped')])
        self.assertEqual(['provisional'],[g['state'] for g in r['clusters']])
        self.assertEqual(2,r['competing'])


if __name__=='__main__':
    unittest.main()
