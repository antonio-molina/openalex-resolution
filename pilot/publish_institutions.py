"""Publish the approved institution review without changing the prior releases."""
import argparse
import json
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess

from .budget import CUMULATIVE_LIMIT_USD
from .consolidate_profiles import published, release_fingerprint, snapshot
from .extract import PROJECT, REGION, SOURCE, bq, check
from .institution_extract import IMPORTER, RETRACTIONS, evidence_snapshots, importer_where
from .institution_scale import ROOT, stage_result
from .publish_2025 import cloud_snapshot, save
from .publish_2026 import absent, digest, log, now, query, read, show
from .publish_institutions_payload import DEST, PROFILE_SCHEMA, RUN, SHARDS, WORK_SCHEMA
from .publish_profiles import check_artifact, entries
from .publish_profiles_payload import DEST as CONSOLIDATED_RELEASE

SQL = Path(__file__).with_name('publish_institutions_sql')
VIEWS = ('work_decisions','affiliation_decisions','authorship_review')
TABLES = tuple(f'work_decisions_{i:02}' for i in range(SHARDS))+('profile_institutions',)
MANIFEST_SCHEMA = [
    ('release_id','STRING'),('state','STRING'),('validated_at','TIMESTAMP'),('source','STRING'),
    ('source_modified_ms','INTEGER'),('retraction_table','STRING'),('retraction_modified_ms','INTEGER'),
    ('consolidated_release','STRING'),('consolidated_catalog_sha256','STRING'),('importer_sha256','STRING'),
    ('work_archive_sha256','STRING'),('profile_archive_sha256','STRING'),('publication_year_start','INTEGER'),
    ('publication_year_end','INTEGER'),('works','INTEGER'),('authorships','INTEGER'),('explicit_claims','INTEGER'),
    ('proposed_claims','INTEGER'),('held_claims','INTEGER'),('unresolved_explicit_claims','INTEGER'),
    ('positions_without_explicit_claims','INTEGER'),('profile_institution_pairs','INTEGER'),
    ('profiles_with_proposals','INTEGER'),('cumulative_budget_usd','INTEGER'),
]


def snapshots():
    return {**snapshot(published()),'consolidated':cloud_snapshot(CONSOLIDATED_RELEASE,(
        'group_profiles','work_versions','release_manifest','authorship_assignments','standalone_authorships',
        'multiple_orcid_holds','case_profile_holds','profile_hold_events','author_profiles'))}


def scope_template(root,review):
    scope = read(review/'scope-receipt.json')
    where = importer_where(IMPORTER)
    check(where==scope['resolved_predicate'] and digest(IMPORTER)==scope['sha256']
          and scope['consolidated_release']==f'{PROJECT}.{CONSOLIDATED_RELEASE}',
          'Live importer predicate differs from the reviewed scope')
    path = root/'verify_scope.sql'
    sql = (SQL/'verify_scope.sql').read_text().replace('__IMPORTER_WHERE__',where)
    if path.exists():
        check(path.read_text()==sql,'Pinned verification SQL changed')
    else:
        path.write_text(sql)
    return path


def template_for(root,stage):
    return root/'verify_scope.sql' if stage=='verify_scope' else SQL/f'{stage}.sql'


