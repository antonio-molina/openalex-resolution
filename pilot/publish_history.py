"""Publish the approved historical archive with read-only checks of both releases."""
import argparse
import json
import os
from pathlib import Path
import subprocess

from .extract import PROJECT, REGION, SOURCE, bq, check
from .match_history import RELEASES
from .publish_2025 import cloud_snapshot, save
from .publish_2026 import WORK_SCHEMA, absent, digest, load_table, log, now, query, read, show
from .publish_history_payload import ANCHOR_FLAGS, ANCHOR_NUMBERS

DEST = 'openalex_resolution_sept26_2014_2024_v1'
SQL = Path(__file__).with_name('publish_history_sql')
FLAGS_SCHEMA = [('published_ref','STRING'),*((k,'INTEGER') for k in ANCHOR_NUMBERS),
                *((k,'BOOLEAN') for k in ANCHOR_FLAGS)]
MANIFEST_SCHEMA = [
    ('release_id','STRING'),('state','STRING'),('validated_at','TIMESTAMP'),('source','STRING'),
    ('source_modified_ms','INTEGER'),('publication_year_start','INTEGER'),('publication_year_end','INTEGER'),
    ('policy','STRING'),('works','INTEGER'),('authorships','INTEGER'),('matched_2025_groups','INTEGER'),
    ('matched_2026_groups','INTEGER'),('proposed_historical_groups','INTEGER'),('flagged_published_groups','INTEGER'),
    ('archive_sha256','STRING'),('hold_archive_sha256','STRING'),('anchor_2025_release','STRING'),
    ('anchor_2025_archive_sha256','STRING'),('anchor_2026_release','STRING'),('anchor_2026_archive_sha256','STRING'),
]
VIEWS = ('authorship_assignments','proposed_author_groups')
BASE_OBJECTS = ('work_versions',*VIEWS,'release_manifest')
ALLOWED_READS = tuple(f'{PROJECT}.{name}.{table}' for name in RELEASES.values()
                      for table in ('proposed_author_groups','release_manifest')) + (
                          f'{PROJECT}.{RELEASES[2025]}.anchor_review',)


def releases_snapshot():
    extra = {2025:'anchor_review',2026:'multiple_orcid_holds'}
    return {str(y):cloud_snapshot(name,(*BASE_OBJECTS,extra[y])) for y,name in RELEASES.items()}


def ledger(root):
    return [json.loads(line) for line in (root/'publication-ledger.jsonl').read_text().splitlines()]


def template_for(stage):
    if stage.startswith('source_'):
        return SQL/'source_metadata.sql'
    if stage in ('anchor_before','anchor_after'):
        return SQL/'anchor_metadata.sql'
    return SQL/f'{stage}.sql'


def verify(root, run, audit):
    for stage, expected in (('verify_shards','expected-shards.json'),
                            ('verify_anchor_shards','expected-anchor-shards.json')):
        actual = {r['shard']:{k:int(v) for k,v in r.items() if k!='shard'} for r in run(stage)}
        check(actual==read(root/expected), f'Archive fingerprint mismatch in {stage}')
    source = run('verify_source_keys')[0]
    check(int(source['errors'])==0 and int(source['works'])==audit['works']
          and int(source['positions'])==sum(audit['statuses'].values()),'Selected source keys differ from review')
    assignments = run('verify_assignments')
    metrics = audit['metrics']
    check({r['disposition']:int(r['occurrences']) for r in assignments}==audit['statuses'],
          'Published dispositions differ from reviewed snapshot')
    for row in assignments:
        published_groups = metrics.get(row['disposition'],{}).get('group_count',0)
        check(int(row['invalid'])==0 and int(row['group_count'])==published_groups, 'Invalid assignment view references')
    groups = run('verify_groups')
    check({r['disposition'] for r in groups}==metrics.keys(),'Missing or unexpected group status')
    for row in groups:
        expected = metrics[row['disposition']]
        check(int(row['invalid'])==0 and int(row['group_count'])==expected['group_count']
              and int(row['occurrences'])==expected['positions'],'Group lineage or count mismatch')
    flags = run('verify_anchors')
    expected_flags = {r['origin_year']:r['flagged_groups'] for r in audit['anchor_holds']}
    check({r['origin_year']:r['flags'] for r in flags}==expected_flags
          and all(r['flags']==r['distinct_flags'] and not int(r['invalid']) for r in flags),
          'A flagged anchor changed or accepted a match')


