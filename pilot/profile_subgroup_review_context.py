"""Look up sampled raw bylines and titles within the same corpus budget."""
import argparse
import csv
import json
from pathlib import Path

from .extract import RATE, TIB, check, run
from .full_export import temporary_table
from .institution_extract import WORK
from .profile_subgroup_scale import BASE, LIMIT, PRIOR, RESERVE, ROOT
from .publish_2026 import read
from .publish_replay import write_sql
from .publish_seed_promotions import metadata
from .scope_reconciliation import save

SEED=Path('reports/provisional-seed-scale-01')


def pointers():
    positions={(p['w'],p['k'],p['ts'])
      for item in read(ROOT/'results/20reports.json')
      for label in ('source_witnesses','anchors')
      for p in (json.loads(item['payload'])[label] or [])}
    check(len(positions)<=800,'Review evidence sample exceeds its bound')
    return '['+',\n'.join(f'STRUCT({int(w)} AS w,{int(k)} AS k,TIMESTAMP({json.dumps(t)}) AS ts)'
                          for w,k,t in sorted(positions))+']'


def evidence(stage):
    if (ROOT/'results'/f'{stage}.json').exists():
        return
    selected=pointers()
    if stage=='23raw_sample':
        refs={}
        pins={}
        for label,job in [('names','13raw_names_temp'),('affiliations','14raw_affiliations_temp')]:
            ref=temporary_table(read(SEED/'results'/f'{job}.json')['job']).replace(':','.',1)
            stored=read(SEED/'temporary-storage.json')['tables'][job]
            refs[label]=ref
            pins[ref]={k:stored[k] for k in ('numRows','numBytes','expirationTime')}
        sql=f"""WITH selected AS (SELECT * FROM UNNEST({selected}))
SELECT TO_JSON_STRING(STRUCT(q.w,q.k,q.ts,n.names[SAFE_OFFSET(q.k)] AS raw_name,
 a.affiliations[SAFE_OFFSET(q.k)].raw AS raw_affiliations)) AS payload
FROM selected q JOIN `{refs['names']}` n USING(w) JOIN `{refs['affiliations']}` a USING(w)
"""
    else:
        pins={WORK:read(BASE/'inputs-before.json')[WORK]}
        sql=f"""WITH selected AS (SELECT DISTINCT w,ts FROM UNNEST({selected}))
SELECT TO_JSON_STRING(STRUCT(q.w,q.ts,r.title)) AS payload
FROM selected q JOIN `{WORK}` r ON r.id=CONCAT('https://openalex.org/W',q.w) AND r.updated_date=q.ts
"""
    before=metadata(pins)
    save(ROOT/f'{stage}-before.json',before)
    run(ROOT,PRIOR,write_sql(ROOT/'sql',stage,sql),extra_reads=pins,analysis_limit=LIMIT-PRIOR-RESERVE,
        cumulative_limit=LIMIT,storage_reserve=RESERVE)
    check(metadata(pins)==before,'Review sample inputs changed')
    save(ROOT/f'{stage}-after.json',before)


def refresh_cost():
    prior=read(ROOT/'cost-summary.json')
    with (ROOT/'cost-ledger.csv').open() as stream:
        billed=sum(int(r['billed']) for r in csv.DictReader(stream) if r['billed'])
    if prior['billed_bytes']==billed:
        return
    baseline=ROOT/'cost-summary-before-review-context.json'
    if not baseline.exists():
        save(baseline,prior)
    analysis=billed*RATE/TIB
    incremental=analysis+prior['one_day_storage_estimated_usd']
    check(PRIOR+incremental<=LIMIT,'Final cost exceeded the budget')
    result=dict(prior,billed_bytes=billed,analysis_usd=analysis,incremental_estimated_usd=incremental,
        cumulative_estimated_usd=PRIOR+incremental,remaining_usd=LIMIT-PRIOR-incremental)
    (ROOT/'cost-summary.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',choices=['23raw_sample','24sample_titles'])
    try:
        evidence(parser.parse_args().stage)
    finally:
        refresh_cost()
