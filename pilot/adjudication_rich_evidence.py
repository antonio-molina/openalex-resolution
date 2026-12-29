"""Bounded paired v3 test of deeper histories and observed affiliations, with accounts masked."""
import argparse
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import os
from pathlib import Path
import re

from . import adjudication_benchmark as benchmark, adjudication_citations, adjudication_prompt
from .adjudication_context import catalog_affiliation, paper_date
from .authorship_review_cases import read
from .automation_vertex import INPUT_USD_PER_MILLION, MODEL, OUTPUT_USD_PER_MILLION, REGION, VertexAdjudicator
from .evidence import norm, orcid, require
from .missing_orcid import affiliation_words
from .missing_orcid_delta_audit import endpoint
from .orcid_review import doi

REPORTS = benchmark.REPORTS
PRIOR = ('adjudication-prompt-validation-01', 'adjudication-citation-retest-01')
ARMS = ('baseline', 'enriched')
PANEL = (
    ('vishwani jamwal', '10.1016/j.bioorg.2026.109596',
     ('10.1016/j.bioorg.2026.109676', '10.1016/j.bioorg.2026.109682'), (),
     'Exact publisher author positions are independently associated with the same account. The public owner asserted the added paper.',
     ('https://pub.orcid.org/v3.0/0009-0005-1625-283X/works',
      'https://pubmed.ncbi.nlm.nih.gov/41666625/', 'https://pubmed.ncbi.nlm.nih.gov/41734691/',
      'https://pubmed.ncbi.nlm.nih.gov/41780269/')),
    ('mary nkongho tanyitiku', '10.1007/s11947-026-04284-3',
     ('10.1007/s11694-026-04471-y', '10.1002/leg3.70130', '10.1155/ijfo/5948823'), (),
     'Archived independent work labels, Greenwich publication records and the exact Wiley byline. The Wiley paper also cites the target under the same author name.',
     ('https://gala.gre.ac.uk/id/eprint/52551/', 'https://doi.org/10.1007/s11694-026-04471-y',
      'https://gala.gre.ac.uk/view/authors/11848.keywords.html', 'https://doi.org/10.1002/leg3.70130',
      'https://doi.org/10.1155/ijfo/5948823')),
    ('jiyu li', '10.3389/fmed.2025.1670643', ('10.3389/fendo.2025.1716837',),
     ('10.3389/fpsyg.2026.1879160',),
     'Two exact publisher authorship positions link to the same personal identity. The other candidate links to a different personal identity and department.',
     ('https://www.frontiersin.org/journals/medicine/articles/10.3389/fmed.2025.1670643/full',
      'https://www.frontiersin.org/journals/endocrinology/articles/10.3389/fendo.2025.1716837/full',
      'https://www.frontiersin.org/journals/psychology/articles/10.3389/fpsyg.2026.1879160/full')),
    ('andrei moroianu', '10.1002/mana.70167',
     ('10.1016/j.difgeo.2026.102416', '10.1007/s10231-026-01678-0', '10.1007/s11005-026-02098-0'), (),
     'The personal CNRS publication list names the exact works and the journal bylines verify the author.',
     ('https://moroianu.perso.math.cnrs.fr/publications.html', 'https://doi.org/10.1002/mana.70167',
      'https://doi.org/10.1016/j.difgeo.2026.102416', 'https://doi.org/10.1007/s10231-026-01678-0',
      'https://doi.org/10.1007/s11005-026-02098-0')),
    ('mark e. turiansky', '10.1021/acsnano.5c15446',
     ('10.1021/acsnano.6c00383', '10.1103/4mpw-664z', '10.1103/fxsw-wyqq'), (),
     'Archived independent publisher and public work-position labels identify the same researcher on all four papers.',
     ('https://doi.org/10.1021/acsnano.5c15446', 'https://doi.org/10.1021/acsnano.6c00383',
      'https://doi.org/10.1103/4mpw-664z', 'https://doi.org/10.1103/fxsw-wyqq')),
)


