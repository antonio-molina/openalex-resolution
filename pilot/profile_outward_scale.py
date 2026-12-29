"""Corpus-wide outward retrieval, competing-profile evaluation, and draft attachment."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess

from .extract import GIB, HEADER, PROJECT, REGION, RATE, SOURCE, TIB, bq, check, run
from .institution_extract import IMPORTER, WORK
from .likely_match_convergence import ROOT as CONTROL, PUBLISHED
from .likely_match_scale import ROOT as FEATURES, SQL as FEATURE_SQL
from .profile_equilibrium import ledger, ref_of
from .profile_outward_merges import ROOT as PILOT
from .provisional_seed_scale_udf import name_source
from .publish_2026 import digest, read, show
from .publish_replay import write_sql
from .publish_seed_promotions import metadata
from .scope_reconciliation import save

ROOT=Path('reports/profile-outward-scale-2014-2026-01')
SQL=Path(__file__).with_name('profile_outward_scale_sql')
KEY_SHARDS=16
PARTS=4
RUN_CAP=186
RESERVE=14


def wire():
    refs={key:ref_of(*spec) for key,spec in {
        'draft':(CONTROL,'45final_temp'),'manual':(CONTROL,'17manual_temp'),'routes':(CONTROL,'44routes_temp'),
        'works':(FEATURES,'11work_context_temp'),'features':(FEATURES,'16positions_temp')}.items()}
    publication=read(PUBLISHED/'release.json')['manifest']
    comparator=read(CONTROL/'summary.json')
    check(publication['state']=='validated' and publication['importer_sha256']==digest(IMPORTER)
          and comparator['baseline']==publication['release_id'] and not comparator['published'],
          'The importer or frozen comparator changed')
    refs.update(raw=WORK,release=f"{PROJECT}.{publication['release_id']}")
    recorded=read(CONTROL/'inputs-after.json')
    pins={ref:{k:v for k,v in obj.items() if k in ('etag','schema','numRows','expirationTime')}
          for ref,obj in recorded.items() if ref==WORK or ref.startswith(refs['release']+'.')}
    for ref in (refs[k] for k in ('draft','manual','routes','works','features')):
        obj=show(ref.replace('.',':',1))
        check(obj['location']==REGION and obj['type']=='TABLE','Unexpected frozen input')
        pins[ref]={k:obj[k] for k in ('etag','schema','numRows','expirationTime')}
    check(int(pins[refs['draft']]['numRows'])==int(pins[refs['features']]['numRows'])==publication['authorships']
          and int(pins[refs['works']]['numRows'])==publication['works'],'The source populations disagree')
    return refs,pins,publication,comparator


def stages(end):
    out={'10start':'SELECT 1 AS session_ready'}
    if end>=16:
        body=name_source()+'\n'+(FEATURE_SQL/'name-guard.js').read_text()
        out['16name_udf']="CREATE TEMP FUNCTION likely_name_guard(payload STRING) RETURNS STRING LANGUAGE js AS r'''"+body+"'''"
    out.update({p.stem:p.read_text() for p in SQL.glob('*.sql') if int(p.stem[:2])<=end})
    for p in SQL.glob('*.template'):
        number,suffix=p.stem.split('_',1)
        if int(number)>end:
            continue
        text=p.read_text()
        width=KEY_SHARDS if '__KEY_SHARD_PAD__' in text or '__KEY_SHARD__' in text else PARTS
        variable='__KEY_SHARD__' if width==KEY_SHARDS else '__PART__'
        for part in range(width):
            union=' UNION ALL '.join(f'SELECT * FROM os_keys_{p:02d} WHERE shard={part}' for p in range(PARTS))
            rendered=text.replace('__KEY_UNION_PARTITION__',union)
            rendered=rendered.replace('__KEY_SHARD_PAD__',f'{part:02d}').replace('__PART_PAD__',f'{part:02d}')
            out[f'{number}p{part:02d}_{suffix}']=rendered.replace(variable,str(part))
    return sorted(out.items())


def main(end=99):
    os.umask(0o077)
    check(subprocess.check_output(['gcloud','config','get-value','project'],text=True).strip()==PROJECT and
          subprocess.check_output(['gcloud','auth','list','--filter=status:ACTIVE','--format=value(account)'],
                                  text=True).strip(),'Unexpected Cloud project or account state')
    probe=bq('show',f'{PROJECT}:{SOURCE}')
    if probe.returncode:
        check('Reauthentication failed' not in probe.stderr+probe.stdout,
              'The Scitility Cloud CLI profile requires interactive reauthentication')
        raise RuntimeError('The authorized BigQuery source metadata is unavailable')
    refs,pins,release,comparator=wire()
    prior_receipt=read(PILOT/'cost-summary.json')
    prior,limit=prior_receipt['cumulative_estimated_usd'],prior_receipt['limit_usd']
    check(prior+RUN_CAP<=limit,'Insufficient cumulative budget for the run cap')
    before=metadata(pins)
    (ROOT/'results').mkdir(parents=True,exist_ok=True)
    (ROOT/'sql').mkdir(exist_ok=True)
    if not (ROOT/'cost-ledger.csv').exists():
        (ROOT/'cost-ledger.csv').write_text(HEADER+'\n')
    pinned=ROOT/'inputs-before.json'
    if pinned.exists():
        check(read(pinned)==before,'A frozen input changed since the preceding attempt')
    else:
        save(pinned,before)
    save(ROOT/'budget-plan.json',dict(budget_id=prior_receipt['budget_id'],prior_usd=prior,cumulative_limit_usd=limit,
         run_cap_usd=RUN_CAP,analysis_cap_usd=RUN_CAP-RESERVE,storage_reserve_usd=RESERVE,ai_calls=0,
         baseline=release['release_id'],comparator_sha256=digest(CONTROL/'summary.json')))
    ctx=refs|{
        'key_union':' UNION ALL '.join(f'SELECT * FROM os_keys_{p:02d}' for p in range(PARTS)),
        'candidates_union':' UNION ALL '.join(f'SELECT * FROM os_edges_{p:02d}' for p in range(KEY_SHARDS)),
        'merge_proof_union':' UNION ALL '.join(f'SELECT * FROM os_merge_proof_{p:02d}' for p in range(KEY_SHARDS)),
    }
    for name,sql in stages(end):
        for key,val in ctx.items():
            sql=sql.replace(f'__{key.upper()}__',val)
        path=write_sql(ROOT/'sql',name,sql)
        result=ROOT/'results'/f'{name}.json'
        if result.exists():
            check(any(x['purpose']==name and x['status']=='done' and x['sha256']==digest(path) for x in ledger(ROOT)),
                  'Result does not have a matching SQL receipt')
        else:
            run(ROOT,prior,path,extra_reads=pins,analysis_limit=RUN_CAP-RESERVE,cumulative_limit=limit,
                storage_reserve=RESERVE,allow_temp_function=True)
        if name=='14scope':
            r={k:int(v) for k,v in read(result)[0].items()}
            check(r['positions']==release['authorships'] and r['provisional']==comparator['census']['provisional_bylines']
                  and r['established']==release['authorships']-r['provisional'] and r['held']==0,
                  'Corpus or comparator scope changed')
    if end<90:
        return
    after=metadata(pins)
    check(after==before,'Pinned cloud inputs changed')
    save(ROOT/'inputs-after.json',after)
    billed=sum(int(x['billed'] or 0) for x in ledger(ROOT))
    def size(path):
        return int(show(ref_of(ROOT,path.stem).replace('.',':',1))['numBytes'])
    with ThreadPoolExecutor(max_workers=10) as pool:
        storage_bytes=sum(pool.map(size,(ROOT/'results').glob('*_temp.json')))
    analysis=billed*RATE/TIB
    storage=storage_bytes/GIB*.10/30
    check(analysis+storage<=RUN_CAP,'Run cap exceeded')
    save(ROOT/'cost-summary.json',dict(budget_id=prior_receipt['budget_id'],prior_estimated_usd=prior,
        billed_bytes=billed,bigquery_analysis_estimated_usd=analysis,one_day_temporary_storage_usd=storage,
        temporary_logical_bytes=storage_bytes,incremental_estimated_usd=analysis+storage,
        cumulative_estimated_usd=prior+analysis+storage,remaining_usd=limit-prior-analysis-storage,
        limit_usd=limit,vertex_ai_calls=0))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--end',type=int,default=99)
    main(parser.parse_args().end)
