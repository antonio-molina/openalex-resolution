"""Publish the approved consolidated profiles with version-pinned authorship views."""
import argparse
import json
import os
from pathlib import Path
import subprocess

from .consolidate_profiles import ROOT, published, release_fingerprint, result, snapshot
from .extract import PROJECT, REGION, SOURCE, bq, check
from .publish_2025 import cloud_snapshot, save
from .publish_2026 import absent, digest, load_table, log, now, query, read, show
from .publish_profiles_payload import DEST, PROFILE_SCHEMA, RUN

SQL = Path(__file__).with_name('publish_profiles_sql')
VIEWS = ('work_versions','multiple_orcid_holds','profile_hold_events','case_profile_holds',
         'authorship_assignments','standalone_authorships','author_profiles')
ANCHOR_TABLES = ('work_versions','authorship_assignments','release_manifest','anchor_review','multiple_orcid_holds')
MANIFEST_SCHEMA = [
    ('release_id','STRING'),('state','STRING'),('validated_at','TIMESTAMP'),('source','STRING'),
    ('source_modified_ms','INTEGER'),('publication_year_start','INTEGER'),('publication_year_end','INTEGER'),
    ('catalog_sha256','STRING'),('works','INTEGER'),('authorships','INTEGER'),('grouped_profiles','INTEGER'),
    ('grouped_authorships','INTEGER'),('standalone_authorships','INTEGER'),('held_group_profiles','INTEGER'),
    ('anchor_2014_2024_release','STRING'),('anchor_2014_2024_sha256','STRING'),('anchor_2025_release','STRING'),
    ('anchor_2025_sha256','STRING'),('anchor_2026_release','STRING'),('anchor_2026_sha256','STRING'),
]


def entries(root):
    return [json.loads(line) for line in (root/'publication-ledger.jsonl').read_text().splitlines()]


def template_for(stage):
    name = {'source_before':'source_metadata','source_after':'source_metadata',
            'anchor_before':'anchor_metadata','anchor_after':'anchor_metadata'}.get(stage,stage)
    return SQL/f'{name}.sql'


def verify(run, review, approved):
    check(run('verify_work_shards')==result(review,'12work_shards'),'Published work view differs from reviewed fingerprints')
    expected_profiles = {r['shard']:r for r in result(review,'28profile_shards')}
    check({r['shard']:r for r in run('verify_profile_shards')}==expected_profiles,'Loaded profiles differ from approved fingerprints')
    expected_positions = {(int(y),s):n for y,vals in read(review/'assignment-copy-receipt.json')['statuses'].items()
                          for s,n in vals.items()}
    got = run('verify_assignments')
    check({(int(r['slice_end']),r['disposition']):int(r['positions']) for r in got}==expected_positions
          and all(not int(r['errors']) for r in got)
          and sum(int(r['case_overrides']) for r in got)==approved['standalone_case_overrides'],
          'Published position dispositions or case overrides differ from review')
    group = run('verify_memberships')[0]
    check(not int(group['errors']) and int(group['group_count'])==approved['grouped_profiles']
          and int(group['grouped_authorships'])==approved['grouped_authorships'],'Published group memberships differ')
    holds = {k:int(v) for k,v in run('verify_holds')[0].items()}
    reference = approved['hold_counts']
    check(not holds['errors'] and holds['held_profiles']==approved['held_group_profiles']
          and holds['flagged_refs']==reference['flagged_profiles']
          and all(holds[k]==reference[k] for k in ('prior_2025_flags','historical_flags','held_cases','held_endpoints',
                                                    'grouped_case_endpoints','case_held_group_refs')),
          'Published case or profile holds differ')
    totals = {k:int(v) for k,v in run('verify_totals')[0].items()}
    check(totals==dict(profiles=approved['consolidated_profile_refs'],authorships=approved['authorships'],
                       standalone=approved['standalone_authorships'],
                       standalone_held=approved['held_authorships']+approved['standalone_case_overrides'],
                       standalone_unresolved=approved['unresolved_authorships']-approved['standalone_case_overrides'],
                       shared_held=approved['held_group_profiles']),'Combined profile view differs from review')


def check_artifact(root,name,path,schema,count,previous,cluster=None,*,destination=DEST):
    completed = [e for e in previous if e['event']=='load_actual' and e['stage']==name and not e.get('error')]
    if not completed:
        return load_table(root,name,path,schema,count,cluster,destination=destination)
    check(len(completed)==1 and completed[0]['rows']==count and not completed[0]['bad_records'],
          'Existing load receipt differs from expected size')
    request = next(e for e in previous if e['event']=='load_submitted' and e['job']==completed[0]['job'])
    check(request['payload_sha256']==digest(path),'Existing table was loaded from a different payload')
    obj = show(f'{PROJECT}:{destination}.{name}')
    check(obj['location']==REGION and obj['type']=='TABLE' and int(obj['numRows'])==count
          and [(f['name'],f['type'],f['mode']) for f in obj['schema']['fields']]
          ==[(n,t,'REQUIRED') for n,t in schema],'Existing table does not match the reviewed contract')
    return {k:obj[k] for k in ('tableReference','location','type','schema','numRows','numBytes')}