def observed_affiliations(peers):
    """Date exact affiliation phrases from distinct candidate papers only."""
    witnesses = defaultdict(dict)
    for row in peers:
        when = paper_date(row.get('pub'))
        if not when:
            continue
        for raw in row['raw_affiliations']:
            for phrase in re.split(r'[,;]', raw):
                tokens = affiliation_words(phrase)
                if len(tokens)>=3:
                    witnesses[tokens][doi(row['doi'])] = when.isoformat()
    return [dict(name=' '.join(tokens),source='Observed on assigned papers',
                 first_observed=min(works.values()),last_observed=max(works.values()))
            for tokens,works in sorted(witnesses.items()) if len(set(works.values()))>=2]


def gate_can_link(payload, index):
    candidate = payload['candidates'][index]
    cite = lambda signal, peer=-1: dict(candidate=index,peer=peer,signal=signal)
    aff = ([cite('DATED_CATALOG_AFFILIATION')] if candidate['catalog_affiliation']=='observed_date_match' else [])
    aff += [cite('RAW_AFFILIATION',i) for i,p in enumerate(candidate['peers']) if p['raw_affiliation_match']]
    for witness in aff:
        response = dict(verdict='LINK',candidate=index,reason='UNIQUE_CORROBORATION',
                        evidence=[cite('NAME'),cite('RECURRING_COLLABORATORS'),witness])
        try:
            adjudication_prompt.validated_response(response,payload)
            return True
        except ValueError:
            continue
    return False


def public_row(public, d, name, affiliation=None, *, display=None):
    article = public[d]
    require(article['type']=='journal-article' and 2014<=int(article['date'][:4])<=2026,
            'External control outside journal/date bounds')
    pos, = [i for i,a in enumerate(article['authors'], start=1)
            if norm(a['first']+' '+a['last'])==name]
    row = benchmark.public_row(article,pos)
    if affiliation:
        row['raw_affiliations'] = [affiliation]
    if display:
        row['raw_name'] = display
    return row