def verify(run,review,approved):
    check(run('verify_work_shards')==stage_result(review,'32archive_shards'),
          'Loaded work decisions differ from the approved fingerprints')
    check(run('verify_profile_shards')==stage_result(review,'37xprofile_shards'),
          'Loaded profile rollups differ from the approved fingerprints')
    scope = {k:int(v) for k,v in run('verify_scope')[0].items()}
    old_scope = approved['scope']
    check(scope==dict(works=approved['works'],distinct_works=approved['works'],authorships=approved['authorships'],
                      ordinary_works=old_scope['ordinary_works'],retraction_works=old_scope['retraction_works'],
                      doi_only_works=old_scope['doi_only_works'],errors=0),
          'Published work scope differs from the exact importer predicate')
    claims = run('verify_decisions')
    check({r['reason']:int(r['claims']) for r in claims}=={k:v['claims'] for k,v in approved['reasons'].items()}
          and {r['reason']:int(r['proposals']) for r in claims}=={k:v['proposals'] for k,v in approved['reasons'].items()}
          and not any(int(r['errors']) for r in claims)
          and sum(int(r['raw_offsets']) for r in claims)==approved['evidence']['raw_inputs']
          and sum(int(r['linked_offsets']) for r in claims)==approved['evidence']['linked_inputs'],
          'Published affiliation decisions or source offsets differ from review')
    states = {state:sum(int(r['claims']) for r in claims if r['affiliation_state']==state)
              for state in ('proposed','held','unresolved')}
    check(states==dict(proposed=approved['proposals'],held=approved['held_claims'],
                       unresolved=approved['unresolved_explicit_claims']),'Published hold or unresolved claims changed')
    positions = {k:int(v) for k,v in run('verify_positions')[0].items()}
    check(positions==dict(authorships=approved['authorships'],missing=approved['positions_without_explicit_claims'],
                          positions_with_proposals=approved['positions_with_proposals'],hold_errors=0,
                          explicit_claims=approved['explicit_claims'],proposals=approved['proposals'],
                          held_claims=approved['held_claims'],unresolved_claims=approved['unresolved_explicit_claims']),
          'Published authorship coverage or protected dispositions differ')
    profiles = {k:int(v) for k,v in run('verify_profiles')[0].items()}
    check(profiles==approved['profile_rollup'],'Published profile rollup differs from review')


