"""Replay frozen pilot blocks with the corpus scoring function using Node.js."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
import subprocess

from .account_index import ROOT as PILOT
from .account_index_scale import ROOT, SQL
from .account_index_score import read_profiles
from .compatible_names import tokens
from .extract import check
from .orcid_misalignment_evidence import clean_doi
from .provisional_seed_scale_udf import name_source
from .publish_2026 import read
from .scope_reconciliation import save


def main():
    profiles=read_profiles()
    index=defaultdict(list)
    for p in profiles.values():
        for entry in p['index_entries']:
            members=[]
            for r in p['members']:
                title=tokens(r['title'])
                members.append(dict(w=r['w'],k=int(r['k']),ts=r['ts'],account=r['account'],name=r['raw_name'],
                                    doi=clean_doi(r['doi']),published=r['published'],
                                    title_key=sha256(' '.join(title).encode()).hexdigest() if len(title)>=5 else None))
            index[entry['account']].append(dict(ref=p['ref'],state=p['state'],n=p['size'],postings=int(entry['positions']),
                members=members,repeated=any(r['repeated'] is True or r['repeated']=='true' for r in p['members']),
                protected=p['held'] or p['state']=='grouped_on_hold' or int(entry['guarded'])>0 or any(r['explicit_hold'] is True or r['explicit_hold']=='true' for r in p['members'])))
    payloads=[]
    gates={}
    previous=read(PILOT/'decisions.json')
    for d in previous:
        a=d['account']
        p=index[a]
        if int(d['refs'])>128 or int(d['positions'])>1024:
            gates[a]='account_index_bound'
        elif len(p)!=int(d['refs']):
            gates[a]='pilot_projection_incomplete'
        elif any(x['protected'] for x in p):
            gates[a]='protected_profile'
        elif any(x['n']>128 or x['n']!=len(x['members']) for x in p):
            gates[a]='incomplete_profile_history'
        elif any({r['account'] for r in x['members'] if r['account']}!={a} for x in p):
            gates[a]='conflicting_profile_accounts'
        else:
            payloads.append(dict(account=a,refs=int(d['refs']),postings=int(d['positions']),profiles=p))
    body=name_source()+'\n'+(SQL/'cluster.js').read_text()
    script="const fs = require('fs');const score = (payload) => {\n"+body+"\n};\n"
    script+="console.log(JSON.stringify(JSON.parse(fs.readFileSync(0,'utf8')).map(p=>JSON.parse(score(JSON.stringify(p))))));"
    result=subprocess.run(['node','-e',script],input=json.dumps(payloads),capture_output=True,check=True,text=True)
    by_account={p['account']:r for p,r in zip(payloads,json.loads(result.stdout))}
    counts=Counter()
    changes=[]
    for d in previous:
        old={(r['source'],r['target']) for r in d['routes']}
        new={(r['source'],c['target']) for c in by_account.get(d['account'],{}).get('clusters',[])
             for r in c['routes'] if r['source'] in d['component']}
        label='same_focal_routes' if new==old else 'changed_focal_routes'
        counts[label]+=1
        if new!=old:
            changes.append(dict(case_id=d['case_id'],prior=sorted(old),current=sorted(new)))
    check(sum(counts.values())==len(previous),'Pilot parity counts incomplete')
    save(ROOT/'pilot-parity.json',dict(cases=len(previous),compared=dict(counts),changed=changes,local_gates=dict(Counter(gates.values()))))
    print(counts)


if __name__=='__main__':
    main()
