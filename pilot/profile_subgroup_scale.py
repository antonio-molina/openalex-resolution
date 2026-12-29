"""Run the rules-only subgroup draft on the latest validated release under a bounded session."""
import argparse
import csv
import os
from pathlib import Path
import subprocess

from .extract import GIB, HEADER, PROJECT, RATE, REGION, TIB, check, run
from .full_export import temporary_table
from .publish_2026 import digest, read, show
from .publish_replay import write_sql
from .publish_seed_promotions import metadata
from .scope_reconciliation import save

ROOT=Path('reports/profile-subgroups-2014-2026-01')
SQL=Path(__file__).with_name('profile_subgroup_sql')
BASE=Path('reports/publish-cross-id-2014-2026-v1')
SCALE=Path('reports/cross-id-scale-2014-2026-01')
PRIOR=read(Path('reports/shamshirband-fragmentation/cost-summary.json'))['cumulative_estimated_usd']
RESERVE=0.85
LIMIT=150


def sources():
    release=read(BASE/'release.json')['manifest']
    check(release['state']=='validated','Unvalidated release')
    tables={
        'positions':(SCALE,'20positions_temp'),
        'headers':(SCALE,'17headers_temp'),
        'ids':(Path('reports/post-correction-rules-01'),'12corpus_temp'),
    }
    refs={}
    pins={}
    for label,(root,stage) in tables.items():
        ref=temporary_table(read(root/'results'/f'{stage}.json')['job']).replace(':','.',1)
        stored=read(root/'temporary-storage.json')['tables'][stage]
        refs[label]=ref
        pins[ref]={k:stored[k] for k in ('numRows','numBytes','expirationTime')}
    dest=f"{PROJECT}.{release['release_id']}"
    refs['delta']=dest+'.attachment_delta'
    pins[refs['delta']]=read(BASE/'output-schema.json')['attachment_delta']
    return release,refs,pins


def stages(end):
    return {'10start':'SELECT 1 AS session_ready\n'} | {
        p.stem:p.read_text() for p in SQL.glob('*.sql') if int(p.stem[:2])<=end}


def main(end):
    check(subprocess.check_output(['gcloud','config','get-value','project'],text=True).strip()==PROJECT,
          'Unexpected Cloud project')
    release,refs,pins=sources()
    before=metadata(pins)
    (ROOT/'sql').mkdir(mode=0o700,parents=True,exist_ok=True)
    (ROOT/'results').mkdir(mode=0o700,parents=True,exist_ok=True)
    ledger=ROOT/'cost-ledger.csv'
    if not ledger.exists():
        ledger.write_text(HEADER+'\n')
    save(ROOT/'inputs-before.json',before)
    save(ROOT/'budget-plan.json',dict(prior_estimated_usd=PRIOR,cumulative_limit_usd=LIMIT,
         temporary_storage_reserve_usd=RESERVE,region=REGION,vertex_ai_calls=0))
    for stage,sql in sorted(stages(end).items()):
        for label,ref in refs.items():
            sql=sql.replace(f'__{label.upper()}__',ref)
        path=write_sql(ROOT/'sql',stage,sql)
        result=ROOT/'results'/f'{stage}.json'
        if not result.exists():
            run(ROOT,PRIOR,path,extra_reads=pins,analysis_limit=LIMIT-PRIOR-RESERVE,
                cumulative_limit=LIMIT,storage_reserve=RESERVE)
        else:
            with ledger.open() as stream:
                check(any(r['purpose']==stage and r['status']=='done' and r['sha256']==digest(path)
                          for r in csv.DictReader(stream)),'Saved query differs from ledger')
        if stage=='19summary':
            stats=read(result)[0]
            check(int(stats['positions'])==release['authorships']
                and int(stats['provisional'])==release['provisional_bylines']
                and int(stats['held'])>=release['existing_assigned_holds']
                and int(stats['invalid'])==0,'Subgroup membership or DOI audit differs from the release')
        if stage=='19b_scope_audit':
            stats=read(result)[0]
            check(int(stats['eligible_works'])==int(stats['eligible_work_versions'])==release['works']
                and int(stats['active_held'])==release['existing_assigned_holds']
                and int(stats['positions'])==release['authorships'],'Published work scope or active holds differ')
    if end>=20:
        after=metadata(pins)
        check(after==before,'Pinned data changed during the session')
        save(ROOT/'inputs-after.json',after)
        bytes_held=0
        for path in (ROOT/'results').glob('*_temp.json'):
            ref=temporary_table(read(path)['job'])
            bytes_held+=int(show(ref)['numBytes'])
        storage=bytes_held/GIB*0.10/30
        with ledger.open() as stream:
            billed=sum(int(r['billed']) for r in csv.DictReader(stream) if r['billed'])
        analysis=billed*RATE/TIB
        check(storage<=RESERVE and PRIOR+analysis+storage<=LIMIT,'Final storage or cumulative budget exceeded')
        save(ROOT/'cost-summary.json',dict(billed_bytes=billed,analysis_usd=analysis,temporary_logical_bytes=bytes_held,
             one_day_storage_estimated_usd=storage,incremental_estimated_usd=analysis+storage,
             cumulative_estimated_usd=PRIOR+analysis+storage,remaining_usd=LIMIT-PRIOR-analysis-storage,vertex_ai_calls=0))


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--end',type=int,default=22)
    main(parser.parse_args().end)
