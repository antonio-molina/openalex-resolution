"""Check draft witnesses with previously verified controls and public ORCID claims."""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from hashlib import sha256
import os
from threading import Lock
from urllib.parse import urlencode

from . import orcid_misalignment_evidence as registry
from .compatible_names import compare
from .evidence import orcid
from .likely_match_extract import ROOT
from .newest_profile_truth import distinct_positions, project_person
from .profile_equilibrium import ROOT as REVIEW
from .publish_2026 import read
from .representative_history_truth import pmc_group
from .scope_reconciliation import save


class FrozenService(registry.Service):
    def __init__(self,name,pace):
        super().__init__(name,pace)
        self.urls=defaultdict(Lock)

    def fetch(self,url,project):
        with self.urls[url]:
            path=self.cache/(sha256(url.encode()).hexdigest()+'.json')
            return read(path) if path.exists() else super().fetch(url,project)


def pair_key(row):
    t=datetime.fromisoformat(row['ts'].replace('Z','+00:00')).isoformat()
    return int(row['w']),int(row['k']),t


def saved_key(row):
    return int(row[0]),int(row[1]),datetime.fromisoformat(row[2].replace('Z','+00:00')).isoformat()


def owner_claims(body,account):
    accepted=set()
    for group in body.get('group',[]):
        for item in group.get('work-summary',[]):
            source=item.get('source') or {}
            provider=(source.get('assertion-origin-orcid') or source.get('source-orcid') or {}).get('path')
            if orcid(provider)!=account:
                continue
            for external in (item.get('external-ids') or {}).get('external-id',[]):
                if external.get('external-id-type')=='doi' and external.get('external-id-relationship')=='self':
                    value=registry.clean_doi(external.get('external-id-value'))
                    if value:
                        accepted.add(value)
    return sorted(accepted)


def check_external(service, public, a,b):
    d1,d2=[registry.clean_doi(x['doi']) for x in (a,b)]
    if not d1 or not d2 or d1==d2:
        return dict(verdict='unverified',reason='two_distinct_public_dois_unavailable')
    aligned=[distinct_positions(public,a,d1),distinct_positions(public,b,d2)]
    authenticated=[{r['account'] for r in rows if r['authenticated'] and r['account']} for rows in aligned]
    sources=sorted({r['source'] for rows in aligned for r in rows})
    if len(authenticated[0])==len(authenticated[1])==1:
        if authenticated[0]==authenticated[1]:
            return dict(verdict='verified_match',reason='same_authenticated_orcid_at_distinct_deposit_author_positions',sources=sources)
        accounts=authenticated[0]|authenticated[1]
        for entry in public[d1]+public[d2]:
            if accounts<={x['account'] for x in entry['authors'] if x['authenticated']}:
                return dict(verdict='verified_mismatch',reason='two_verified_accounts_coauthor_the_same_paper_as_distinct_positions',
                            sources=sources+[entry['source']])
    contacts=[{c for r in rows for c in r.get('unique_contacts',[])} for rows in aligned]
    observed={r['account'] for rows in aligned for r in rows if r['account']}
    if contacts[0]&contacts[1] and len(observed)<=1:
        return dict(verdict='verified_match',reason='same_unique_public_author_contact_on_distinct_papers',sources=sources)
    query=' AND '.join(f'doi-self:"{d}"' for d in sorted((d1,d2)))
    url='https://pub.orcid.org/v3.0/expanded-search/?'+urlencode(dict(q=query,rows=8))
    search=service.fetch(url,registry.expanded_owners)
    possible={x for x in (orcid(a.get('account')),orcid(b.get('account'))) if x}|set(search.get('data') or ())
    possible.update(x['account'] for rows in aligned for x in rows if x['account'])
    for account in sorted(possible)[:8]:
        path='-'.join(account[i:i+4] for i in range(0,16,4))
        base='https://pub.orcid.org/v3.0/'+path
        person=service.fetch(base+'/person',project_person)
        names=person.get('data') or []
        if not all(any(compare(r['raw_name'],alias)[0]=='compatible' for alias in names) for r in (a,b)):
            continue
        works=service.fetch(base+'/works',lambda body:owner_claims(body,account))
        sources.append(works['url'])
        if {d1,d2}<=set(works.get('data') or []):
            return dict(verdict='verified_match',reason='compatible_public_orcid_owner_claimed_both_distinct_dois',
                        sources=[person['url'],works['url']])
    return dict(verdict='unverified',reason='public_owner_evidence_did_not_establish_outcome',
                sources=[url,*sources])