def build(root):
    rows, labels, _, crossref, owners = benchmark.archive_inputs()
    inputs = [root/'crossref.json', REPORTS/'pilot-01/results/20context.json',
              REPORTS/'missing-orcid-validation-02/labels.json',
              REPORTS/'missing-orcid-delta-03/pair-reviews.json',
              REPORTS/'missing-orcid-delta-evidence/orcid.json',
              REPORTS/'missing-orcid-delta-evidence/crossref.json',
              REPORTS/'missing-orcid-delta-evidence/europepmc.json',
              REPORTS/'missing-orcid-delta-evidence/jats.json']
    previous = set()
    for dirname in PRIOR:
        path = REPORTS/dirname/'frozen-benchmark.json'
        inputs.append(path)
        for c in read(path)['cases']:
            previous.add(doi(c['doi']))
            previous.update(doi(rows.get(tuple(k),{}).get('doi',k[0])) for peers in c['candidates'] for k in peers)
    by_doi = defaultdict(list)
    for row in rows.values():
        by_doi[doi(row['doi'])].append(row)

    def raw(d, family):
        row, = [r for r in by_doi[d] if r['block']==family]
        return row

    cases, used = [], set()

    def add(family,target,choices,gold,basis,urls,*,stratum):
        works = {doi(x['doi']) for x in [target,*(p for peers in choices for p in peers)]}
        require(not works & (used | previous), 'A test case reuses a prompt-benchmark DOI')
        used.update(works)
        cid = f'E{len(cases)+1:02}'
        arm_data = {}
        for arm in ARMS:
            peers = [p[:1] if arm=='baseline' else p for p in choices]
            case = benchmark.benchmark_case(cid,target,peers,gold,family,'masked_context',
                                            dict(basis=basis,sources=urls),{}, {})
            if arm=='enriched':
                for f, keys in zip(case['features'],case['candidates'],strict=True):
                    peer_rows = {benchmark.key(r):r for choice in peers for r in choice}
                    profile = dict(affiliations=observed_affiliations([peer_rows[tuple(k)] for k in keys]))
                    target_aff = {affiliation_words(text) for text in target['raw_affiliations'] if text}
                    f['rich_context']['catalog_affiliation'] = catalog_affiliation(profile,target_aff,paper_date(target['pub']))
            compact = adjudication_prompt.compact_evidence(case['features'])
            require(not compact['case']['has_usable_raw_orcid']
                    and all(c['account_relation']==c['publisher_position']==c['public_work_claim']=='unavailable'
                            and c['public_employment'] is None for c in compact['candidates']),
                    'An account-derived signal leaked into the comparison')
            case.update(stratum=stratum,gate_support=[gate_can_link(compact,i) for i in range(len(peers))])
            arm_data[arm] = case
        require(arm_data['baseline']['gold_candidate']==arm_data['enriched']['gold_candidate'],
                'Candidate ordering changed between arms')
        cases.append(arm_data)

    # Additional peer sources are pinned separately from the features built by comparison.
    archived = REPORTS/'missing-orcid-delta-evidence'
    public_evidence = dict(crossref=crossref,orcid=owners,jats=read(archived/'jats.json'),
        epmc={doi(a['doi']):a for group in read(archived/'europepmc.json') for a in group['items']})
    family, focal, peers, *_ = PANEL[0]
    shared = set.intersection(*(set(endpoint(raw(d,family),public_evidence)['verified']) for d in (focal,*peers)))
    require(len(shared)==1,'Publisher positions and owner claims did not jointly verify the expanded history')
    for family,d,peers,alternatives,basis,urls in PANEL:
        focal = raw(d,family)
        choices = [[raw(p,family) for p in peers], *[[raw(p,family)] for p in alternatives]]
        sources = sorted({*urls,*(u for x in (d,*peers,*alternatives)
                                  for u in labels.get(x,{}).get('sources',[]))})
        stratum = 'masked_existing_raw_account' if orcid(focal['raw_orcid']) else 'missing_raw_account'
        add(family,focal,choices,0,basis,sources,stratum=stratum)

    public = read(inputs[0])
    stats = public_row(public,'10.1093/biomet/asab048','hao chen')
    security = [public_row(public,'10.1016/j.cose.2022.102889','hao chen',
                          'Department of Computer Science, University of California, Davis, CA 95616, USA'),
                public_row(public,'10.1109/tpami.2022.3188044','hao chen')]
    add('hao chen',stats,[security],None,'Same UC Davis employer. University CVs and named journal bylines establish separate careers.',
        ['https://www.stat.ucdavis.edu/~haochen/', 'https://web.cs.ucdavis.edu/~hchen/',
         'https://par.nsf.gov/servlets/purl/10334651#page=1',
         'https://web.cs.ucdavis.edu/~hchen/paper/du2022afliot.pdf#page=1',
         'https://doi.org/10.1109/tpami.2022.3188044'],stratum='external_control')

    otago = 'Department of Information Science, University of Otago, Dunedin, New Zealand'
    martin = public_row(public,'10.1504/ijaose.2017.087639','martin purvis',otago,display='M. Purvis')
    maryam = public_row(public,'10.1111/coin.12171','maryam purvis',display='M. Purvis')
    # The documented abbreviated form is a stress case. Keep exact author offsets in the fixture.
    add('m. purvis',martin,[[maryam]],None,'Martin and Maryam are jointly listed at distinct author positions on both papers and share an affiliation and recurring collaborators. The display variant uses initials.',
        ['https://www.otago.ac.nz/school-of-computing/our-people/tony-savarimuthu',
         'https://www.inderscience.com/info/inarticle.php?artid=87639',
         'https://onlinelibrary.wiley.com/doi/abs/10.1111/coin.12171'],stratum='external_control')

    ucla = public_row(public,'10.1016/j.ymeth.2019.06.006','wei wang','Department of Computer Science, University of California, Los Angeles, USA')
    other = public_row(public,'10.1109/tkde.2019.2899597','wei wang','School of Computer Science and Technology, Beijing Institute of Technology, China')
    add('wei wang',ucla,[[other]],None,'Separate longitudinal computer-science bibliographies and exact publisher positions verify the two careers.',
        ['https://bioscience.ucla.edu/people/wei-wang/', 'https://pubmed.ncbi.nlm.nih.gov/31181259/',
         'https://dbwangwei.github.io/intro/publications/',
         'https://www.pure.ed.ac.uk/ws/portalfiles/portal/80782624/Generalizing_the_Pigeonhole_Principle_QIN_DoA_060219_AFV.pdf'],
        stratum='external_control')
    require(len(cases)==8,'Unexpected panel composition')
    return cases,{str(p):sha256(p.read_bytes()).hexdigest() for p in [*inputs,Path(__file__)]}


