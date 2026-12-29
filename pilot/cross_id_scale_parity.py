"""Compare the warehouse scorer with the frozen Python scorer before corpus attachment."""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
from unicodedata import normalize

from .cross_id_context_extract import ROOT as SAMPLE
from .cross_id_scale import ROOT, SQL
from .evidence import norm
from .missing_orcid_history import Paper, tokens
from .provisional_seed_scale_udf import name_source
from .publish_2026 import read
from .scope_reconciliation import save


def payload(row):
    data = dict(row, work_id=f"w{row['w']}", source_updated_at=row['ts'], author_offset=int(row['k']))
    paper = Paper.from_row(data)
    other_names = [p['block'] for p in row['collaborators']
                   if p['block'] and 1 <= int(p['frequency'] or 0) <= 64]
    block = norm(row['raw_name'])
    title = tokens(row.get('title'), fold_marks=True)
    return dict(w=int(row['w']), k=int(row['k']), year=paper.date.year if paper.date else None,
                topic=row['topic'], topic_family=row['topic_family'], name=json.dumps([block,block,normalize('NFD',block)]),
                institutions=sorted(paper.institutions),
                coauthors=sorted({' '.join(tokens(n,fold_marks=True)) for n in other_names}),
                doi=row.get('doi'),title_key=' '.join(title) if len(title)>=5 else None)


def run(directory):
    cases = read(directory / 'decisions.json')
    evidence = read(directory / 'evidence.json')
    rows = {(int(row['w']),int(row['k'])): payload(row) for row in evidence}
    histories = {}
    for row in evidence:
        histories.setdefault(row['ref'],[]).append(rows[int(row['w']),int(row['k'])])
    pairs, truth = [], []
    for case in cases:
        target = rows[int(case['byline']['work_id'].split('/W')[-1]), int(case['byline']['author_offset'])]
        for candidate in case['ranked']:
            pairs.append([target, candidate['profile_ref']])
            truth.append(candidate)
    js = ('const fs=require("node:fs");\n'
          + 'const prepare=(records)=>{' + (SQL/'history.js').read_text() + '};\n'
          + 'const score=(target,history)=>{' + name_source() + '\n' + (SQL/'score.js').read_text() + '};\n'
          + 'const input=JSON.parse(fs.readFileSync(0,"utf8")); const packed=new Map();\n'
          + 'const output=input.pairs.map(([target,ref])=>{if(!packed.has(ref))'
          + 'packed.set(ref,prepare(input.histories[ref].map(JSON.stringify))); '
          + 'return JSON.parse(score(JSON.stringify(target),packed.get(ref)));}); '
          + 'console.log(JSON.stringify(output));')
    response = subprocess.check_output(['node','-e',js], input=json.dumps(dict(pairs=pairs,histories=histories)), text=True)
    differences = Counter()
    for actual, expected in zip(json.loads(response),truth,strict=True):
        if actual['points']!=expected['score']:
            differences['points']+=1
        if actual['publications']!=expected['independent_publications']:
            differences['publications']+=1
        if bool(actual['kind'])!=expected['meets_identity_rule']:
            differences['identity_gate']+=1
        if expected['blocking_reason']=='another_byline_on_target_work' and not actual['duplicate']:
            differences['lost_duplicate_guard']+=1
        if expected['blocking_reason']=='profile_has_incompatible_name' and not actual['conflict']:
            differences['lost_name_guard']+=1
    stats = dict(cases=len(cases),candidate_comparisons=len(truth),differences=dict(differences))
    save(ROOT/'scorer-parity.json',stats)
    print(stats,flush=True)
    if differences:
        raise SystemExit('Warehouse scores differ from the frozen sample')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sample',type=Path,default=SAMPLE)
    run(parser.parse_args().sample)
