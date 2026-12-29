"""Publish the verified 2026 pilot into a new dataset with a final readiness record."""
import argparse
import datetime as dt
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import uuid

from .budget import CUMULATIVE_LIMIT_USD
from .extract import PROJECT,REGION,SOURCE,RATE,TIB,GIB,bq,check

DEST = 'openalex_resolution_sept26_2026_v1'
SQL = Path(__file__).with_name('publish_sql')
PRIOR = 34.78
ANALYSIS_LIMIT = 8
RESERVE = 4
WORK_SCHEMA = [('work_id','STRING'),('source_updated_at','TIMESTAMP'),('dispositions','STRING'),('group_refs_hex','STRING')]
HOLD_SCHEMA = [('case_id','STRING'),('side','STRING'),('work_id','STRING'),
               ('source_updated_at','TIMESTAMP'),('author_offset','INTEGER'),('review_status','STRING')]
MANIFEST_SCHEMA = [('release_id','STRING'),('state','STRING'),('validated_at','TIMESTAMP'),
                   ('source','STRING'),('source_modified_ms','INTEGER'),('policy','STRING'),
                   ('works','INTEGER'),('authorships','INTEGER'),('proposed_groups','INTEGER'),
                   ('held_cases','INTEGER'),('archive_sha256','STRING')]


def read(path):
    return json.loads(path.read_text())


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def parse(result):
    check(result.returncode==0,(result.stderr or result.stdout)[-500:])
    return json.JSONDecoder().raw_decode(result.stdout.lstrip())[0]


def show(ref):
    return parse(bq('show',ref))


def absent(ref):
    outcome = bq('show',ref)
    check(outcome.returncode!=0 and 'Not found' in outcome.stdout+outcome.stderr,
          'Existing object or unavailable metadata: '+ref)


def log(root, **fields):
    with (root/'publication-ledger.jsonl').open('a') as f:
        f.write(json.dumps(dict(time=now(),**fields),sort_keys=True)+'\n')
    print({k:v for k,v in fields.items() if k not in ('error','checks')},flush=True)


def budget(root, plan, *, prior=PRIOR, analysis_limit=ANALYSIS_LIMIT, cumulative_limit=CUMULATIVE_LIMIT_USD,
           reserve=RESERVE):
    history = [json.loads(x) for x in (root/'publication-ledger.jsonl').read_text().splitlines()]
    accounted = {e['job'] for e in history if e.get('event')=='query_actual'}
    submitted = {e['job'] for e in history if e.get('event')=='query_submitted'}
    check(submitted<=accounted,'Unreconciled query')
    spent = sum(e['billed_bytes'] for e in history if e.get('event')=='query_actual')*RATE/TIB
    cap = min(100*GIB,max(64*2**20,math.ceil(plan*1.04)+32*2**20))
    check(plan<=cap and spent+cap*RATE/TIB<=min(analysis_limit,cumulative_limit-prior-reserve),'Analysis budget gate')
    return cap


