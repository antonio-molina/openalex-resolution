"""Public verification of the fresh established-first proposals."""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import os
from urllib.parse import quote, urlencode

from . import orcid_misalignment_evidence as registry
from .compatible_names import compare
from .established_retrieval_large import ROOT
from .established_retrieval_public_jats import collect as collect_jats
from .established_retrieval_publishers import (
    CROSSREF, MATCH, MISMATCH, SUPPORTED, UNVERIFIED, aligned, compare_public,
    crossref_message, pubmed_xml,
)
from .established_retrieval_truth import inputs, position
from .evidence import orcid
from .likely_match_truth import FrozenService, owner_claims, pair_key, saved_key
from .newest_profile_truth import project_person
from .profile_equilibrium import ROOT as REVIEW
from .publish_2026 import read
from .representative_history_truth import pmc_group
from .scope_reconciliation import save

ADDED = 'newly_established'
CONTROL = 'unchanged_already_established'


def panel(cases):
    control_strata=defaultdict(list)
    for c in cases:
        if c['result']==CONTROL:
            control_strata[c['period'],c['account_stratum']].append(c)
    controls=[case for group in control_strata.values() for case in sorted(group,key=lambda c:c['sample_rank'])[:8]]
    additions=[c for c in cases if c['result']==ADDED]
    return sorted(additions+controls,key=lambda c:(c['account'] is not None,c['result']!=ADDED,c['sample_rank']))


def witness_rows(c,evidence):
    keys = [c['control_witness']] if c['result']==CONTROL else c['best']['witnesses']
    return [evidence[position(w)] for w in keys if w and position(w) in evidence]


def collect(dois, *, root=ROOT, with_titles=False):
    registry.ROOT=root
    service=FrozenService('crossref',.30)

    def crossref(group):
        url=CROSSREF.rstrip('/')+'?'+urlencode(dict(filter=','.join('doi:'+d for d in group),
                    rows=len(group),select='DOI,author,title' if with_titles else 'DOI,author'))
        packet=service.fetch(url,lambda body: {registry.clean_doi(r.get('DOI')):crossref_message({'message':r})
                                            for r in body.get('message',{}).get('items',[])})
        return packet.get('data') or {}

    def direct(doi):
        result=service.fetch(CROSSREF+quote(doi,safe='/'),crossref_message)
        return doi,result.get('data') if (result.get('data') or {}).get('doi')==doi else None

    def medline(group):
        path=root/'public-cache'/'pubmed'/(sha256('\n'.join(group).encode()).hexdigest()+'.json')
        if path.exists() and (found:=read(path))['status']=='ok':
            return found
        found=pmc_group(group)
        path.parent.mkdir(parents=True,exist_ok=True)
        save(path,found)
        return found

    records=defaultdict(list)
    with ThreadPoolExecutor(max_workers=5) as pool:
        batches=[pool.submit(medline,batch) for batch in registry.batches(dois,15)]
        merged={}
        for result in pool.map(crossref,registry.batches(dois,18)):
            merged.update(result)
        for doi,result in pool.map(direct,sorted(set(dois)-merged.keys())):
            if result:
                merged[doi]=result
        for doi,result in merged.items():
            if doi in dois:
                records[doi].append(dict(source=CROSSREF+quote(doi,safe='/'),authors=result['authors'],title=result.get('title'),index='Crossref'))
        for job in batches:
            for doi,record in job.result()['found'].items():
                if record['source'].startswith('https://pubmed.ncbi.nlm.nih.gov/'):
                    records[doi].append(dict(record,index='PubMed'))
    supplement=pubmed_xml(records)
    save(root/'pubmed-xml-evidence.json',supplement)
    for doi,row in supplement['records'].items():
        records[doi].append(row)
    jats=collect_jats(root,supplement['records'])
    for doi,row in jats.items():
        if row.get('record'):
            records[doi].append(row['record'])
    summary=dict(requested_dois=len(dois),crossref_records=len(set(merged)&set(dois)),
                pubmed_records=sum(any(r['index']=='PubMed' for r in records[d]) for d in dois),
                pubmed_xml_records=len(supplement['records']),
                pubmed_central_xml_records=sum(bool(row.get('record')) for row in jats.values()))
    save(root/'publisher-evidence.json',dict(records=records,coverage=summary))
    return records,summary


