"""Rebuild likely-match candidates around the latest published survivors."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess

from .extract import GIB, HEADER, PROJECT, REGION, RATE, TIB, check, run
from .institution_extract import IMPORTER, WORK
from .likely_match_scale import ROOT as SCALE, SQL as SHARED
from .likely_match_repeat import ROOT as PREV, SQL as REPEAT
from .profile_equilibrium import ref_of, ledger
from .provisional_seed_scale_udf import name_source
from .publish_2026 import digest, read, show
from .publish_likely_match import ROOT as FIRST_PUBLICATION
from .publish_replay import write_sql
from .publish_seed_promotions import metadata
from .scope_reconciliation import save

ROOT=Path('reports/likely-match-convergence-2014-2026-01')
PUBLISHED=Path('reports/publish-likely-match-repeat-2014-2026-v1')
SQL=Path(__file__).with_name('likely_match_convergence_sql')
LIMIT=150
ANALYSIS=32
RESERVE=6
STORAGE_RATE=.10


def configure():
    publication=read(PUBLISHED/'release.json')
    manifest=publication['manifest']
    previous=read(PREV/'summary.json')
    check(manifest['state']=='validated' and manifest['importer_sha256']==digest(IMPORTER)
          and manifest['authorships']==previous['census']['bylines']
          and manifest['reviewed_draft_sha256']==digest(PREV/'summary.json'),'Published input differs from reviewed draft')
    check(subprocess.check_output(['gcloud','config','get-value','project'],text=True).strip()==PROJECT,
          'Unexpected Cloud project')
    release=f"{PROJECT}.{manifest['release_id']}"
    refs={'release':release,'raw':WORK,'active_routes':f'{release}.profile_route_delta'}
    pins={WORK:read(PUBLISHED/'inputs-after.json')[WORK]}
    for name,obj in read(PUBLISHED/'output-schema.json').items():
        if name in ('release_manifest','authorship_assignments','profile_redirects','profile_route_delta','work_versions'):
            pins[f'{release}.{name}']=obj
    first=read(FIRST_PUBLICATION/'release.json')['manifest']
    check(manifest['baseline_release']==first['release_id'],'Published redirect generations differ')
    refs['first_routes']=f"{PROJECT}.{first['release_id']}.profile_route_delta"
    pins[refs['first_routes']]=read(FIRST_PUBLICATION/'output-schema.json')['profile_route_delta']
    inputs=(
        ('previous_positions',PREV,'45final_temp'),('previous_decisions',PREV,'52decisions_temp'),
        ('previous_manual',PREV,'17manual_temp'),('works',SCALE,'11work_context_temp'),
        ('old_choices',SCALE,'34b_available_temp'),('old_posts',SCALE,'19base_posts_temp'),
        ('old_names',SCALE,'18name_freq_temp'),
    )
    for name,directory,stage in inputs:
        ref=ref_of(directory,stage)
        obj=show(ref.replace('.',':',1))
        check(obj['location']==REGION,'Unexpected region for frozen evidence')
        refs[name]=ref
        pins[ref]={k:obj[k] for k in ('etag','numRows','schema','expirationTime')}
    check(int(pins[refs['previous_positions']]['numRows'])==manifest['authorships']
          and int(pins[refs['works']]['numRows'])==manifest['works'],'Underlying scope changed')
    return publication,refs,pins


def execute(end):
    os.umask(0o077)
    publication,refs,pins=configure()
    before=metadata(pins)
    (ROOT/'results').mkdir(mode=0o700,parents=True,exist_ok=True)
    (ROOT/'sql').mkdir(exist_ok=True)
    if not (ROOT/'cost-ledger.csv').exists():
        (ROOT/'cost-ledger.csv').write_text(HEADER+'\n')
    prior=publication['cost']['cumulative_estimated_usd']
    check(prior+ANALYSIS+RESERVE<=LIMIT,'Budget cannot cover the allocated pass')
    save(ROOT/'budget-plan.json',dict(prior_estimated_usd=prior,cumulative_limit_usd=LIMIT,
        analysis_ceiling_usd=ANALYSIS,one_day_storage_reserve_usd=RESERVE,ai_calls=0))
    save(ROOT/'inputs-before.json',before)
    udf=name_source()+'\n'+(SHARED/'name-guard.js').read_text()
    stages={'10start':'SELECT 1 AS session_ready\n',
        '12name_udf':"CREATE TEMP FUNCTION likely_name_guard(payload STRING) RETURNS STRING LANGUAGE js AS r'''"+udf+"'''\n"}
    stages.update({p.stem:p.read_text() for p in SHARED.glob('*.sql') if int(p.stem[:2])>=36})
    stages.update({p.stem:p.read_text() for p in REPEAT.glob('*.sql') if int(p.stem[:2])>=20})
    stages.update({p.stem:p.read_text() for p in SQL.glob('*.sql')})
    for name,sql in sorted(stages.items()):
        if int(name[:2])>end:
            continue
        for key,value in refs.items():
            sql=sql.replace(f'__{key.upper()}__',value)
        path=write_sql(ROOT/'sql',name,sql)
        if (ROOT/'results'/f'{name}.json').exists():
            check(any(x['purpose']==name and x['status']=='done' and x['sha256']==digest(path) for x in ledger(ROOT)),
                  'A saved stage differs from its receipt')
        else:
            run(ROOT,prior,path,extra_reads=pins,analysis_limit=ANALYSIS,cumulative_limit=LIMIT,
                storage_reserve=RESERVE,allow_temp_function=True)
    if end<90:
        return
    after=metadata(pins)
    check(before==after,'A published input or frozen evidence reference changed')
    save(ROOT/'inputs-after.json',after)
    billed=sum(int(x['billed'] or 0) for x in ledger(ROOT))
    def size(path):
        return int(show(ref_of(ROOT,path.stem).replace('.',':',1))['numBytes'])
    with ThreadPoolExecutor(max_workers=8) as pool:
        storage_bytes=sum(pool.map(size,(ROOT/'results').glob('*_temp.json')))
    analysis=billed*RATE/TIB
    storage=storage_bytes/GIB*STORAGE_RATE/30
    check(prior+analysis+storage<=LIMIT,'Cumulative budget exceeded')
    save(ROOT/'cost-summary.json',dict(prior_estimated_usd=prior,billed_bytes=billed,
        bigquery_analysis_estimated_usd=analysis,logical_bytes=storage_bytes,
        one_day_temporary_storage_usd=storage,incremental_estimated_usd=analysis+storage,
        cumulative_estimated_usd=prior+analysis+storage,remaining_usd=LIMIT-prior-analysis-storage,
        limit_usd=LIMIT,vertex_ai_calls=0))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--end',type=int,default=99)
    execute(parser.parse_args().end)
