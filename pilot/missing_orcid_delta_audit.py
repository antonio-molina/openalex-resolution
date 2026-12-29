"""Reconcile the lower-threshold proposal delta against saved public evidence."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import unicodedata

from .authorship_review_cases import ROOT, digest, doi_key, read
from .evidence import key, norm, orcid, read_extract, require
from .missing_orcid import compare
from .missing_orcid_validation import strengthen


def overlap_name(first, last, desired):
    def folded(value):
        return ''.join(c for c in unicodedata.normalize('NFKD', norm(value))
                       if c.isalnum())
    return folded(' '.join(t for t in (first,last) if t)) == folded(desired)


def aligned_author(authors, row, given, family):
    offset = int(row['k'])
    matches = [a for a in authors if overlap_name(a.get(given), a.get(family), row['raw_name'])]
    if len(matches) != 1 or len(authors) != int(row['n']) or authors[offset] is not matches[0]:
        return None
    return matches[0]


def endpoint(row, public):
    doi = doi_key(row['doi'])
    publisher = public['crossref'].get(doi,{})
    cross = aligned_author(publisher.get('authors',[]),row,'given','family')
    pmc = public['epmc'].get(doi,{})
    pm = aligned_author(pmc.get('authors',[]),row,'firstName','lastName')
    jats = public['jats'].get(doi,{})
    ja = aligned_author(jats.get('authors',[]),row,'first','last')
    accounts, verified, sources, contacts = set(),set(),[],set()
    if cross and (account := orcid(cross.get('orcid'))):
        accounts.add(account)
        sources.append(publisher['url'])
        if cross.get('authenticated'):
            verified.add(account)
    if pm and (account := orcid((pm.get('authorId') or {}).get('value'))):
        accounts.add(account)
        if pmc.get('pmid'):
            sources.append('https://pubmed.ncbi.nlm.nih.gov/'+str(pmc['pmid'])+'/')
    if ja:
        accounts.update(a for kind,value in ja['ids'] if kind=='orcid' and (a:=orcid(value)))
        # A correspondence footnote can be shared or can name other coauthors.
        # Only a single matching address unique to this focal byline is eligible.
        if len(ja['correspondence'])==1:
            token=ja['correspondence'][0]
            if sum(token in z['correspondence'] for z in jats['authors'])==1:
                contacts.add(token)
        sources.append(jats['url'])
    for account in accounts:
        works=public['orcid'].get(account,{})
        if any(w['doi']==doi and (w['owner_source'] or w['owner_origin']) for w in works.get('works',[])):
            verified.add(account)
            sources.append(works['url'])
    return dict(accounts=sorted(accounts),verified=sorted(verified),sources=sorted(set(sources)),
                contacts=sorted(contacts),crossref_aligned=bool(cross),epmc_aligned=bool(pm),jats_aligned=bool(ja))


def pair_key(a,b):
    return tuple(sorted((tuple(a),tuple(b))))


def adjudicate(left, right, prior_labels, manual):
    if manual:
        return manual['verdict'], manual['basis'], manual['sources']
    accounts_a,accounts_b=set(left['accounts']),set(right['accounts'])
    sources=sorted(set(left['sources'])|set(right['sources']))
    if (accounts_a and accounts_b and accounts_a.isdisjoint(accounts_b)) or len(accounts_a)>1 or len(accounts_b)>1:
        return 'hold','Reported account identifiers disagree. Distinct accounts do not establish distinct people.',sources
    if prior_labels:
        sources = sorted(set(sources).union(*(p['sources'] for p in prior_labels)))
        return 'verified_match','Reused independent exact-work identity labels from the preceding validation.',sources
    if set(left['verified']) & set(right['verified']):
        return 'verified_match','Aligned publisher bylines share an account supported on both exact works by authenticated deposits or owner-attributed claims.',sources
    if set(left['contacts']) & set(right['contacts']):
        return 'verified_match','The same unique author-specific correspondence address is linked to both aligned publisher bylines.',sources
    if accounts_a & accounts_b:
        return 'contextual','Aligned publisher records report the same account, without independent provenance on both works.',sources
    return 'unverified','Available sources do not establish the identity of both exact bylines.',sources


def hard_checks(controls):
    cases=[]
    for c in controls:
        a,b=c['inputs']
        base=compare(a,b,c.get('repeated_work',False))
        pair=strengthen(base,base,[a,b],a,b,{a['occurrence'][0]:False,b['occurrence'][0]:False})
        cases.append(dict(c,decision=pair['one_fewer_collaborator']))
    return cases


def audit(validation, panel, evidence):
    work_rows={key(r):r for r in read_extract(panel)}
    original_labels={tuple(r['occurrence']):r for r in read(validation/'labels.json')}
    proposals=read(validation/'proposals.json')
    baseline={tuple(r['query']):r['candidate'] for r in proposals if r['policy']=='baseline'}
    delta=[r for r in proposals if r['policy']=='one_fewer_collaborator'
           and baseline.get(tuple(r['query']))!=r['candidate']]
    old_public=read(ROOT/'reports/missing-orcid-validation-evidence/crossref-validation-check.json')
    cross=read(evidence/'crossref.json')
    public=dict(crossref={**old_public,**cross},jats=read(evidence/'jats.json'),orcid=read(evidence/'orcid.json'),
                epmc={doi_key(a['doi']):a for group in read(evidence/'europepmc.json') for a in group['items']})
    claims=read(evidence/'manual.json')
    prescored={tuple(sorted(x['dois'])):x for x in claims['pair_labels']}
    conflicts=read(validation/'unresolved-account-edges.json')
    conflict_pairs={pair_key(*r['pair']) for r in conflicts}
    affected={k for p in conflict_pairs for k in p}
    evidence_checked={}
    for r in delta:
        a,b=tuple(r['query']),tuple(r['candidate'])
        p=pair_key(a,b)
        if p in evidence_checked:
            continue
        left,right=(endpoint(work_rows[k],public) for k in p)
        manual=prescored.get(tuple(sorted((r['query_doi'],r['candidate_doi']))))
        if manual:
            require(all(work_rows[k]['block']==manual['name'] for k in p),'Manual label does not match focal byline')
        prior_labels = [original_labels[k] for k in p] if r['validation']=='verified_match' else []
        if prior_labels:
            require(all(z['tier']=='independent' for z in prior_labels)
                    and prior_labels[0]['identity']==prior_labels[1]['identity'], 'Previous label does not validate this pair')
        verdict,basis,sources=adjudicate(left, right, prior_labels, manual)
        if verdict=='verified_match' and (p in conflict_pairs or any(k in affected for k in p)):
            verdict,basis='hold','This proposal touches an independently unadjudicated account-conflict endpoint. '+basis
        elif any(k in affected for k in p) and verdict in {'contextual','unverified'}:
            verdict,basis='hold','This proposal touches an independently unadjudicated account-conflict endpoint. '+basis
        evidence_checked[p]=dict(verdict=verdict,basis=basis,sources=sources,
                                 doi_pair=[doi_key(work_rows[k]['doi']) for k in p],
                                 name=work_rows[p[0]]['block'],pair=p,
                                 crossref_aligned=[left['crossref_aligned'],right['crossref_aligned']],
                                 jats_aligned=[left['jats_aligned'],right['jats_aligned']],
                                 epmc_aligned=[left['epmc_aligned'],right['epmc_aligned']])
    outcomes=[dict(r, audit=evidence_checked[pair_key(r['query'],r['candidate'])]) for r in delta]
    hard=hard_checks(claims['hard_negatives'])
    counts=Counter(r['verdict'] for r in evidence_checked.values())
    scored=counts['verified_match']+counts['verified_mismatch']
    summary=dict(directional_proposals=len(delta),unique_pairs=len(evidence_checked),independent_scored=scored,
                 independently_scored_precision=counts['verified_match']/scored if scored else None,
                 logical_precision_bounds=[counts['verified_match']/len(evidence_checked),
                    1-counts['verified_mismatch']/len(evidence_checked)],
                 unique_pair_verdicts=dict(counts), directional_verdicts=dict(Counter(r['audit']['verdict'] for r in outcomes)),
                 negative_controls=len(hard),negative_controls_passed=sum(r['decision']['strength']>0 for r in hard),
                 original_conflict_pairs_held=len(conflict_pairs),delta_sha256=digest(delta),cloud_cost_usd=0)
    return summary, outcomes, list(evidence_checked.values()), hard


def main():
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evidence',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    require(not args.output.exists(),'Choose a fresh output directory')
    result=audit(ROOT/'reports/missing-orcid-validation-02',ROOT/'reports/pilot-01',args.evidence)
    args.output.mkdir(parents=True)
    for name,value in zip(('summary','directional-reviews','pair-reviews','negative-controls'),result,strict=True):
        (args.output/f'{name}.json').write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(result[0],indent=2))


if __name__=='__main__':
    main()