def run(root, submit):
    cases, inputs = build(root)
    benchmark.write(root/'frozen-panel.json',dict(input_sha256=inputs,cases=cases))
    prior = read(REPORTS/PRIOR[-1]/'summary.json')['cumulative_estimated_usd']
    require(prior+2*0.10<=300,'Paired experiment exceeds the inference cap')
    results, receipt_rows, baselined = [], [], {}
    for arm in ARMS:
        model = VertexAdjudicator(root/arm/'ai',send=submit,prior_usd=prior,
                                  previews=root/arm/'requests',version=adjudication_citations.VERSION)
        for pair in cases:
            case = pair[arm]
            features = case['features']
            preview = benchmark.digest(dict(body=model.request_body(features),model=MODEL,
                                            region=REGION,version=model.version))
            reused = arm=='enriched' and preview in baselined
            if reused:
                recommendation, receipt = baselined[preview]
            else:
                recommendation = model(features)
                path = model.directory/f"{recommendation['request_id']}.json"
                receipt = read(path) if path.exists() else {}
                if receipt:
                    usage = receipt.get('usage',{})
                    input_tokens = usage.get('promptTokenCount',0)
                    output_tokens = usage.get('candidatesTokenCount',0)
                    thinking_tokens = usage.get('thoughtsTokenCount',0)
                    cost = (input_tokens*INPUT_USD_PER_MILLION +
                            (output_tokens+thinking_tokens)*OUTPUT_USD_PER_MILLION)/1e6
                    receipt_rows.append((arm,path.stem,receipt.get('response_id'),receipt.get('model_version'),
                        receipt.get('status'),input_tokens,output_tokens,thinking_tokens,cost))
            if arm=='baseline':
                baselined[preview] = recommendation, receipt
            chosen = next((i for i,f in enumerate(features)
                           if f['candidate_ref']==recommendation.get('suggested_profile_ref')),-1)
            results.append(dict(case_id=case['case_id'],arm=arm,stratum=case['stratum'],
                positive=case['gold_candidate'] is not None,gate_support=case['gate_support'],
                result=benchmark.score(case,recommendation.get('verdict'),chosen),
                raw_result=benchmark.score(case,receipt.get('raw_verdict'),receipt.get('raw_candidate')),
                validation_failure=receipt.get('validation_failure'),evidence=recommendation.get('evidence'),
                request_id=recommendation['request_id'],reused_baseline=reused))
    if not receipt_rows:
        print('Frozen experiment. No Vertex receipts.')
        return
    require(all(r[2] is not None for r in receipt_rows) and
            all(r['raw_result']!='unusable' for r in results),'Incomplete provider results. Inspect saved receipts.')
    benchmark.write(root/'paired-results.json',results)
    with (root/'cost-ledger.csv').open('w',newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['arm','request_id','response_id','model','status','input_tokens','response_tokens',
                         'thinking_tokens','estimated_usd'])
        writer.writerows(receipt_rows)
    arms = {}
    for arm in ARMS:
        rr = [r for r in results if r['arm']==arm]
        counts = Counter(r['result'] for r in rr)
        n_links = counts['correct_link']+counts['false_link']
        strata = {s:dict(Counter(r['result'] for r in rr if r['stratum']==s and r['positive']))
                  for s in sorted({r['stratum'] for r in rr if r['positive']})}
        arms[arm] = dict(cases=len(rr),positives=sum(r['positive'] for r in rr),validated=dict(counts),
                         raw=dict(Counter(r['raw_result'] for r in rr)),link_precision=counts['correct_link']/n_links if n_links else None,
                         positive_outcomes_by_stratum=strata,provider_requests=sum(r[0]==arm for r in receipt_rows),
                         reused_baseline=sum(r['reused_baseline'] for r in rr),
                         estimated_usd=sum(r[-1] for r in receipt_rows if r[0]==arm))
    cost = sum(r[-1] for r in receipt_rows)
    summary = dict(arms=arms,estimated_usd=cost,cumulative_estimated_usd=prior+cost,remaining_usd=300-prior-cost)
    benchmark.write(root/'summary.json',summary)
    print(summary,flush=True)


if __name__=='__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory',type=Path)
    parser.add_argument('--submit',action='store_true')
    args = parser.parse_args()
    run(args.directory,args.submit)