def main():
    os.umask(0o077)
    registry.ROOT=ROOT
    saved=read(REVIEW/'quality-audit/decisions.json')
    exact={frozenset((saved_key(r['left']),saved_key(r['right']))):r for r in saved}
    index={r['id']:r for r in read(ROOT/'independent-control-inputs.json')}
    control_truth={r['id']:exact[frozenset((saved_key(r['left']),saved_key(r['right'])))] for r in index.values()}
    decisions=read(ROOT/'decisions.json')
    draft=read(ROOT/'assignment-overlay.json')
    moved={d['case']:d for d in draft if d['old_ref']!=d['new_ref']}
    applied={(d['case'],d['old_ref'],d['new_ref']) for d in draft if d['old_ref']!=d['new_ref']}
    proposals=[d for d in decisions if d['stratum']!='masked_control' and
               d['outcome']=='proposed' and d['id'] in moved]
    primary=[(d['id'],d['focal'],d['winner']['evidence']['witness']) for d in proposals]
    extras=[(d['id']+'#'+r['ref'],r['witness'],d['winner']['evidence']['witness'])
            for d in proposals for r in d['extras'] if (d['id'],r['ref'],d['winner']['ref']) in applied]
    extra_sample=sorted(extras,key=lambda r:sha256(r[0].encode()).digest())[:40]
    inputs=primary+extra_sample
    dois=sorted({registry.clean_doi(row['doi']) for _,a,b in inputs for row in (a,b)}-{None})
    public=defaultdict(list)
    crossref=FrozenService('crossref',1.1)
    for batch in registry.batches(dois,20):
        url='https://api.crossref.org/works?'+urlencode({'filter':','.join('doi:'+d for d in batch),
            'rows':len(batch),'select':'DOI,author'})
        response=crossref.fetch(url,registry.crossref_items)
        for doi,item in (response.get('data') or {}).items():
            public[doi].append(dict(source=item['source'],authors=[dict(first=r['name'],last=None,
                account=r['account'],authenticated=r['authenticated']) for r in item['authors']]))
    for batch in registry.batches(dois,18):
        artifacts=ROOT/'public-cache'/'pubmed'
        artifacts.mkdir(exist_ok=True)
        path=artifacts/(sha256('\n'.join(batch).encode()).hexdigest()+'.json')
        response=read(path) if path.exists() else pmc_group(batch)
        save(path,response)
        for doi,item in response['found'].items():
            public[doi].append(item)
    service=FrozenService('orcid',.24)

    def verify(case):
        cid,a,b=case
        prior=exact.get(frozenset((pair_key(a),pair_key(b))))
        evidence=dict(verdict=prior['verdict'],reason='existing_independent_position_pair',
                      sources=[prior['source']]) if prior else check_external(service,public,a,b)
        return cid,evidence

    with ThreadPoolExecutor(max_workers=5) as pool:
        verdicts=dict(pool.map(verify,inputs))
    controls={}
    for d in decisions:
        if d['stratum']!='masked_control':
            continue
        known=control_truth[d['id']]
        winner=d.get('winner')
        right=known['final_refs'][1]
        selected=bool(winner and d['outcome']=='proposed' and winner['ref']==right)
        shortlisted=any(option['ref']==right for option in d['options'])
        controls[d['id']]=dict(expected=known['verdict'],target_shortlisted=shortlisted,
            target_selected=selected,reported_outcome=d['outcome'])
    outcomes=Counter(r['verdict'] for r in verdicts.values())
    n=len(verdicts)
    correct=outcomes['verified_match']
    wrong=outcomes['verified_mismatch']
    save(ROOT/'independent-truth.json',dict(proposals=verdicts,controls=controls))
    summary=dict(accepted_primary_moves=len(primary),applied_rival_links=len(extras),
        audited_rival_links=len(extra_sample),audited_links=n,verified_matches=correct,verified_mismatches=wrong,
        unverified=n-correct-wrong,precision_verified_subset=(correct/(correct+wrong) if correct+wrong else None),
        precision_identification_bounds=([correct/n,(n-wrong)/n] if n else None),
        positive_controls=sum(v['expected']=='verified_match' for v in controls.values()),
        positive_control_targets_selected=sum(v['expected']=='verified_match' and v['target_selected'] for v in controls.values()),
        negative_controls=sum(v['expected']=='verified_mismatch' for v in controls.values()),
        negative_control_targets_selected=sum(v['expected']=='verified_mismatch' and v['target_selected'] for v in controls.values()),
        public_metadata_fee_usd=0,ai_calls=0)
    save(ROOT/'validation-summary.json',summary)
    print(summary,flush=True)


if __name__=='__main__':
    main()
