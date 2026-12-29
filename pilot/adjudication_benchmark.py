"""Paired, bounded Gemini prompt comparison using frozen independent identity labels."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
import os
from pathlib import Path

from . import adjudication_prompt
from .adjudication_context import compare_context, observed_team, aff_signatures
from .authorship_review_cases import digest, read
from .automation_vertex import INPUT_USD_PER_MILLION, OUTPUT_USD_PER_MILLION, VERSION, VertexAdjudicator
from .compatible_names import compare
from .evidence import key, norm, orcid, read_extract, require
from .missing_orcid_delta_audit import aligned_author
from .orcid_review import doi

REPORTS = Path('reports')
POSITIVES = (
    ('mark e. turiansky','10.1103/4m4m-84p3','10.1103/y43k-l6xr','publisher_context'),
    ('mary nkongho tanyitiku','10.1002/fsn3.71551','10.1016/j.foohum.2026.101235','masked_context'),
    ('dino bečić','10.3390/earth7030072','10.3390/atmos17050466','publisher_context'),
    ('eren bas','10.1038/s41598-026-58132-7','10.1038/s41598-026-45059-2','publisher_context'),
    ('zhenxu li','10.1007/s43390-025-01265-y','10.1016/j.spinee.2026.01.009','publisher_context'),
    ('jiyu li','10.3389/fendo.2026.1795181','10.3389/fendo.2026.1878697','masked_context'),
)
NEGATIVES = (
    ('10.1016/j.difgeo.2026.102388',('10.1186/s12876-026-04831-4',),'publisher_context'),
    ('10.3389/fnins.2025.1745820',('10.3389/fmolb.2026.1846718','10.3389/fimmu.2026.1805604'),'masked_context'),
    ('10.3389/frobt.2026.1781874',('10.3389/fphar.2026.1877992',),'publisher_context'),
)
SOURCES = (
    'pilot-01/results/20context.json','missing-orcid-delta-03/pair-reviews.json',
    'missing-orcid-delta-03/negative-controls.json','missing-orcid-validation-02/labels.json',
    'missing-orcid-validation-evidence/hand-labels.json',
    'missing-orcid-validation-evidence/crossref-validation-check.json',
    'missing-orcid-delta-evidence/crossref.json','missing-orcid-delta-evidence/orcid.json',
    'identity-collision-evidence/jing-zhang-articles.json','identity-collision-validation-01/results.json',
)


def write(path, data):
    text = json.dumps(data,ensure_ascii=False,indent=2)+'\n'
    if path.exists():
        require(path.read_text()==text, f'Frozen benchmark artifact changed: {path.name}')
    else:
        path.write_text(text)


def archive_inputs():
    rows = {key(r):r for r in read_extract(REPORTS/'pilot-01')}
    labels = read(REPORTS/'missing-orcid-validation-02/labels.json')
    by_doi = {doi(x['doi']):x for x in labels if x['tier']=='independent'}
    independent = read(REPORTS/'missing-orcid-validation-evidence/hand-labels.json')['negative_groups']
    negative_groups = {frozenset(x['identities']):x for x in independent}
    crossref = {**read(REPORTS/'missing-orcid-validation-evidence/crossref-validation-check.json'),
                **read(REPORTS/'missing-orcid-delta-evidence/crossref.json')}
    owners = read(REPORTS/'missing-orcid-delta-evidence/orcid.json')
    return rows,by_doi,negative_groups,crossref,owners


def aligned_deposit(row,crossref):
    authors = crossref.get(doi(row['doi']),{}).get('authors',[])
    return aligned_author(authors,row,'given','family') if authors else None


def account_of(row, crossref):
    deposit = aligned_deposit(row,crossref) or {}
    return orcid(row['raw_orcid']) or orcid(deposit.get('orcid'))


def public_signals(target,peers,crossref,owners):
    accounts = {a for p in peers if (a := account_of(p,crossref))}
    if len(accounts)!=1:
        return 'unavailable','unavailable'
    account, = accounts
    deposit = aligned_deposit(target,crossref)
    position = 'unavailable' if deposit is None else 'unconfirmed'
    if deposit and orcid(deposit.get('orcid'))==account:
        position = 'authenticated_position' if deposit.get('authenticated') else 'reported_position'
    works = owners.get(account,{}).get('works')
    claim = 'unavailable' if works is None else 'absent'
    for work in works or []:
        if doi(work['doi'])==doi(target['doi']):
            if work['owner_source'] or work['owner_origin']:
                claim='owner'
                break
            claim='third_party'
    return claim,position


def feature(target,peers,mode,crossref,owners):
    left = orcid(target['raw_orcid']) if mode=='visible_accounts' else None
    right = orcid(peers[0]['raw_orcid'])
    p = dict(name=peers[0]['raw_name'],aliases=sorted({x['raw_name'] for x in peers if x['raw_name']}),
             orcid=right,works=[dict(work_id=x['id'],date=x.get('pub')) for x in peers],affiliations=[])
    case = dict(paper=dict(work_id=target['id'],date=target.get('pub'),doi=target['doi'],venue=target.get('venue')),
                raw_author=dict(name=target['raw_name'],orcid=left),raw_affiliations=target['raw_affiliations'])
    rich = compare_context(case,p,target,peers,({},{ }))
    if mode=='publisher_context':
        rich['public_work_claim'],rich['publisher_position'] = public_signals(target,peers,crossref,owners)
    exact = norm(target['raw_name'])==norm(p['name']) and len(norm(p['name']).split())>=2
    matching = {compare(target['raw_name'],name)[0] for name in {p['name'],*p['aliases']}}=={'compatible'}
    same = bool(left and right and left==right)
    tteam = observed_team(target)
    comparable = [tteam & team for x in peers if tteam is not None and (team:=observed_team(x)) is not None]
    aff = aff_signatures(target['raw_affiliations'])
    return dict(candidate_ref=digest([list(key(x)) for x in peers]),exact_full_name=exact,compatible_full_name=matching,
                same_valid_raw_account=same,raw_affiliation_match=any(aff & aff_signatures(x['raw_affiliations']) for x in peers),
                catalog_affiliation_match=False,comparable_peer_bylines=len(peers),
                shared_rare_collaborators=max(map(len,comparable)) if comparable else None,rich_context=rich)


def public_row(article, pos, *, account=None, evaluate_literal_team=False):
    a=article['authors'][pos-1]
    name=f"{a['first']} {a['last']}"
    return dict(id=article['doi'],ts='public-publisher-archive',k=pos-1,raw_name=name,raw_orcid=account,
                doi=article['doi'],pub=article['date'],venue=article['journal'],topic=None,
                n=len(article['authors']) if evaluate_literal_team else 1000,
                raw_affiliations=a['affiliations'],
                collaborators=[dict(block=norm(f"{c['first']} {c['last']}"),frequency=1)
                               for c in article['authors'] if norm(f"{c['first']} {c['last']}")!=norm(name)]
                if evaluate_literal_team else [])


def benchmark_case(cid, target, choices, expected, family, mode, evidence, crossref, owners, *, note=None):
    require(all(doi(target['doi'])!=doi(peer['doi']) for peers in choices for peer in peers)
            and all(choices), 'Target paper leaked into candidate history')
    # Fixed, blinded candidate ordering. The truth is kept outside the request payload.
    ordered = sorted(enumerate(choices),key=lambda p:digest([cid,p[0]]))
    features = [feature(target,peers,mode,crossref,owners) for _,peers in ordered]
    for x in features:
        x['case_context'] = dict(search_complete=True,shortlist_truncated=False,
            has_usable_raw_orcid=mode=='visible_accounts' and bool(orcid(target['raw_orcid'])),
            has_raw_affiliation=bool(target['raw_affiliations']),
            candidate_count=len(features),eligible_candidate_count=len(features))
    gold = next((i for i,(orig,_) in enumerate(ordered) if orig==expected),None)
    return dict(case_id=cid,family=family,mode=mode,target=list(key(target)),doi=target['doi'],
                      target_had_raw_orcid=bool(orcid(target['raw_orcid'])),gold_candidate=gold,
                      candidates=[[list(key(x)) for x in peers] for _,peers in ordered],
                      evidence=evidence,note=note,features=features)

def build_cases():
    rows,labels,declared_negatives,crossref,owners=archive_inputs()
    labels_by_id = {tuple(x['occurrence']):x for x in labels.values()}
    cases=[]
    def add(target, choices, expected, family, mode, evidence, *, note=None):
        cases.append(benchmark_case(f'B{len(cases)+1:02}', target, choices, expected, family, mode,
                                    evidence, crossref, owners, note=note))

    delta=read(REPORTS/'missing-orcid-delta-03/pair-reviews.json')
    for family,target_doi,peer_doi,mode in POSITIVES:
        edge,=[x for x in delta if x['verdict']=='verified_match' and x['name']==family
               and set(x['doi_pair'])=={target_doi,peer_doi}]
        target=rows[tuple(edge['pair'][edge['doi_pair'].index(target_doi)])]
        peer=rows[tuple(edge['pair'][edge['doi_pair'].index(peer_doi)])]
        verified_peers={key(peer):peer}
        for e in delta:
            if e['verdict']=='verified_match' and e['name']==family and target_doi in e['doi_pair']:
                for occurrence in map(tuple,e['pair']):
                    if occurrence!=key(target):
                        verified_peers[occurrence]=rows[occurrence]
        choices=[list(verified_peers.values())[:3]]
        if family=='jiyu li':
            other=labels['10.3389/fpsyg.2026.1938434']
            require(frozenset((labels_by_id[key(target)]['identity'],other['identity'])) in declared_negatives,
                    'Unverified same-name distractor')
            choices.append([rows[tuple(other['occurrence'])]])
        add(target,choices,0,family,mode,dict(basis=edge['basis'],sources=edge['sources']))

    for left,right,mode in NEGATIVES:
        a=labels[left]
        bs=[labels[identifier] for identifier in right]
        negative=[declared_negatives[frozenset((a['identity'],b['identity']))] for b in bs]
        add(rows[tuple(a['occurrence'])],[[rows[tuple(b['occurrence'])]] for b in bs],None,a['block'],mode,
            dict(basis=[x['reason'] for x in negative],sources=sorted({u for x in negative for u in x['sources']})))

    controls=read(REPORTS/'missing-orcid-delta-03/negative-controls.json')
    hao,=[entry for entry in controls if entry['id']=='same-employer-exact-homonym'
          and entry['expected']=='distinct_people']
    def archived_control(value):
        return dict(id=value['doi'],ts='public-paper-control',k=value['occurrence'][2],doi=value['doi'],
                    raw_name=value['name'],raw_orcid=None,n=1000,pub=None,venue=None,topic=None,collaborators=[],
                    raw_affiliations=[' '.join(parts) for parts in value['affiliations']])
    left,right=map(archived_control,hao['inputs'])
    add(left,[[right]],None,'hao chen','masked_context',dict(basis=hao['case'],sources=hao['sources']))

    indexed = {a['doi']:a for receipt in read(REPORTS/'identity-collision-evidence/jing-zhang-articles.json')
               for a in receipt['articles']}
    study=read(REPORTS/'identity-collision-validation-01/results.json')
    accounts={(r['occurrence'][0],r['occurrence'][2]+1):r['publisher_orcid'] for r in study['truth']}
    left_key=('10.3748/wjg.v28.i3.365',4)
    relevant_peers=(('10.4251/wjgo.v16.i11.4424',8),('10.4251/wjgo.v18.i1.110102',4))
    right_key=('10.1002/advs.77677',4)
    source_urls=['https://www.f6publishing.com/PublishedArticleProcessDetail/73407',
                 'https://advanced.onlinelibrary.wiley.com/doi/10.1002/advs.77677',
                 'https://www.wjgnet.com/1948-5204/full/v16/i11/4424.htm',
                 'https://bpgweb.azurewebsites.net/1948-5204/full/v18/i1/110102.htm']
    require(len({accounts[left_key],*[accounts[x] for x in relevant_peers]})==2
            and accounts[right_key]==accounts[left_key],'Publisher ORCID distinction failed')
    for target_key,mode in ((left_key,'literal_team_stress'),(right_key,'visible_accounts')):
        def r(k):
            return public_row(indexed[k[0]],k[1],account=accounts[k],evaluate_literal_team=mode=='literal_team_stress')
        add(r(target_key),[[r(k) for k in relevant_peers]],None,'jing zhang',mode,
            dict(basis='Separate positions and stable publisher accounts on two joint articles.',sources=source_urls),
            note=('Exact literal collaborator overlaps simulate the rarity-qualified features. Global rarity was unavailable.'
                  if mode=='literal_team_stress' else 'Visible independently distinct accounts ordinarily trigger a hold.'))
    require(len(cases)==12 and sum(c['gold_candidate'] is not None for c in cases)==6,'Unexpected benchmark composition')
    return cases


def score(case,verdict,ordinal):
    if verdict=='LINK':
        return 'correct_link' if case['gold_candidate']==ordinal else 'false_link'
    if verdict=='KEEP_SEPARATE':
        return 'correct_separation' if case['gold_candidate'] is None else 'false_separation'
    return 'abstained' if verdict=='INSUFFICIENT_EVIDENCE' else 'unusable'


def test(root,submit, *, cases=None, files=None, versions=(VERSION,adjudication_prompt.VERSION), prior=None):
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    if cases is None:
        cases = build_cases()
        files = {p:sha256((REPORTS/p).read_bytes()).hexdigest() for p in SOURCES}
    write(root/'frozen-benchmark.json',dict(input_sha256=files,cases=cases))
    if prior is None:
        prior=read(REPORTS/'rules-only-2014-2026-01/summary.json')['cumulative_estimated_usd']
    require(prior+0.20<=300,'Combined model budget exceeded')
    outcomes=[]
    for version in versions:
        adapter=VertexAdjudicator(root/version/'ai',send=submit,prior_usd=prior,
                                  version=version,previews=root/version/'requests')
        for case in cases:
            result=adapter(case['features'])
            receipt=adapter.directory/f"{result['request_id']}.json"
            archive=read(receipt) if receipt.exists() else {}
            raw=archive.get('raw_verdict')
            raw_ordinal=archive.get('raw_candidate')
            if result.get('verdict')=='LINK':
                index=next(i for i,x in enumerate(case['features'])
                           if x['candidate_ref']==result['suggested_profile_ref'])
            else:
                index=-1
            outcomes.append(dict(case_id=case['case_id'],version=version,gold=case['gold_candidate'],
                family=case['family'],mode=case['mode'],status=result['status'],verdict=result.get('verdict'),
                raw_verdict=raw,raw_candidate=raw_ordinal,result=score(case,result.get('verdict'),index),
                raw_result=score(case,raw,raw_ordinal),request_id=result['request_id'],
                chosen_candidate=index,reason=result.get('reason'),evidence=result.get('evidence')))
    if not submit and not any(list((root/v/'ai').glob('*.json'))
                              for v in versions):
        print('Frozen benchmark and paired anonymous requests prepared. No inference.')
        return
    write(root/'paired-results.json',outcomes)
    summary={}
    with (root/'cost-ledger.csv').open('w',newline='') as stream:
        writer=csv.writer(stream)
        writer.writerow(['prompt_version','request_id','response_id','model','region','status','input_tokens',
                         'candidate_tokens','thinking_tokens','estimated_usd'])
        for version in versions:
            rows=[r for r in outcomes if r['version']==version]
            costs=0
            receipts=list((root/version/'ai').glob('*.json'))
            usage=Counter()
            for receipt in sorted(receipts):
                item=read(receipt); u=item.get('usage',{})
                usage.update({k:u.get(k,0) for k in ('promptTokenCount','candidatesTokenCount','thoughtsTokenCount')})
                cost=(u.get('promptTokenCount',0)*INPUT_USD_PER_MILLION
                    +(u.get('candidatesTokenCount',0)+u.get('thoughtsTokenCount',0))*OUTPUT_USD_PER_MILLION)/1e6
                costs+=cost
                writer.writerow([version,receipt.stem,item.get('response_id'),item.get('model_version'),
                    item.get('region'),item['status'],u.get('promptTokenCount',0),u.get('candidatesTokenCount',0),
                    u.get('thoughtsTokenCount',0),cost])
            summary[version]=dict(cases=len(rows),provider_requests=len(receipts),tokens=dict(usage),estimated_usd=costs,
                validated=dict(Counter(r['result'] for r in rows)),
                raw=dict(Counter(r['raw_result'] for r in rows)),
                validated_negative=dict(Counter(r['result'] for r in rows if r['gold'] is None)),
                raw_negative=dict(Counter(r['raw_result'] for r in rows if r['gold'] is None)))
    cost=sum(x['estimated_usd'] for x in summary.values())
    result=dict(versions=summary,incremental_estimated_usd=cost,cumulative_estimated_usd=prior+cost,
                remaining_usd=300-prior-cost)
    write(root/'summary.json',result)
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory',type=Path)
    parser.add_argument('--submit',action='store_true')
    args=parser.parse_args()
    test(args.directory,args.submit)