def query(root, stage, template, dry_only=False, *, destination=DEST, prior=PRIOR, extra_reads=(), write_table=None,
          analysis_limit=ANALYSIS_LIMIT, cumulative_limit=CUMULATIVE_LIMIT_USD, reserve=RESERVE):
    sql = template.read_text().strip()
    assert sql.startswith(('SELECT ','WITH ')) and ';' not in sql
    refs = re.findall(r'`([^`]+)`',sql)
    check(all(ref.startswith(f'{PROJECT}.{destination}.') or ref in extra_reads or ref in {
        f'{PROJECT}.{SOURCE}.works_raw',f'{PROJECT}.{SOURCE}.__TABLES__'} for ref in refs),'Unexpected SQL input')
    args = ['query','--use_legacy_sql=false']
    dry = bq(*args,'--dry_run=true',sql)
    out = dry.stdout+dry.stderr
    match = re.search(r'(\d+) bytes',out) or re.search(r'"totalBytesProcessed"\s*:\s*"?(\d+)',out)
    if dry.returncode or not match:
        log(root,event='dry_error',stage=stage,query_hash=digest(template),error=out[-600:])
        raise RuntimeError(f'{stage} failed dry run')
    estimate = int(match[1])
    cap = budget(root,estimate,prior=prior,analysis_limit=analysis_limit,cumulative_limit=cumulative_limit,reserve=reserve)
    log(root,event='query_plan',stage=stage,query_hash=digest(template),dry_bytes=estimate,cap=cap,
        maximum_usd=cap*RATE/TIB)
    if dry_only:
        return sql
    job = 'oapub_'+uuid.uuid4().hex
    output = []
    if write_table is not None:
        check(re.fullmatch(r'[a-z][a-z0-9_]*',write_table) is not None, 'Invalid publication table')
        output = [f'--destination_table={PROJECT}:{destination}.{write_table}','--noreplace','--noappend_table']
    log(root,event='query_submitted',stage=stage,job=job)
    response = bq('--job_id='+job,*args,'--maximum_bytes_billed='+str(cap),
                  '--max_rows='+('0' if output else '2000'),*output,sql)
    info = parse(bq('show','-j',job))
    stats = info['statistics']
    q = stats.get('query',{})
    billed = int(q.get('totalBytesBilled',0))
    log(root,event='query_actual',stage=stage,job=job,billed_bytes=billed,
        processed_bytes=int(q.get('totalBytesProcessed',0)),slot_ms=int(q.get('totalSlotMs',0)),
        estimated_usd=billed*RATE/TIB,reservation=stats.get('reservation_id') or stats.get('reservationId') or stats.get('edition'),
        error=info['status'].get('errorResult'))
    check(not info['status'].get('errorResult'),'Validation job failed')
    check(all(stats.get(k) in (None,'unreserved') for k in ('reservation_id','reservationId','edition')),'Unexpected pricing mode')
    if output:
        config = info['configuration']['query']
        expected = dict(projectId=PROJECT,datasetId=destination,tableId=write_table)
        check(response.returncode==0 and config['destinationTable']==expected
              and config.get('writeDisposition') in (None,'WRITE_EMPTY'), 'Unexpected publication write configuration')
        data = dict(job=job,table=expected)
    else:
        data = parse(response)
    (root/'results'/f'{stage}.json').write_text(json.dumps(data,indent=2)+'\n')
    return data


def schema_file(path, pairs):
    path.write_text(json.dumps([dict(name=n,type=t,mode='REQUIRED') for n,t in pairs],indent=2))


def load_table(root,name,payload,pairs,count,cluster=None,*,destination=DEST):
    ref = f'{PROJECT}:{destination}.{name}'
    absent(ref)
    schema = root/f'{name}-schema.json'
    schema_file(schema,pairs)
    job = 'oapubload_'+uuid.uuid4().hex
    args = [] if cluster is None else ['--clustering_fields='+cluster]
    log(root,event='load_submitted',stage=name,job=job,rows=count,payload_sha256=digest(payload))
    outcome = bq('--job_id='+job,'load','--source_format=NEWLINE_DELIMITED_JSON','--noreplace',
                 '--max_bad_records=0',*args,ref,str(payload),str(schema))
    info = parse(bq('show','-j',job))
    stats = info['statistics'].get('load',{})
    job_destination = info['configuration']['load']['destinationTable']
    check(job_destination==dict(projectId=PROJECT,datasetId=destination,tableId=name),'Unexpected load destination')
    log(root,event='load_actual',stage=name,job=job,rows=int(stats.get('outputRows',0)),
        input_bytes=int(stats.get('inputFileBytes',0)),bad_records=int(stats.get('badRecords',0)),
        error=info['status'].get('errorResult'),estimated_batch_usd=0)
    check(outcome.returncode==0 and not info['status'].get('errorResult')
          and int(stats.get('outputRows',0))==count and not int(stats.get('badRecords',0)),
          'Load failed or did not match expected count')
    metadata = show(ref)
    check(metadata['location']==REGION and int(metadata['numRows'])==count,'Loaded table metadata mismatch')
    schema_names = [(x['name'],x['type'],x['mode']) for x in metadata['schema']['fields']]
    check(schema_names==[(n,t,'REQUIRED') for n,t in pairs],'Released schema mismatch')
    return {k:metadata[k] for k in ('tableReference','location','type','schema','numRows','numBytes')}


def verify(root, full):
    def run(name):
        return query(root,name,SQL/f'{name}.sql')

    shards = {r['shard']:{k:int(v) for k,v in r.items() if k!='shard'} for r in run('verify_shards')}
    check(shards==read(root/'expected-shards.json'),'Cloud payload differs from the reviewed archive')
    stats = run('verify_source_keys')[0]
    check(int(stats['errors'])==0 and int(stats['works'])==full['works'] and
          int(stats['positions'])==sum(full['statuses'].values()),'Source key mismatch')
    counts = run('verify_assignments')
    check({r['disposition']:int(r['occurrences']) for r in counts}==full['statuses'],
          'Published dispositions differ from reviewed snapshot')
    group = run('verify_groups')[0]
    metrics = full['metrics']
    check(int(group['invalid'])==0 and int(group['group_count'])==int(metrics['group_count']) and
          int(group['occurrences'])==int(metrics['positions']),'Group validation failed')
    holds = run('verify_holds')
    check(len(holds)==4 and all(int(x['endpoints'])==int(x['matched'])==int(x['distinct_proposals'])==2
                               and int(x['wrong_status'])==0 for x in holds),'An ORCID hold changed')


