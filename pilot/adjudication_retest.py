"""Freeze and run the paired v2/v3 Gemini citation retest on new comparisons."""
import argparse
from hashlib import sha256
import os
from pathlib import Path

from . import adjudication_benchmark as benchmark, adjudication_citations, adjudication_prompt
from .authorship_review_cases import read
from .evidence import norm, orcid, require
from .orcid_review import doi

REPORTS = benchmark.REPORTS
PREVIOUS = REPORTS/'adjudication-prompt-validation-01'
POSITIVE = (
    ('10.3390/fluids11030076', ('10.3390/math14142550', '10.3390/math14142627'), 'visible_accounts'),
    ('10.1145/3808230', ('10.1145/3834771',), 'visible_accounts'),
    ('10.3389/fphys.2026.1846446', ('10.3389/fpsyg.2025.1745635',), 'masked_context'),
    ('10.3389/feduc.2026.1822894', ('10.3389/fpsyg.2026.1771643',), 'masked_context'),
    ('10.3389/fnbeh.2026.1894935', ('10.3389/fneur.2026.1851653',), 'masked_context'),
)
# Independent source URLs link the exact articles and distinguish the researchers.
EXTERNAL = (
    ('yong li', '10.1038/s43588-025-00846-1', '10.1016/j.jmatprotec.2026.119227', 'visible_accounts',
     'Two Tsinghua faculty with separate degree and appointment histories and distinct exact-bylined publisher accounts.',
     ('https://www.nature.com/articles/s43588-025-00846-1',
      'https://web.ee.tsinghua.edu.cn/liyong/en/index.htm', 'https://me.tsinghua.edu.cn/en/info/1271/1989.htm',
      'https://orcid.org/0000-0002-3642-7108')),
    ('wei wang', '10.3390/bioengineering11100984', '10.14778/3415478.3415564', 'masked_context',
     'Distinct computer science researchers. UCLA lists the exact biomedical AI article. The UNSW author lists the exact similarity-query article, which also includes a biography.',
     ('https://bioscience.ucla.edu/people/wei-wang/', 'https://web.cs.ucla.edu/~weiwang/',
      'https://dbwangwei.github.io/intro/publications/',
      'https://opus.lib.uts.edu.au/rest/bitstreams/863bb698-8f39-4512-ae56-7c09d8fe555f/retrieve#page=1')),
    ('ying liu', '10.1016/j.cscm.2022.e01642', '10.1177/13621688211027032', 'visible_accounts',
     'The geotechnical researcher claims the exact soil mechanics article. The journal publisher links the exact language-education article author position to the distinct education account.',
     ('https://www.sciencedirect.com/science/article/pii/S2214509522007744',
      'https://orcid.org/0000-0003-0436-4867', 'https://orcid.org/0000-0001-5891-2238',
      'https://journals.sagepub.com/doi/abs/10.1177/13621688211027032')),
)


def build(root):
    rows, labels, negatives, crossref, owners = benchmark.archive_inputs()
    inputs = root/'crossref.json'
    public = read(inputs)
    prior = PREVIOUS/'frozen-benchmark.json'
    previously_used = {doi(case['doi']) for case in read(prior)['cases']}
    for case in read(prior)['cases']:
        previously_used.update(doi(rows.get(tuple(k), {}).get('doi', k[0]))
                               for peers in case['candidates'] for k in peers)
    used = set()
    cases = []

    def add(target, peers, expected, family, mode, evidence, *, note=None):
        endpoints = {doi(x['doi']) for x in [target, *peers]}
        require(not endpoints & previously_used and not endpoints & used, 'Benchmark reuses a DOI')
        used.update(endpoints)
        cases.append(benchmark.benchmark_case(f'C{len(cases)+1:02}', target, [peers], expected,
                     family, mode, evidence, crossref, owners, note=note))

    for d, peer_dois, mode in POSITIVE:
        a, *peers = [labels[x] for x in (d,*peer_dois)]
        require(all(p['identity']==a['identity'] for p in peers), 'Independent label mismatch')
        add(rows[tuple(a['occurrence'])], [rows[tuple(p['occurrence'])] for p in peers], 0,
            a['block'], mode, dict(basis=a['rationale'], sources=sorted({u for p in [a,*peers] for u in p['sources']})))

    a, b = [labels[d] for d in ('10.3389/fmed.2025.1725363', '10.1145/3797096')]
    distinction = negatives[frozenset((a['identity'], b['identity']))]
    add(rows[tuple(a['occurrence'])], [rows[tuple(b['occurrence'])]], None, a['block'], 'masked_context',
        dict(basis=distinction['reason'], sources=sorted({*a['sources'], *b['sources'], *distinction['sources']})))

    def article_row(d, name):
        article = public[d]
        require(article['type']=='journal-article' and 2014 <= int(article['date'][:4]) <= 2026,
                'External journal control outside date/type bounds')
        pos, = [i for i, a in enumerate(article['authors'], start=1)
                if norm(a['first']+' '+a['last'])==name]
        author = article['authors'][pos-1]
        account = author['orcid']
        # The public owner lists this DOI, while the publisher deposit omits the account.
        if d=='10.1016/j.cscm.2022.e01642':
            account = '0000-0003-0436-4867'
        return benchmark.public_row(article, pos, account=account)

    for name, left, right, mode, basis, sources in EXTERNAL:
        target, peer = (article_row(d, name) for d in (left,right))
        if mode=='visible_accounts':
            a, b = (orcid(r['raw_orcid']) for r in (target,peer))
            require(a and b and a!=b, 'Distinct control accounts missing')
        add(target, [peer], None, name, mode, dict(basis=basis,
            sources=[*sources,public[left]['source'],public[right]['source']]),
            note='External journal control. Public context only, unknown corpus collaborator rarity.')
    require(len(cases)==9 and sum(c['gold_candidate'] is not None for c in cases)==5, 'Unexpected test composition')
    provenance = (inputs, prior, REPORTS/'pilot-01/results/20context.json',
        REPORTS/'missing-orcid-validation-02/labels.json',
        REPORTS/'missing-orcid-validation-evidence/hand-labels.json', Path(__file__).resolve())
    return cases, {str(p.name if p.is_absolute() else p):sha256(p.read_bytes()).hexdigest() for p in provenance}


if __name__=='__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory',type=Path)
    parser.add_argument('--submit',action='store_true')
    args=parser.parse_args()
    cases, files = build(args.directory)
    prior = read(PREVIOUS/'all-costs.json')['cumulative_estimated_usd']
    benchmark.test(args.directory,args.submit,cases=cases,files=files,
                   versions=(adjudication_prompt.VERSION,adjudication_citations.VERSION),prior=prior)