def load_once(root,name,file,schema,count,cluster=None):
    rows = ledger(root)
    loads = [e for e in rows if e.get('event')=='load_actual' and e.get('stage')==name and not e.get('error')]
    if not loads:
        return load_table(root,name,file,schema,count,cluster,destination=DEST)
    check(len(loads)==1 and loads[0]['rows']==count and not loads[0]['bad_records'],'Unexpected saved load')
    request = next(e for e in rows if e['event']=='load_submitted' and e['job']==loads[0]['job'])
    check(request['payload_sha256']==digest(file),'Saved load used a different payload')
    m = show(f'{PROJECT}:{DEST}.{name}')
    check(m['location']==REGION and m['type']=='TABLE' and int(m['numRows'])==count
          and [(f['name'],f['type'],f['mode']) for f in m['schema']['fields']]
          ==[(n,t,'REQUIRED') for n,t in schema], 'Saved load no longer matches destination')
    return {k:m[k] for k in ('tableReference','location','type','schema','numRows','numBytes')}


def publish(root, reviewed):
    active = subprocess.check_output(['gcloud','auth','list','--filter=status:ACTIVE',
                                       '--format=value(account)'],text=True).strip()
    configured = subprocess.check_output(['gcloud','config','get-value','project'],text=True).strip()
    check(active and configured==PROJECT, 'Unexpected Cloud profile')
    cloud_snapshot(SOURCE, ())
    audit = read(reviewed/'audit.json')
    payload = read(root/'payload-manifest.json')
    receipt = read(reviewed/'archive-receipt.json')
    hold_receipt = read(reviewed/'anchor-review-receipt.json')
    check(audit['verified_local_archive'] and payload['works']==audit['works']
          and payload['positions']==sum(audit['statuses'].values())
          and payload['source_archive_sha256']==receipt['sha256']
          and payload['reviewed_holds_sha256']==hold_receipt['sha256']
          and payload['anchor_flags']==hold_receipt['rows'], 'Unverified historical input')
    for name,file in payload['files'].items():
        local = root/'payload'/name
        check(local.stat().st_size==file['bytes'] and digest(local)==file['sha256'], 'Payload changed')
    (root/'results').mkdir(exist_ok=True)
    (root/'publication-ledger.jsonl').touch()
    rows = ledger(root)
    check({e['job'] for e in rows if e['event'].endswith('_submitted')}
          =={e['job'] for e in rows if e['event'].endswith('_actual')},'Reconcile outstanding jobs before resuming')
    pin = read(root/'expected-source.json')
    anchors = read(root/'expected-releases.json')
    dest = f'{PROJECT}:{DEST}'
    created = any(e['event']=='dataset_created' and e['dataset']==dest for e in rows)
    check(not (root/'release.json').exists(),'Publication is already complete')
    if not created:
        absent(dest)

    def run(stage, dry_only=False):
        template = template_for(stage)
        result = root/'results'/f'{stage}.json'
        if not dry_only and result.exists():
            plans = [e for e in rows if e['event']=='query_plan' and e['stage']==stage]
            check(plans and plans[-1]['query_hash']==digest(template)
                  and any(e['event']=='query_actual' and e['stage']==stage and not e.get('error') for e in rows),
                  'Saved query receipt differs from the publication SQL')
            return read(result)
        return query(root,stage,template,dry_only=dry_only,destination=DEST,
                     prior=audit['cumulative_estimate_usd'],extra_reads=ALLOWED_READS)

    check(run('source_before')==[pin],'Reviewed raw snapshot changed')
    check(run('anchor_before')==anchors,'Reviewed published release changed')
    before_file = root/'anchors-before.json'
    before = releases_snapshot()
    if before_file.exists():
        check(read(before_file)==before,'Published release metadata changed between attempts')
    else:
        save(before_file,before)
    if not created:
        description = ('Reviewed 2014–2024 authorship release with published 2025 and 2026 references. '
                       'Read release_manifest for validation state.')
        made = bq('mk','--dataset','--description='+description,dest)
        check(made.returncode==0,(made.stderr or made.stdout)[-500:])
        log(root,event='dataset_created',dataset=dest,location=REGION)
    cloud_snapshot(DEST, ())
    tables = {}
    tables['work_versions'] = load_once(root,'work_versions',root/'payload/work_versions.json.gz',
                                        WORK_SCHEMA,payload['works'],'work_id')
    tables['anchor_review'] = load_once(root,'anchor_review',root/'payload/anchor_review.jsonl',
                                        FLAGS_SCHEMA,payload['anchor_flags'])
    for name in VIEWS:
        ref = f'{dest}.{name}'
        template = template_for(name)
        saved = next((e for e in rows if e['event']=='view_created' and e['stage']==name),None)
        if saved:
            check(saved['query_hash']==digest(template),'Saved view definition differs from SQL')
        else:
            absent(ref)
            select = run(name,dry_only=True)
            result = bq('mk','--use_legacy_sql=false','--view='+select,ref)
            check(result.returncode==0,(result.stderr or result.stdout)[-500:])
            log(root,event='view_created',stage=name,query_hash=digest(template))
        view = show(ref)
        check(view['type']=='VIEW' and view['location']==REGION and not view['view']['useLegacySql']
              and view['view']['query'].strip()==template.read_text().strip(),'Invalid view definition')
        tables[name] = {k:view[k] for k in ('tableReference','location','type','schema') if k in view}
    verify(root,run,audit)
    check(run('source_after')==[pin],'Raw source changed during publication')
    check(run('anchor_after')==anchors,'Published release marker changed during publication')
    after = releases_snapshot()
    save(root/'anchors-after.json',after)
    check(before==after,'Published release metadata changed during publication')
    sources = {r['release_id']:r['archive_sha256'] for r in anchors}
    metrics = audit['metrics']
    row = dict(release_id=DEST,state='validated',validated_at=now(),
               source=f'{PROJECT}.{SOURCE}.works_raw',source_modified_ms=int(pin['last_modified_time']),
               publication_year_start=2014,publication_year_end=2024,policy='history-orcid-name-cross-year-v1',
               works=payload['works'],authorships=payload['positions'],
               matched_2025_groups=metrics['matched_2025_orcid_name']['group_count'],
               matched_2026_groups=metrics['matched_2026_orcid_name']['group_count'],
               proposed_historical_groups=metrics['proposed_orcid_name']['group_count'],flagged_published_groups=payload['anchor_flags'],
               archive_sha256=payload['source_archive_sha256'],hold_archive_sha256=payload['reviewed_holds_sha256'],
               anchor_2025_release=RELEASES[2025],anchor_2025_archive_sha256=sources[RELEASES[2025]],
               anchor_2026_release=RELEASES[2026],anchor_2026_archive_sha256=sources[RELEASES[2026]])
    marker = root/'payload/release_manifest.jsonl'
    if marker.exists():
        previous = read(marker)
        row['validated_at'] = previous['validated_at']
        check(previous==row,'Pending release marker differs from validated results')
    else:
        marker.write_text(json.dumps(row)+'\n')
    tables['release_manifest'] = load_once(root,'release_manifest',marker,MANIFEST_SCHEMA,1)
    save(root/'output-schema.json',tables)
    save(root/'release.json',dict(dataset=dest,region=REGION,manifest=row))


if __name__=='__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument('run_directory',type=Path)
    parser.add_argument('--reviewed',type=Path,default=Path('reports/pilot-match-2014-2024'))
    args = parser.parse_args()
    publish(args.run_directory,args.reviewed)