def publish(root, pilot):
    active = subprocess.check_output(['gcloud','auth','list','--filter=status:ACTIVE',
                                       '--format=value(account)'],text=True).strip()
    configured = subprocess.check_output(['gcloud','config','get-value','project'],text=True).strip()
    check(active and configured==PROJECT,'Unexpected Cloud profile')
    src = show(f'{PROJECT}:{SOURCE}')
    check(src['datasetReference']==dict(projectId=PROJECT,datasetId=SOURCE) and src['location']==REGION,'Unexpected source')
    dest = f'{PROJECT}:{DEST}'
    absent(dest)
    payload = read(root/'payload-manifest.json')
    full = read(pilot/'audit.json')
    check(full['verified_local_archive'] and payload['works']==full['works']
          and payload['positions']==sum(full['statuses'].values()),'Unverified pilot input')
    for name,file in payload['files'].items():
        local = root/'payload'/name
        check(local.stat().st_size==file['bytes'] and digest(local)==file['sha256'],'Payload changed')
    (root/'results').mkdir(exist_ok=True)
    (root/'publication-ledger.jsonl').touch()
    pin = read(root/'expected-source.json')
    check(query(root,'source_before',SQL/'source_metadata.sql')==[pin],'Reviewed snapshot changed')
    description = 'Private reviewed 2026 pilot release. Latest source versions and unresolved authorships preserved as references. Read release_manifest for validation state.'
    made = bq('mk','--dataset','--description='+description,dest)
    check(made.returncode==0,(made.stderr or made.stdout)[-400:])
    location = show(dest)
    check(location['datasetReference']==dict(projectId=PROJECT,datasetId=DEST) and location['location']==REGION,
          'Created destination mismatch')
    log(root,event='dataset_created',dataset=dest,location=REGION)
    tables = {}
    tables['work_versions'] = load_table(root,'work_versions',root/'payload/work_versions.json.gz',
                                        WORK_SCHEMA,full['works'],'work_id')
    tables['multiple_orcid_holds'] = load_table(root,'multiple_orcid_holds',root/'payload/multiple_orcid_holds.jsonl',
                                              HOLD_SCHEMA,8)
    for name in ('authorship_assignments','proposed_author_groups'):
        ref = f'{dest}.{name}'
        absent(ref)
        select = query(root,name,SQL/f'{name}.sql',dry_only=True)
        created = bq('mk','--use_legacy_sql=false','--view='+select,ref)
        check(created.returncode==0,(created.stderr or created.stdout)[-500:])
        view = show(ref)
        check(view['type']=='VIEW' and view['location']==REGION and not view['view']['useLegacySql'],'Invalid view')
        tables[name] = {k:view[k] for k in ('tableReference','location','type','schema') if k in view}
        log(root,event='view_created',stage=name,query_hash=digest(SQL/f'{name}.sql'))
    verify(root,full)
    check(query(root,'source_after',SQL/'source_metadata.sql')==[pin],'Source changed during publication')
    row = dict(release_id=DEST,state='validated',validated_at=now(),
               source=f'{PROJECT}.{SOURCE}.works_raw',source_modified_ms=int(pin['last_modified_time']),
               policy='2026-pilot-v2',works=payload['works'],authorships=payload['positions'],
               proposed_groups=int(full['metrics']['group_count']),held_cases=4,
               archive_sha256=payload['source_archive_sha256'])
    (root/'payload/release_manifest.jsonl').write_text(json.dumps(row)+'\n')
    tables['release_manifest'] = load_table(root,'release_manifest',root/'payload/release_manifest.jsonl',MANIFEST_SCHEMA,1)
    (root/'output-schema.json').write_text(json.dumps(tables,indent=2)+'\n')
    (root/'release.json').write_text(json.dumps(dict(dataset=dest,region=REGION,manifest=row),indent=2)+'\n')


if __name__=='__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument('run_directory',type=Path)
    parser.add_argument('--pilot',type=Path,default=Path('reports/pilot-full-2026'))
    opt=parser.parse_args()
    publish(opt.run_directory,opt.pilot)