def publish(root,review):
    active = subprocess.check_output(['gcloud','auth','list','--filter=status:ACTIVE',
                                       '--format=value(account)'],text=True).strip()
    configured = subprocess.check_output(['gcloud','config','get-value','project'],text=True).strip()
    check(active and configured==PROJECT,'Unexpected active configuration')
    cloud_snapshot(SOURCE,())
    approved = read(review/'audit.json')
    payload = read(root/'payload-manifest.json')
    ref = f'{PROJECT}:{DEST}'
    file = root/'payload'/payload['file']
    check(payload['source_catalog_sha256']==approved['review_catalog']['sha256']
          and payload['rows']==approved['grouped_profiles'] and file.stat().st_size==payload['bytes']
          and digest(file)==payload['sha256'],'Unverified group profile payload')
    (root/'results').mkdir(exist_ok=True)
    (root/'publication-ledger.jsonl').touch()
    previous = entries(root)
    check({e['job'] for e in previous if e['event'].endswith('_submitted')}
          =={e['job'] for e in previous if e['event'].endswith('_actual')},'Reconcile outstanding jobs before resuming')
    created = any(e['event']=='dataset_created' and e['dataset']==ref for e in previous)
    check(not (root/'release.json').exists(),'Publication is already complete')
    if not created:
        absent(ref)
    anchors = published(review)
    anchor_reads = tuple(f'{PROJECT}.{r["release_id"]}.{table}' for r in anchors.values() for table in ANCHOR_TABLES)

    def run(stage,dry_only=False):
        template = template_for(stage)
        receipt = root/'results'/f'{stage}.json'
        if receipt.exists() and not dry_only:
            plans = [e for e in previous if e['event']=='query_plan' and e['stage']==stage]
            check(plans and plans[-1]['query_hash']==digest(template)
                  and any(e['event']=='query_actual' and e['stage']==stage and not e.get('error') for e in previous),
                  'Saved result differs from the publication SQL')
            return read(receipt)
        return query(root,stage,template,dry_only=dry_only,destination=DEST,
                     prior=approved['cumulative_estimate_usd'],extra_reads=anchor_reads)

    source = result(review,'39metadata')
    expected_anchors = result(review,'39releases')
    check(run('source_before')==source and run('anchor_before')==expected_anchors,
          'Existing source or releases differ from the approved review')
    before = snapshot(anchors)
    check(release_fingerprint(before)==release_fingerprint(read(review/'releases-after.json')),
          'Release metadata differs from approved consolidation inputs')
    save(root/'anchors-before.json',before)
    if not created:
        description = 'Approved 2014–2026 OpenAlex consolidated author profiles with version-pinned authorship views and holds.'
        made = bq('mk','--dataset','--description='+description,ref)
        check(made.returncode==0,(made.stderr or made.stdout)[-500:])
        log(root,event='dataset_created',dataset=ref,location=REGION)
    cloud_snapshot(DEST,())
    tables = {'group_profiles':check_artifact(root,'group_profiles',file,PROFILE_SCHEMA,
                                              payload['rows'],previous,'profile_ref')}
    for name in VIEWS:
        obj_ref = f'{ref}.{name}'
        template = template_for(name)
        saved = next((e for e in previous if e['event']=='view_created' and e['stage']==name),None)
        if saved:
            check(saved['query_hash']==digest(template),'Saved view definition differs from SQL')
        else:
            absent(obj_ref)
            select = run(name,dry_only=True)
            made = bq('mk','--use_legacy_sql=false','--view='+select,obj_ref)
            check(made.returncode==0,(made.stderr or made.stdout)[-500:])
            log(root,event='view_created',stage=name,query_hash=digest(template))
        obj = show(obj_ref)
        check(obj['type']=='VIEW' and obj['location']==REGION and not obj['view']['useLegacySql']
              and obj['view']['query'].strip()==template.read_text().strip(),'Invalid view definition')
        tables[name] = {k:obj[k] for k in ('tableReference','location','type','schema') if k in obj}
    verify(run,review,approved)
    check(run('source_after')==source and run('anchor_after')==expected_anchors,'Source or releases changed during publication')
    after = snapshot(anchors)
    save(root/'anchors-after.json',after)
    check(release_fingerprint(before)==release_fingerprint(after),'Existing release metadata changed during publication')
    row = dict(release_id=DEST,state='validated',validated_at=now(),source=f'{PROJECT}.{SOURCE}.works_raw',
               source_modified_ms=int(next(t['last_modified_time'] for t in source if t['table_id']=='works_raw')),
               publication_year_start=2014,publication_year_end=2026,catalog_sha256=payload['source_catalog_sha256'],
               **{k:approved[k] for k in ('works','authorships','grouped_profiles','grouped_authorships',
                                           'standalone_authorships','held_group_profiles')})
    for year,label in ((2024,'2014_2024'),(2025,'2025'),(2026,'2026')):
        row[f'anchor_{label}_release'] = anchors[year]['release_id']
        row[f'anchor_{label}_sha256'] = anchors[year]['archive_sha256']
    marker = root/'payload/release_manifest.jsonl'
    if marker.exists():
        saved_marker = read(marker)
        row['validated_at'] = saved_marker['validated_at']
        check(saved_marker==row,'Pending marker differs from validated results')
    else:
        marker.write_text(json.dumps(row)+'\n')
    tables['release_manifest'] = check_artifact(root,'release_manifest',marker,MANIFEST_SCHEMA,1,previous)
    save(root/'output-schema.json',tables)
    save(root/'release.json',dict(dataset=ref,region=REGION,manifest=row))


if __name__=='__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument('--root',type=Path,default=RUN)
    parser.add_argument('--review',type=Path,default=ROOT)
    options = parser.parse_args()
    publish(options.root,options.review)
