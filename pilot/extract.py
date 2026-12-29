"""Serial BigQuery pilot. Only reviewed numbered SQL in pilot/sql is accepted."""
from .budget import CUMULATIVE_LIMIT_USD
import argparse
import csv
import datetime
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess
import uuid

PROJECT = 'singular-ally-404614'
REGION = 'europe-west2'
SOURCE = 'openalex_sept26'
RATE = 16
GIB = 2**30
TIB = 2**40
SQL = Path(__file__).with_name('sql')
HEADER = 'run,phase,time,project,location,source,purpose,path,sha256,job,status,dry_bytes,cap,processed,billed,slot_ms,model,rate_usd_tib,estimate_usd,cumulative_usd,reserve_usd,notes'


def check(ok, message):
    if not ok:
        raise RuntimeError(message)


def bq(*args):
    return subprocess.run(['bq', '--quiet', '--project_id='+PROJECT, '--location='+REGION,
                           '--format=json', *args], capture_output=True, text=True)


def statement(path, *, extra_reads=(), allow_temp_function=False):
    sql = path.read_text().strip().removesuffix(';')
    if allow_temp_function and path.stem.endswith('_udf'):
        prefix, separator, body = sql.partition(" AS r'''")
        check(separator and body.endswith("'''") and "'''" not in body[:-3]
              and re.fullmatch(r'CREATE TEMP FUNCTION [a-z_0-9]+\([A-Za-z0-9_,<> ()\n]+\)\s+RETURNS '
                               r'[A-Za-z0-9_,<> ()\n]+ LANGUAGE js',prefix),
              'Only one session-scoped JavaScript function is allowed')
        return True,sql,sql
    temp = path.stem.endswith('_temp')
    body = sql
    if temp:
        match = re.fullmatch(r'CREATE TEMP TABLE [a-z_0-9]+'
                             r'(?:\nPARTITION BY RANGE_BUCKET\(shard, GENERATE_ARRAY\(0, [0-9]+, 1\)\))?'
                             r' AS\n(.+)', sql, re.S)
        check(match, 'Expected one temporary table')
        body = match[1]
    check(';' not in sql and re.match(r'(SELECT|WITH)\s', body), 'Expected a single SELECT')
    allowed = {f'{PROJECT}.{SOURCE}.{t}' for t in ('works_raw','institutions_raw','__TABLES__')}
    if path.parent.name=='year_sql':
        allowed.update(f'{PROJECT}.openalex_resolution_sept26_2026_v1.{t}' for t in
                       ('work_versions','release_manifest','authorship_assignments','proposed_author_groups'))
    if path.parent.name=='history_sql':
        allowed.update(f'{PROJECT}.openalex_resolution_sept26_{year}_v1.{table}'
                       for year in (2025,2026) for table in ('work_versions','release_manifest'))
        allowed.update({f'{PROJECT}.openalex_resolution_sept26_2025_v1.anchor_review',
                        f'{PROJECT}.openalex_resolution_sept26_2026_v1.multiple_orcid_holds'})
    if path.parent.name=='profile_sql':
        allowed.update(f'{PROJECT}.openalex_resolution_sept26_{part}_v1.{table}'
                       for part in ('2014_2024','2025','2026') for table in ('work_versions','release_manifest'))
        allowed.update({f'{PROJECT}.openalex_resolution_sept26_{part}_v1.anchor_review'
                        for part in ('2014_2024','2025')})
        allowed.add(f'{PROJECT}.openalex_resolution_sept26_2026_v1.multiple_orcid_holds')
    if path.parent.name=='institution_scale_sql':
        allowed.update(f'{PROJECT}.openalex_resolution_sept26_profiles_2014_2026_v1.{t}'
                       for t in ('work_versions','release_manifest','group_profiles','multiple_orcid_holds'))
        allowed.add(f'{PROJECT}.scitility_sept26.all_retractions')
    if path.parent.name in ('rules_only_sql','missing_orcid_scale_sql'):
        allowed.update(f'{PROJECT}.openalex_resolution_sept26_replay_2014_2026_v1.{t}'
                       for t in ('work_versions','group_profiles','multiple_orcid_holds','release_manifest',
                                 'profile_institutions','affiliation_decisions','authorship_assignments','author_profiles'))
        allowed.add(f'{PROJECT}.scitility_sept26.all_retractions')
    if path.parent.name=='missing_orcid_scale_sql':
        allowed.update(f'{PROJECT}.openalex_resolution_sept26_orcid_2014_2026_v1.{t}'
                       for t in ('authorship_assignments','author_profiles','group_profiles','release_manifest',
                                 'multiple_orcid_holds'))
    if path.parent.name=='seed_affiliation_sql':
        allowed.update(f'{PROJECT}.openalex_resolution_sept26_missing_orcid_2014_2026_v1.{t}'
                       for t in ('authorship_assignments','group_profiles','release_manifest','multiple_orcid_holds'))
    allowed.update(extra_reads)
    check(set(re.findall(r'`([^`]+)`', sql)) <= allowed, 'Unexpected source')
    return temp, sql, body