def ownership(service,case,left,right,public):
    doi=registry.clean_doi(left['doi'])
    if not doi:
        return None
    left_public=aligned(left,public[doi])
    candidates=defaultdict(set)
    for row in right:
        peer_doi=registry.clean_doi(row['doi'])
        if not peer_doi or peer_doi==doi:
            continue
        right_public=aligned(row,public[peer_doi])
        for item in left_public+right_public:
            if item['account']:
                candidates[item['account']].add(peer_doi)
        for candidate in (case['account'],(case['profile'] or {}).get('account'),orcid(left['raw_orcid']),orcid(row['raw_orcid'])):
            if candidate:
                candidates[candidate].add(peer_doi)
    if not candidates:
        for row in right[:2]:
            peer_doi=registry.clean_doi(row['doi'])
            if not peer_doi or peer_doi==doi:
                continue
            query=' AND '.join(f'doi-self:"{d}"' for d in sorted((doi,peer_doi)))
            search=service.fetch('https://pub.orcid.org/v3.0/expanded-search/?'+urlencode(dict(q=query,rows=8)),
                                 registry.expanded_owners)
            for account,names in (search.get('data') or {}).items():
                if any(compare(n,left['raw_name'])[0]=='compatible' for n in names):
                    candidates[account].add(peer_doi)
    for account,peers in sorted(candidates.items(),key=lambda x:(-len(x[1]),x[0]))[:5]:
        path='-'.join(account[i:i+4] for i in range(0,16,4))
        base='https://pub.orcid.org/v3.0/'+path
        works=service.fetch(base+'/works',lambda body:owner_claims(body,account))
        claims=set(works.get('data') or ())
        if doi not in claims or not peers&claims:
            continue
        person=service.fetch(base+'/person',project_person)
        names=person.get('data') or []
        if not any(compare(left['raw_name'],alias)[0]=='compatible' for alias in names):
            continue
        for peer in right:
            peer_doi=registry.clean_doi(peer['doi'])
            if peer_doi in peers&claims and any(compare(peer['raw_name'],alias)[0]=='compatible' for alias in names):
                return dict(verdict=MATCH,reason='same_public_orcid_owner_claimed_both_distinct_dois',
                            sources=[person['url'],works['url']],witness_doi=peer_doi)
    return None


def main():
    os.umask(0o077)
    cases,evidence=inputs(ROOT)
    selected=panel(cases)
    dois=sorted({registry.clean_doi(r['doi']) for c in selected
                for r in [evidence[position(c)],*witness_rows(c,evidence)]}-{None})
    records_path=ROOT/'publisher-evidence.json'
    if records_path.exists():
        packet=read(records_path)
        public=defaultdict(list,packet['records'])
        coverage=packet['coverage']
    else:
        public,coverage=collect(dois)
    labels={frozenset((saved_key(r['left']),saved_key(r['right']))):r for r in read(REVIEW/'quality-audit/decisions.json')}
    registry.ROOT=ROOT
    service=FrozenService('orcid',.25)

    def check_case(case):
        pk=position(case)
        left=evidence[pk]
        right=witness_rows(case,evidence)
        result=compare_public(left,right,public)
        conflicts=[p for p in result['pairs'] if p['reason']=='different_published_orcids_identity_conflict_requires_confirmation']
        for peer in right:
            prior=labels.get(frozenset((pair_key(left),pair_key(peer))))
            if prior and prior['verdict'] in (MATCH,MISMATCH) and result['verdict'] not in (MATCH,MISMATCH):
                result.update(verdict=prior['verdict'],reason='existing_independent_position_pair',
                              sources=[prior['source']])
                break
        if result['verdict']!=MISMATCH and conflicts:
            result.update(verdict='conflicting_public_identifiers',reason='published_author_account_disagreement',
                          sources=sorted({s for row in conflicts for s in row['sources']}))
        elif result['verdict'] not in (MATCH,MISMATCH):
            result.update(ownership(service,case,left,right,public) or {})
        result.setdefault('sources',sorted({url for pair in result['pairs'] for url in pair['sources']}))
        return dict(key=pk,arm=case['result'],without_orcid=case['account'] is None,**result)

    with ThreadPoolExecutor(max_workers=9) as pool:
        decisions=list(pool.map(check_case,selected))
    save(ROOT/'independent-truth.json',dict(coverage=coverage,decisions=decisions))
    print(dict(verified_panel=len(selected),outcomes=dict(Counter(r['verdict'] for r in decisions)),**coverage),flush=True)


if __name__=='__main__':
    main()
