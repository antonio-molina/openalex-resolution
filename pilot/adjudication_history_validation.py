"""Larger paired validation of candidate history depth with an external collision panel."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import os
from pathlib import Path
import re

from . import adjudication_benchmark as benchmark, adjudication_citations, adjudication_prompt
from .adjudication_context import catalog_affiliation, paper_date, aff_signatures
from .adjudication_rich_evidence import observed_affiliations, gate_can_link
from .authorship_review_cases import read, digest
from .automation_vertex import INPUT_USD_PER_MILLION, LIMIT, MODEL, OUTPUT_USD_PER_MILLION, REGION, VertexAdjudicator
from .evidence import key, norm, orcid, require
from .missing_orcid import affiliation_words, blind, compare as work_guard
from .orcid_review import doi
from .rules import RARE

REPORTS = benchmark.REPORTS
ARMS = ('baseline', 'enriched')
PRIOR = REPORTS/'adjudication-rich-evidence-01'
PLANNING_USD = 0.40


def sortable_name(value):
    return sorted(re.findall(r'[^\W_]+',norm(value)))


def formatted_date(parts):
    return '-'.join(str(p).zfill(2) for p in parts)


def article_row(d, date, journal, authors, offset, *, conditional, common_name=None):
    a = authors[offset]
    name = common_name or a['name']
    team = [dict(block=norm(c['name']),frequency=RARE) for c in authors
            if sortable_name(c['name'])!=sortable_name(name)] if conditional else []
    return dict(id=d,ts='public-journal-fixture',k=offset,raw_name=name,raw_orcid=None,doi=d,pub=date,venue=journal,
                topic=None,n=len(authors) if conditional else 1000,raw_affiliations=a['affiliations'],
                collaborators=team,version_flags=[],kind='article',flag=False)


def crossref_rows(root, selections):
    # The paper identity is checked by exact Crossref title and focal byline during collection.
    # WhoIsWho supplies the independently annotated author clusters and missing affiliations.
    labels = read(root/'train_author.json')
    papers = read(root/'train_pub.json')
    crossref = read(root/'crossref-verification.json')
    screen = read(root/'candidate-screen.json')
    for selection in selections:
        case = screen[selection['screen_index']]
        family = case['family']
        name = family.replace('_',' ')
        truth = case['same']
        ids = case['ids']
        groups = [case['groups'][0],*([case['groups'][1]]*2)]
        require(all(p in labels[family][c] for p,c in zip(ids,groups,strict=True)), 'External cluster label changed')
        rows, sources, focal_accounts = [], [selection['source']], []
        for pid in ids:
            ref, paper = crossref[pid],papers[pid]
            require(ref.get('type')=='journal-article' and 2014 <= ref['date'][0] <= 2026,
                    'Article failed the external journal/date scope check')
            require(sortable_name(re.sub(r'<[^>]+>','',paper['title']))==sortable_name(ref['title']),
                    'Published title differs from benchmark metadata')
            k, = [i for i,a in enumerate(ref['authors']) if sortable_name(a['name'])==sortable_name(name)]
            bk, = [a for a in paper['authors'] if sortable_name(a['name'])==sortable_name(name)]
            authors = [dict(a) for a in ref['authors']]
            if not authors[k]['affiliations']:
                authors[k]['affiliations'] = [s.strip() for s in bk['org'].split(';') if s.strip()]
            focal_accounts.append(orcid(authors[k].get('orcid')))
            rows.append(article_row(ref['doi'],formatted_date(ref['date']),ref['journal'],authors,k,
                                    conditional=True,common_name=name))
            sources.append('https://doi.org/'+ref['doi'])
        tier = selection['label_tier']
        require(tier in ('external_annotation','publication_verified'), 'Unknown truth tier')
        if 'same' in selection:
            truth = selection['same']
        require(not truth or len({a for a in focal_accounts if a}) <= 1 or tier=='external_annotation',
                'Manually verified positive has conflicting publisher accounts')
        yield dict(family=family.replace('_',' '),target=rows[0],choices=[rows[1:]],gold=0 if truth else None,
                   tier=tier,sources=[*sources,*selection.get('additional_sources',[])],basis=selection['basis'],
                   recurrence='conditional_public_rarity',repeated_byline=False,
                   zone='external_journal_scope_unverified_in_snapshot',external_ids=ids)


def normalized_article(article):
    return [dict(name=f"{a['first']} {a['last']}",affiliations=a['affiliations'])
            for a in article.get('jats',article['authors'])]


def collision_rows(root):
    fan = read(root/'fan-zhang-byline.json')
    jing_receipts = read(REPORTS/'identity-collision-evidence/jing-zhang-articles.json')
    jing = {a['doi']:a for receipt in jing_receipts for a in receipt['articles']}
    seeds = (
        ('fan zhang',fan,('10.1093/plcell/koab146',9), (('10.1016/j.molp.2021.02.003',1),('10.1101/gr.276015.121',1)),
         'The Plant Cell lists two people with the same full name and distinct position-specific accounts. The other position is independently linked to both candidate papers by the CAAS faculty bibliography.',
         ['https://pubmed.ncbi.nlm.nih.gov/34467412/', 'https://ics.caas.cn/en/scientists/researchgroups/cfcgamd/f655c7527103427b8184d427127da631.htm',
          'https://orcid.org/0000-0003-0315-4008']),
        ('jing zhang',jing,('10.3748/wjg.v28.i3.365',4), (('10.4251/wjgo.v16.i11.4424',8),('10.4251/wjgo.v18.i1.110102',4),
                                                    ('10.1007/s00464-026-12749-x',4)),
         'The source article has two occupied same-name positions. Publisher records link the candidate papers to the distinct person in position 2 on the source article.',
         ['https://www.f6publishing.com/PublishedArticleProcessDetail/73407',
          'https://www.wjgnet.com/1948-5204/full/v16/i11/4424.htm',
          'https://bpgweb.azurewebsites.net/1948-5204/full/v18/i1/110102.htm',
          'https://link.springer.com/article/10.1007/s00464-026-12749-x']),
    )
    for family, archive, focal, peers, basis, sources in seeds:
        rows = []
        repeated = []
        for d, pos in (focal,*peers):
            article = archive[d]
            authors = normalized_article(article)
            require(norm(authors[pos-1]['name'])==family, 'Unexpected collision byline position')
            repeated.append(sum(norm(a['name'])==family for a in authors)>1)
            rows.append(article_row(d,article['date'],article['journal'],authors,pos-1,conditional=True))
        require(repeated[0],'Full article did not establish the repeated-name witness')
        guard = work_guard(blind(rows[0]),blind(rows[1]),repeated[0] or repeated[1])['rule']
        require(guard=='protected_occurrence','Existing repeated-name veto did not fire')
        yield dict(family=family,target=rows[0],choices=[rows[1:]],gold=None,tier='publication_verified',
                   sources=[*sources,*['https://doi.org/'+r['doi'] for r in rows]],basis=basis,
                   recurrence='conditional_public_rarity',repeated_byline=True,
                   zone='external_journal_scope_unverified_in_snapshot',complete_byline_guard=guard)


def native_rows():
    rows, labels, *_ = benchmark.archive_inputs()
    history = (
        ('ilya timofeyev', ('10.1063/5.0283121','10.1016/j.compfluid.2026.107005')),
        ('xin xia',('10.1145/3799899','10.1145/3798054','10.1145/3808215')),
    )
    for family, papers in history:
        annotations = [labels[d] for d in papers]
        require(len({x['identity'] for x in annotations})==1,'Independent native labels disagree')
        target,*peers = [rows[tuple(x['occurrence'])] for x in annotations]
        yield dict(family=family,target=target,choices=[peers],gold=0,tier='publication_verified',
                   sources=sorted({u for a in annotations for u in a['sources']}),basis=annotations[0]['rationale'],
                   recurrence='pinned_works_raw_rarity',repeated_byline=False,zone='works_raw_eligible_extract')


def build(root):
    selections = read(root/'panel-selection.json')
    source = [*crossref_rows(root,selections),*collision_rows(root),*native_rows()]
    require(12 <= len(source) <= 24 and len({c['family'] for c in source})==len(source),
            'Panel size or name-family independence failed')
    previous, seen = set(),set()
    raw, *_ = benchmark.archive_inputs()
    for folder in ('adjudication-prompt-validation-01','adjudication-citation-retest-01'):
        for c in read(REPORTS/folder/'frozen-benchmark.json')['cases']:
            previous.add(doi(c['doi']))
            previous.update(doi(raw.get(tuple(k),{}).get('doi',k[0])) for peers in c['candidates'] for k in peers)
    for c in read(PRIOR/'frozen-panel.json')['cases']:
        x=c['enriched']
        previous.add(doi(x['doi']))
        previous.update(doi(raw.get(tuple(k),{}).get('doi',k[0])) for peers in x['candidates'] for k in peers)
    frozen = []
    for i,c in enumerate(source,1):
        target, histories = c['target'],c['choices']
        papers = {doi(x['doi']) for x in (target,*(p for peers in histories for p in peers))}
        require(not papers & seen, 'DOI reused between families')
        carryover = sorted(papers & previous)
        require(not carryover or c['repeated_byline'], 'Unexpected previous benchmark work')
        seen |= papers
        entry = {k:v for k,v in c.items() if k not in ('target','choices','gold')}
        entry.update(case_id=f'H{i:02}',doi=doi(target['doi']),previous_prompt_dois=carryover,
                     has_true_candidate=c['gold'] is not None,arms={})
        for arm in ARMS:
            peers = [h[:1] if arm=='baseline' else h for h in histories]
            case = benchmark.benchmark_case(entry['case_id'],target,peers,c['gold'],c['family'],'masked_context',{}, {},{})
            lookup = {key(p):p for h in peers for p in h}
            for f, keys in zip(case['features'],case['candidates'],strict=True):
                if arm=='enriched':
                    profile = dict(affiliations=observed_affiliations([lookup[tuple(k)] for k in keys]))
                    target_aff = {affiliation_words(text) for text in target['raw_affiliations'] if text}
                    f['rich_context']['catalog_affiliation'] = catalog_affiliation(profile,target_aff,paper_date(target['pub']))
            packed = adjudication_prompt.compact_evidence(case['features'])
            require(not packed['case']['has_usable_raw_orcid']
                    and all(f['account_relation']==f['public_work_claim']==f['publisher_position']=='unavailable'
                            and f['public_employment'] is None for f in packed['candidates']),
                    'Holdout leaked account-derived evidence')
            entry['arms'][arm] = dict(features=case['features'],gold_candidate=case['gold_candidate'],
                candidate_dois=[[doi(lookup[tuple(k)]['doi']) for k in h] for h in case['candidates']],
                candidates=case['candidates'],target=case['target'],
                supports_link=[gate_can_link(packed,j) for j in range(len(histories))],
                raw_exact_affiliations=[sum(bool(aff_signatures(target['raw_affiliations']) &
                     aff_signatures(lookup[tuple(k)]['raw_affiliations'])) for k in h) for h in case['candidates']])
        frozen.append(entry)
    return frozen


def scores(rows, field):
    counts = Counter(r[field] for r in rows)
    positive = sum(r['has_true_candidate'] for r in rows)
    links = counts['correct_link']+counts['false_link']
    return dict(cases=len(rows),positives=positive,counts=dict(counts),precision=counts['correct_link']/links if links else None,
                matches_covered=counts['correct_link']/positive if positive else None,
                link_coverage=links/len(rows) if rows else None)


def run(root, submit):
    cases = build(root)
    files = [root/f for f in ('panel-selection.json','candidate-screen.json','train_author.json','train_pub.json',
                              'crossref-verification.json','fan-zhang-byline.json')]
    files.extend([Path(__file__), REPORTS/'identity-collision-evidence/jing-zhang-articles.json',
                  REPORTS/'missing-orcid-validation-02/labels.json', REPORTS/'pilot-01/results/20context.json'])
    hashes = {str(f):sha256(f.read_bytes()).hexdigest() for f in files}
    benchmark.write(root/'frozen-panel.json',dict(input_sha256=hashes,cases=cases))
    prior = read(PRIOR/'summary.json')['cumulative_estimated_usd']
    require(prior+PLANNING_USD<=300 and len(cases)<=2*LIMIT,'Approved planning envelope exceeded')
    receipts, cache, rows = {},{},[]
    for arm in ARMS:
        models = [VertexAdjudicator(root/arm/f'chunk-{i+1}'/'ai',send=submit,prior_usd=prior,
                                    previews=root/arm/f'chunk-{i+1}'/'requests',version=adjudication_citations.VERSION)
                  for i in range((len(cases)+LIMIT-1)//LIMIT)]
        for i,case in enumerate(cases):
            features = case['arms'][arm]['features']
            model = models[i//LIMIT]
            body = model.request_body(features)
            rid = digest(dict(body=body,model=MODEL,region=REGION,version=model.version))
            reused = rid in cache
            if reused:
                recommendation, receipt = cache[rid]
            else:
                recommendation = model(features)
                path = model.directory/f'{rid}.json'
                receipt = read(path) if path.exists() else {}
                require(recommendation['request_id']==rid,'Cached payload differs from the frozen request')
                cache[rid] = recommendation, receipt
                if receipt:
                    usage = receipt.get('usage',{})
                    input_tokens,response_tokens,thinking_tokens = (usage.get(k,0) for k in
                        ('promptTokenCount','candidatesTokenCount','thoughtsTokenCount'))
                    cost=(input_tokens*INPUT_USD_PER_MILLION +
                          (response_tokens+thinking_tokens)*OUTPUT_USD_PER_MILLION)/1e6
                    receipts[rid] = (arm,rid,receipt.get('response_id'),receipt.get('model_version'),
                        receipt.get('status'),input_tokens,response_tokens,thinking_tokens,cost)
            chosen = -1
            if recommendation.get('verdict')=='LINK':
                # Identical comparison payloads can represent different local profile IDs.
                chosen = receipt['candidate']
                require(type(chosen) is int and 0<=chosen<len(features),'Invalid validated candidate index')
            comparison = case['arms'][arm]
            result = benchmark.score(comparison,recommendation.get('verdict'),chosen)
            # Known duplicate-position controls retain the pre-AI veto. Their independent model
            # output is diagnostic for a missing-witness scenario and cannot adjudicate a real hold.
            outcome = 'protected_hold' if case['repeated_byline'] else result
            rows.append({**{k:case[k] for k in ('case_id','family','tier','has_true_candidate','recurrence','repeated_byline')},
                'arm':arm,'result':outcome,'shadow_result':result,
                'raw_result':benchmark.score(comparison,receipt.get('raw_verdict'),receipt.get('raw_candidate')),
                'provider_status':recommendation['status'],'validation_failure':receipt.get('validation_failure'),
                'citations':recommendation.get('evidence'),'request_id':rid,'cache_hit':reused})
    if not receipts and not submit:
        print('Frozen experiment. No Vertex requests.')
        return
    require(all(r[2] is not None for r in receipts.values()) and all(r['raw_result']!='unusable' for r in rows),
            'Incomplete provider results. Inspect saved receipts before any retry.')
    benchmark.write(root/'paired-results.json',rows)
    with (root/'cost-ledger.csv').open('w',newline='') as stream:
        writer=csv.writer(stream)
        writer.writerow(['charged_arm','request_id','response_id','model','status','input_tokens','response_tokens',
                         'thinking_tokens','estimated_usd'])
        writer.writerows(receipts.values())
    cost=sum(r[-1] for r in receipts.values())
    arms={}
    for arm in ARMS:
        rr=[r for r in rows if r['arm']==arm]
        verified=[r for r in rr if r['tier']=='publication_verified']
        arms[arm]=dict(all_outcomes=scores(rr,'result'),publication_verified=scores(verified,'result'),
                       external_annotation=scores([r for r in rr if r['tier']=='external_annotation'],'result'),
                       shadow_collisions=scores([r for r in rr if r['repeated_byline']],'shadow_result'),
                       raw=scores(rr,'raw_result'),cache_hits=sum(r['cache_hit'] for r in rr),
                       provider_requests=sum(r[0]==arm for r in receipts.values()),
                       estimated_usd=sum(r[-1] for r in receipts.values() if r[0]==arm))
    output=dict(arms=arms,estimated_usd=cost,cumulative_estimated_usd=prior+cost,remaining_usd=300-prior-cost)
    benchmark.write(root/'summary.json',output)
    print(output,flush=True)


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory',type=Path)
    parser.add_argument('--submit',action='store_true')
    args=parser.parse_args()
    run(args.directory,args.submit)