def budget(dry, spent, prior, *, analysis_limit=15, cumulative_limit=CUMULATIVE_LIMIT_USD, minimum_cap=64*2**20,
           storage_reserve=4):
    cap = min(100*GIB, max(minimum_cap, math.ceil(dry*1.03)+32*2**20))
    return cap, dry <= cap and spent+cap*RATE/TIB <= min(analysis_limit, cumulative_limit-prior-storage_reserve)


def run(root, prior, path, *, extra_reads=(), analysis_limit=15, cumulative_limit=CUMULATIVE_LIMIT_USD,
        minimum_cap=64*2**20, allow_temp_function=False, storage_reserve=4):
    key = path.stem
    temp, sql, body = statement(path,extra_reads=extra_reads,allow_temp_function=allow_temp_function)
    ledger = root/'cost-ledger.csv'
    session = root/'.session'
    dest = root/'results'/(key+'.json')
    with ledger.open() as f:
        rows = list(csv.DictReader(f))
    spent = float(rows[-1]['cumulative_usd']) if rows else 0
    check(not rows or rows[-1]['status'] not in ('submitted','unknown'), 'Reconcile outstanding job')
    check(not dest.exists(), 'Refusing to overwrite results')
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    job = dry = cap = processed = billed = slot = estimate = ''

    def log(status, note):
        with ledger.open('a') as f:
            csv.writer(f).writerow([root.name,1,datetime.datetime.now(datetime.timezone.utc).isoformat(),
                PROJECT, REGION, SOURCE, key, path, digest, job, status, dry, cap, processed, billed,
                slot, 'on-demand planning', RATE, estimate, spent, storage_reserve, note])
        print(key, status, dry, billed, note[:180], flush=True)

    args = ['query','--use_legacy_sql=false']
    if int(key[:2]) > 10 or key.startswith('10w_'):
        args.append('--session_id='+session.read_text())
    plan = bq(*args,'--dry_run=true',body)
    out = plan.stdout+plan.stderr
    match = re.search(r'(\d+) bytes',out) or re.search(r'"totalBytesProcessed"\s*:\s*"?(\d+)',out)
    if plan.returncode or not match:
        log('dry error',out[:450])
        raise SystemExit(1)
    dry = int(match[1])
    cap, allowed = budget(dry,spent,prior,analysis_limit=analysis_limit,cumulative_limit=cumulative_limit,
                          minimum_cap=minimum_cap,storage_reserve=storage_reserve)
    estimate = max(dry,10*2**20)*RATE/TIB
    if not allowed:
        log('blocked','bytes or cumulative gate')
        raise SystemExit(1)
    log('plan',f'maximum USD {cap*RATE/TIB}')
    if key=='10start':
        check(not session.exists(),'session already exists')
        args.append('--create_session=true')
    job = 'oap_'+uuid.uuid4().hex
    log('submitted','pending reconciliation')
    res = bq('--job_id='+job,*args,'--maximum_bytes_billed='+str(cap),'--max_rows=20000',sql)
    shown = bq('show','-j',job)
    if shown.returncode:
        log('unknown','job lookup failed')
        raise SystemExit(1)
    info = json.loads(shown.stdout)
    stats = info['statistics']
    details = stats['query']
    processed = details.get('totalBytesProcessed',0)
    billed = details.get('totalBytesBilled',0)
    slot = details.get('totalSlotMs',stats.get('totalSlotMs',''))
    estimate = int(billed)*RATE/TIB
    spent += estimate
    reserved = stats.get('reservation_id') or stats.get('reservationId') or stats.get('edition')
    note = f"cache={details.get('cacheHit')} reservation={reserved}"
    if res.returncode or info['status'].get('errorResult'):
        log('error',note+' '+str(info['status'].get('errorResult',{}))[:300])
        raise SystemExit(1)
    log('done',note)
    check(reserved in (None,'unreserved'), 'Check pricing mode before continuing')
    if key=='10start':
        session.write_text(stats['sessionInfo']['sessionId'])
    if temp or key=='10start':
        data = {'job':job,'statement':details['statementType']}
    else:
        data = json.JSONDecoder().raw_decode(res.stdout.lstrip())[0]
        check(len(data)<20000,'Potential result truncation')
    dest.write_text(json.dumps(data,ensure_ascii=False,indent=2))
    if key=='18blocks':
        check(0<len(data)<=124 and all(0<int(x['n'])<=160 for x in data),'Panel exceeds small-pilot limits')
        check(sum(int(x['n']) for x in data)<=4000, 'Sample exceeds pilot limit')
    if key=='01metadata':
        check(len(data)==2,'Missing source')
    if key=='25audit':
        check(int(data[0]['errors'])==0,'Version arrays do not align')
    if key=='26metadata':
        check(data==json.loads((root/'results/01metadata.json').read_text()),'Source changed')
    if key in ('13check','16validate'):
        check(int(data[0]['invalid'])==int(data[0].get('missing_keys',0))==0,'Invalid versions')
    if key=='16validate':
        expected = json.loads((root/'results/13check.json').read_text())[0]['positions']
        check(data[0]['occurrences']==expected,'Occurrence count mismatch')