def publish(root,review):
    active = subprocess.check_output(['gcloud','auth','list','--filter=status:ACTIVE',
                                       '--format=value(account)'],text=True).strip()
    configured = subprocess.check_output(['gcloud','config','get-value','project'],text=True).strip()
    check(active and configured==PROJECT,'Unexpected active configuration')
    approved = read(review/'audit.json')
    incoming = read(root/'payload-manifest.json')
    check(incoming['work_archive_sha256']==approved['archive']['sha256']
          and incoming['profile_archive_sha256']==approved['profile_archive']['sha256'],'Unverified payload lineage')
    payloads = {x['table']:x for x in incoming['payloads']}
    check(set(payloads)==set(TABLES) and sum(payloads[k]['rows'] for k in TABLES[:-1])==approved['works']
          and payloads['profile_institutions']['rows']==approved['profile_rollup']['pairs'],
          'Missing load shard or unexpected payload row count')
    for data in payloads.values():
        path = root/'payload'/data['file']
        check(path.stat().st_size==data['bytes'] and digest(path)==data['sha256'],'Publication payload changed')
    (root/'results').mkdir(exist_ok=True)
    (root/'publication-ledger.jsonl').touch()
    previous = entries(root)
    check({e['job'] for e in previous if e['event'].endswith('_submitted')}
          =={e['job'] for e in previous if e['event'].endswith('_actual')},'Reconcile outstanding jobs before resuming')
    check(not (root/'release.json').exists(),'Publication is already complete')
    ref = f'{PROJECT}:{DEST}'
    created = any(e['event']=='dataset_created' and e['dataset']==ref for e in previous)
    if not created:
        absent(ref)
    scope_template(root,review)
    before_inputs = evidence_snapshots()
    check(before_inputs==read(review/'sources-after.json'),'Live inputs differ from the approved review')
    before_anchors = snapshots()
    for name,value in (('inputs-before',before_inputs),('anchors-before',before_anchors)):
        path = root/f'{name}.json'
        if path.exists():
            expected = read(path)
            check((release_fingerprint(expected)==release_fingerprint(value) if name=='anchors-before'
                   else expected==value),'Existing release or source changed between attempts')
        else:
            save(path,value)

    def run(stage,dry_only=False):
        template = template_for(root,stage)
        saved = root/'results'/f'{stage}.json'
        if saved.exists() and not dry_only:
            plans = [e for e in previous if e['event']=='query_plan' and e['stage']==stage]
            check(plans and plans[-1]['query_hash']==digest(template)
                  and any(e['event']=='query_actual' and e['stage']==stage and not e.get('error') for e in previous),
                  'Saved result differs from the current validation SQL')
            return read(saved)
        return query(root,stage,template,dry_only=dry_only,destination=DEST,prior=approved['cumulative_estimate_usd'],
                     extra_reads=(RETRACTIONS,*(f'{PROJECT}.{CONSOLIDATED_RELEASE}.{t}' for t in
                                  ('work_versions','authorship_assignments','group_profiles','release_manifest'))))

    check(run('source_release')==stage_result(review,'38release'),'Consolidated release marker differs from reviewed input')
    if not created:
        made = bq('mk','--dataset',
                  '--description=Reviewed institution resolutions for the importer-eligible 2014–2026 consolidated work versions.',
                  ref)
        check(made.returncode==0,(made.stderr or made.stdout)[-500:])
        log(root,event='dataset_created',dataset=ref,location=REGION,cumulative_budget_usd=CUMULATIVE_LIMIT_USD)
    cloud_snapshot(DEST,())

    def load(name):
        data = payloads[name]
        profile = name=='profile_institutions'
        return name,check_artifact(root,name,root/'payload'/data['file'],
                                   PROFILE_SCHEMA if profile else WORK_SCHEMA,data['rows'],previous,
                                   'profile_ref' if profile else 'work_num',destination=DEST)

    with ThreadPoolExecutor(max_workers=4) as pool:
        tables = dict(pool.map(load,TABLES))
    for name in VIEWS:
        obj_ref = f'{ref}.{name}'
        template = template_for(root,name)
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
    after_inputs,after_anchors = evidence_snapshots(),snapshots()
    save(root/'inputs-after.json',after_inputs)
    save(root/'anchors-after.json',after_anchors)
    check(after_inputs==before_inputs and release_fingerprint(after_anchors)==release_fingerprint(before_anchors),
          'Existing releases or source metadata changed during publication')
    scope_template(root,review)
    row = dict(release_id=DEST,state='validated',validated_at=now(),source=f'{PROJECT}.{SOURCE}.works_raw',
               source_modified_ms=int(before_inputs['works']['lastModifiedTime']),retraction_table=RETRACTIONS,
               retraction_modified_ms=int(before_inputs['retractions']['lastModifiedTime']),
               consolidated_release=CONSOLIDATED_RELEASE,consolidated_catalog_sha256=stage_result(review,'38release')[0]['catalog_sha256'])
    row.update(importer_sha256=digest(IMPORTER),work_archive_sha256=incoming['work_archive_sha256'],
               profile_archive_sha256=incoming['profile_archive_sha256'],publication_year_start=2014,
               publication_year_end=2026,works=approved['works'],authorships=approved['authorships'],
               explicit_claims=approved['explicit_claims'],proposed_claims=approved['proposals'],
               held_claims=approved['held_claims'],unresolved_explicit_claims=approved['unresolved_explicit_claims'],
               positions_without_explicit_claims=approved['positions_without_explicit_claims'],
               profile_institution_pairs=approved['profile_rollup']['pairs'],
               profiles_with_proposals=approved['profile_rollup']['profiles'],cumulative_budget_usd=CUMULATIVE_LIMIT_USD)
    marker = root/'payload/release_manifest.jsonl'
    if marker.exists():
        saved_marker = read(marker)
        row['validated_at'] = saved_marker['validated_at']
        check(saved_marker==row,'Pending marker differs from validated results')
    else:
        marker.write_text(json.dumps(row)+'\n')
    tables['release_manifest'] = check_artifact(root,'release_manifest',marker,MANIFEST_SCHEMA,1,previous,destination=DEST)
    save(root/'output-schema.json',tables)
    save(root/'release.json',dict(dataset=ref,region=REGION,manifest=row))


if __name__=='__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument('--root',type=Path,default=RUN)
    parser.add_argument('--review',type=Path,default=ROOT)
    options = parser.parse_args()
    publish(options.root,options.review)