if __name__=='__main__':
    import os
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument('run_id')
    parser.add_argument('--prior',type=float,required=True)
    parser.add_argument('--start',type=int,default=1)
    parser.add_argument('--end',type=int,default=99)
    opts = parser.parse_args()
    check(re.fullmatch(r'pilot-[a-z0-9-]+',opts.run_id) and 0<=opts.prior<CUMULATIVE_LIMIT_USD-4,'Invalid run or costs')
    configured = subprocess.check_output(['gcloud','config','get-value','project'],text=True).strip()
    check(configured==PROJECT,'Unexpected project')
    metadata = json.loads(bq('show',PROJECT+':'+SOURCE).stdout)
    check(metadata['location']==REGION and metadata['datasetReference']==
          {'projectId':PROJECT,'datasetId':SOURCE},'Unexpected source')
    root = Path('reports')/opts.run_id
    check(opts.start<=opts.end, 'Invalid stage range')
    (root/'results').mkdir(exist_ok=True,parents=True)
    ledger = root/'cost-ledger.csv'
    if not ledger.exists():
        ledger.write_text(HEADER+'\n')
    settings = root/'settings.json'
    config = dict(prior=opts.prior,project=PROJECT,region=REGION,source=SOURCE,rate=RATE)
    if settings.exists():
        check(json.loads(settings.read_text())==config,'Run parameters changed')
    else:
        settings.write_text(json.dumps(config,indent=2))
    for path in sorted(SQL.glob('[0-9][0-9]*.sql')):
        if opts.start<=int(path.name[:2])<=opts.end:
            if path.stem=='17blocks_temp' and (root/path.name).exists():
                path = root/path.name
            run(root,opts.prior,path)
