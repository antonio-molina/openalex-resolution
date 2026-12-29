"""Publish the approved exact-scope replay to one separate London review dataset."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess

from .consolidate_profiles import published, release_fingerprint
from .extract import PROJECT, REGION, RATE, TIB, GIB, bq, check
from .institution_extract import IMPORTER, PROFILE_DATASET, RETRACTIONS, WORK, importer_where
from .publish_2025 import cloud_snapshot
from .publish_2026 import absent, digest, log, now, query, read, show
from .publish_institutions_payload import DEST as INSTITUTIONS
from .publish_profiles import check_artifact, entries
from .publish_replay_payload import DEST, REVIEW, RUN, SCHEMAS, payload
from .scope_reconciliation import pin_metadata, save, verify_manifest

SQL = Path(__file__).with_name('publish_replay_sql')
BASE_SQL = Path(__file__).with_name('publish_profiles_sql')
SCOPE = Path('reports/works-raw-scope-01')
BASE_REPORT = Path('reports/publish-profiles-2014-2026-v1')
INSTITUTION_REPORT = Path('reports/publish-institutions-2014-2026-v1')
BASE_VIEWS = ('work_versions','authorship_assignments','standalone_authorships','author_profiles',
              'group_profiles','multiple_orcid_holds','profile_hold_events','case_profile_holds')
PASSTHROUGH = {
    'multiple_orcid_holds': PROFILE_DATASET, 'profile_hold_events': PROFILE_DATASET,
    'case_profile_holds': PROFILE_DATASET, 'profile_institutions': INSTITUTIONS,
}
VIEWS = ('work_versions','authorship_assignments','standalone_authorships','author_profiles',
         'group_profiles','doi_only_affiliation_holds','affiliation_decisions', *PASSTHROUGH)
MANIFEST_SCHEMA = [
    ('release_id','STRING'),('state','STRING'),('validated_at','TIMESTAMP'),('source','STRING'),
    ('source_modified_ms','INTEGER'),('retraction_table','STRING'),('retraction_modified_ms','INTEGER'),
    ('publication_year_start','INTEGER'),('publication_year_end','INTEGER'),('importer_sha256','STRING'),
    ('baseline_release','STRING'),('baseline_catalog_sha256','STRING'),('institution_release','STRING'),
    ('institution_archive_sha256','STRING'),('overlay_sha256','STRING'),('payload_manifest_sha256','STRING'),
    ('works','INTEGER'),('authorships','INTEGER'),('grouped_profiles','INTEGER'),('grouped_authorships','INTEGER'),
    ('standalone_unresolved','INTEGER'),('standalone_held','INTEGER'),('prior_held_group_profiles','INTEGER'),
    ('doi_only_works','INTEGER'),('doi_only_held_authorships','INTEGER'),('doi_only_held_affiliations','INTEGER'),
    ('additional_profile_review_flags','INTEGER'),
]


def ref(dataset, name):
    return f'{PROJECT}.{dataset}.{name}'


def snapshots():
    slice_inputs = {r['release_id']: ('release_manifest','work_versions','authorship_assignments',
                    'multiple_orcid_holds' if y == 2026 else 'anchor_review')
                    for y, r in published().items()}
    targets = {**slice_inputs, PROFILE_DATASET: ('release_manifest', *BASE_VIEWS),
               INSTITUTIONS: ('release_manifest','profile_institutions','affiliation_decisions',
                              'work_decisions', *(f'work_decisions_{i:02}' for i in range(6)))}
    with ThreadPoolExecutor(max_workers=5) as pool:
        futures = {key: pool.submit(cloud_snapshot, key, objects) for key, objects in targets.items()}
        return {key: task.result() for key, task in futures.items()}


def write_sql(directory, name, sql):
    path = directory / f'{name}.sql'
    if path.exists():
        check(path.read_text() == sql, f'Pinned SQL changed: {name}')
    else:
        path.write_text(sql)
    return path


def verify_fingerprints_sql():
    queries = []
    for table, schema in SCHEMAS.items():
        fields = []
        for name, kind in schema:
            expression = name
            if kind == 'TIMESTAMP':
                expression = f"FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ',{name},'UTC')"
            elif kind != 'STRING':
                expression = f'CAST({name} AS STRING)'
            fields.append(expression)
        signature = 'CONCAT(' + ','.join(
            f"CAST(BYTE_LENGTH({field}) AS STRING),':',{field}" for field in fields) + ')'
        columns = ','.join(f"BIT_XOR(CAST(CONCAT('0x',SUBSTR(sig,{i*15+1},15)) AS INT64)) AS h{i+1}"
                           for i in range(4))
        queries.append(f"SELECT '{table}' AS table_name,COUNT(*) AS n,{columns}\n"
                       f"FROM (SELECT TO_HEX(SHA256({signature})) AS sig FROM `{ref(DEST, table)}`)")
    return '\nUNION ALL\n'.join(queries) + '\n'


def templates(root, review):
    where = read(SCOPE / 'scope-receipt.json')
    check(digest(IMPORTER) == where['importer_sha256'] and importer_where(IMPORTER) == where['exact_resolved_where'],
          'Importer eligibility differs from reviewed replay')
    folder = root / 'sql'
    folder.mkdir(exist_ok=True)
    source = (review / 'scope.resolved.sql').read_text()
    approved_plan = [r for r in entries(review) if r['event']=='query_plan' and r['stage']=='scope'][-1]
    check(digest(review / 'scope.resolved.sql') == approved_plan['query_hash'], 'Reviewed scope SQL changed')
    head = source.split('\nSELECT status, eligibility_branch,')
    check(len(head) == 2, 'Unexpected terminal scope summary')
    definitions = {p.stem: p.read_text() for p in SQL.glob('*.sql') if p.stem != 'verify_release_scope'}
    definitions['verify_release_scope'] = head[0].replace(ref(PROFILE_DATASET,'work_versions'), ref(DEST,'work_versions')) \
        + '\n' + (SQL/'verify_release_scope.sql').read_text()
    for name in ('verify_work_shards','verify_profile_shards','verify_holds'):
        definitions[name] = (BASE_SQL/f'{name}.sql').read_text()
    for view, dataset in PASSTHROUGH.items():
        definitions[view] = f'SELECT * FROM `{ref(dataset, view)}`\n'
    for name, dataset in (('baseline_manifest',PROFILE_DATASET),('institution_manifest',INSTITUTIONS),
                          ('validate_manifest',DEST)):
        definitions[name] = f'SELECT * FROM `{ref(dataset, "release_manifest")}`\n'
    definitions['verify_payload'] = verify_fingerprints_sql()
    return {name: write_sql(folder, name, sql.replace('__BASE__', f'{PROJECT}.{PROFILE_DATASET}')
                .replace('__DEST__', f'{PROJECT}.{DEST}').replace('__INSTITUTIONS__', f'{PROJECT}.{INSTITUTIONS}'))
            for name, sql in definitions.items()}


def verify_counts(run, audit, manifest, institution, review):
    for stage in ('verify_work_shards','verify_profile_shards','verify_holds'):
        expected_file = (review if stage=='verify_work_shards' else BASE_REPORT) / 'results' / f'{stage}.json'
        check(run(stage) == read(expected_file), f'Preserved release parity failed: {stage}')
    expected = manifest['tables']
    actual = run('verify_payload')
    check(len(actual) == len(expected), 'Missing live payload fingerprints')
    for row in actual:
        check(row['table_name'] in expected, 'Unexpected live payload table')
        target = expected[row['table_name']]
        check(int(row['n'])==target['rows'] and [int(row[f'h{i}']) for i in range(1,5)]==target['row_fingerprints'],
              f"Live rows differ from reviewed payload: {row['table_name']}")

    scope = run('verify_release_scope')
    eligible = {r['eligibility_branch']: int(r['works']) for r in scope
                if r['status']=='eligible_latest_already_released'}
    check(eligible == dict(ordinary_article_or_review=54_384_581,retraction_notice=43_936,
                           indexed_doi_only=audit['added']['works'])
          and sum(eligible.values()) == audit['total']['works']
          and sum(int(r['released_rows']) for r in scope) == audit['total']['works']
          and sum(int(r['released_positions']) for r in scope) == audit['total']['authorships']
          and all(r['status'] in {'eligible_latest_already_released','latest_fails_importer_where',
                                  'latest_passes_importer_outside_project_dates'}
                  for r in scope), 'Published scope fails exact raw version and eligibility parity')
    holds = {k:int(v) for k,v in run('verify_doi_holds')[0].items()}
    check(holds == dict(works=audit['added']['works'],positions=audit['added']['authorships'],
                       empty_works=audit['added']['empty_works'],work_errors=0,raw_positions=audit['added']['authorships'],
                       affiliation_holds=audit['added']['raw_affiliation_claims_held'],
                       related_groups=audit['related_group_profiles'],
                       related_groups_already_held=audit['related_groups_previously_held'],
                       related_rows=expected['related_profile_reviews']['rows'],related_errors=0),
          'Published DOI-only offsets or hold counts differ')
    positions = run('verify_assignment_totals')
    want = {**audit['existing_dispositions'], 'hold_importer_doi_only': audit['added']['authorships']}
    check({r['disposition']:int(r['positions']) for r in positions} == want, 'Authorship dispositions changed')
    base = read(BASE_REPORT/'results/verify_totals.json')[0]
    held = int(base['standalone_held']) + audit['added']['authorships']
    unresolved = int(base['standalone_unresolved'])
    check(sum(int(r['standalone_held']) for r in positions) == held
          and sum(int(r['standalone_unresolved']) for r in positions) == unresolved,
          'Held or unresolved standalone authorships changed')
    affiliations = {r['affiliation_state']: int(r['claims']) for r in run('verify_affiliation_totals')}
    check(affiliations == dict(proposed=institution['proposed_claims'],
                              held=institution['held_claims'] + audit['added']['raw_affiliation_claims_held'],
                              unresolved=institution['unresolved_explicit_claims']),
          'Published affiliation decisions differ from reviewed baseline and holds')
    return held, unresolved


def verify_no_public_access(metadata):
    check(metadata['location'] == REGION and metadata['datasetReference']==dict(projectId=PROJECT,datasetId=DEST),
          'Unexpected publication destination')
    check(not any(isinstance(v,str) and v in {'allUsers','allAuthenticatedUsers'}
                  for row in metadata.get('access', []) for v in row.values()), 'Unexpected explicit public access')


def publish(root, review):
    review_audit = read(review / 'bundle-audit.json')
    prior = read(review / 'cost-summary.json')['cumulative_estimated_usd']
    approved_input = read(review / 'metadata-after.json')
    check(approved_input == read(review / 'metadata-before.json'), 'Replay inputs did not reconcile')
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    (root/'results').mkdir(exist_ok=True)
    (root/'publication-ledger.jsonl').touch(exist_ok=True)
    incoming = payload(root, review)
    sql = templates(root, review)
    check(subprocess.check_output(['gcloud','config','get-value','project'],text=True).strip()==PROJECT
          and subprocess.check_output(['gcloud','auth','list','--filter=status:ACTIVE',
                                       '--format=value(account)'],text=True).strip(), 'Unexpected Cloud configuration')
    before = pin_metadata()
    check(before==approved_input, 'Raw source, index, or consolidated release changed since approved replay')
    anchors = snapshots()
    saved = root/'anchors-before.json'
    if saved.exists():
        check(release_fingerprint(read(saved))==release_fingerprint(anchors), 'Prior releases changed between attempts')
    else:
        save(saved, anchors)
    save(root/'inputs-before.json', before)
    old = entries(root)
    check({e['job'] for e in old if e['event'].endswith('_submitted')}
          =={e['job'] for e in old if e['event'].endswith('_actual')}, 'Reconcile outstanding jobs before resuming')
    extra = (RETRACTIONS, *(ref(PROFILE_DATASET,n) for n in ('release_manifest', *BASE_VIEWS)),
             *(ref(INSTITUTIONS,n) for n in ('release_manifest','affiliation_decisions','profile_institutions')))

    def run(stage, dry=False):
        result = root/'results'/f'{stage}.json'
        if result.exists() and not dry:
            check(any(x['event']=='query_actual' and x['stage']==stage and not x.get('error') for x in old)
                  and any(x['event']=='query_plan' and x['stage']==stage and x['query_hash']==digest(sql[stage])
                          for x in old), f'Saved result differs from the publication SQL: {stage}')
            return read(result)
        return query(root,stage,sql[stage],dry_only=dry,destination=DEST,prior=prior,extra_reads=extra)

    base = verify_manifest(run('baseline_manifest'))
    institution = read(INSTITUTION_REPORT/'release.json')['manifest']
    live = run('institution_manifest')
    check(len(live)==1 and all(str(live[0][key])==str(institution[key]) for key in
          ('release_id','state','work_archive_sha256','consolidated_catalog_sha256','works','authorships')),
          'Published institution release differs from the approved baseline')
    target = f'{PROJECT}:{DEST}'
    if not any(x['event']=='dataset_created' and x['dataset']==target for x in old):
        absent(target)
        command = bq('mk','--dataset',
                     '--description=Reviewed OpenAlex 2014-2026 replay with pinned baseline and DOI-only holds.',
                     target)
        check(command.returncode==0,(command.stderr or command.stdout)[-500:])
        log(root,event='dataset_created',dataset=target,location=REGION)
    verify_no_public_access(show(target))
    objects = {}
    for table, schema in SCHEMAS.items():
        path = root/'payload'/f'{table}.jsonl'
        if table=='doi_only_authorships' and any(
                row['event']=='query_actual' and row['stage']=='repair_occurrence_ref_case'
                and not row.get('error') and row.get('updated_rows')==review_audit['added']['authorships']
                for row in old):
            path = root/'payload'/'doi_only_authorships.initial.jsonl'
        objects[table] = check_artifact(root,table,path,schema,
                                         incoming['tables'][table]['rows'],old,
                                         'profile_ref' if table=='related_profile_reviews' else 'work_id',
                                         destination=DEST)
    for name in VIEWS:
        obj_ref = f'{target}.{name}'
        if not any(x['event']=='view_created' and x['stage']==name for x in old):
            absent(obj_ref)
            statement = run(name,dry=True)
            command = bq('mk','--use_legacy_sql=false','--view='+statement,obj_ref)
            check(command.returncode==0,(command.stderr or command.stdout)[-500:])
            log(root,event='view_created',stage=name,query_hash=digest(sql[name]))
        obj = show(obj_ref)
        check(obj['type']=='VIEW' and obj['location']==REGION and not obj['view']['useLegacySql']
              and obj['view']['query'].strip()==sql[name].read_text().strip(), f'Unexpected view definition: {name}')
        objects[name] = {k:obj[k] for k in ('tableReference','location','type','schema') if k in obj}

    held, unresolved = verify_counts(run,review_audit,incoming,institution,review)
    after = snapshots()
    check(release_fingerprint(anchors)==release_fingerprint(after), 'Existing release metadata changed during publication')
    save(root/'anchors-after.json', after)
    check(pin_metadata()==before, 'Source or index metadata changed during publication')
    save(root/'inputs-after.json', before)
    marker = dict(release_id=DEST,state='validated',validated_at=now(),source=WORK,
                  source_modified_ms=int(before['tables'][WORK]['lastModifiedTime']),
                  retraction_table=RETRACTIONS,retraction_modified_ms=int(before['tables'][RETRACTIONS]['lastModifiedTime']),
                  publication_year_start=2014,publication_year_end=2026,importer_sha256=digest(IMPORTER),
                  baseline_release=PROFILE_DATASET,baseline_catalog_sha256=base['catalog_sha256'],
                  institution_release=INSTITUTIONS,institution_archive_sha256=institution['work_archive_sha256'],
                  overlay_sha256=review_audit['overlay_sha256'],payload_manifest_sha256=digest(root/'payload-manifest.json'),
                  **review_audit['total'],grouped_profiles=review_audit['existing_group_profiles'],
                  grouped_authorships=review_audit['existing_grouped_positions'],standalone_unresolved=unresolved,
                  standalone_held=held,prior_held_group_profiles=review_audit['existing_group_profiles_on_hold'],
                  doi_only_works=review_audit['added']['works'],doi_only_held_authorships=review_audit['added']['authorships'],
                  doi_only_held_affiliations=review_audit['added']['raw_affiliation_claims_held'],
                  additional_profile_review_flags=review_audit['related_groups_new_review_flags'])
    path = root/'payload/release_manifest.jsonl'
    if path.exists():
        saved_marker = read(path)
        marker['validated_at'] = saved_marker['validated_at']
        check(saved_marker==marker, 'Pending release marker differs from validated results')
    else:
        path.write_text(json.dumps(marker)+'\n')
    objects['release_manifest'] = check_artifact(root,'release_manifest',path,MANIFEST_SCHEMA,1,old,destination=DEST)
    current = run('validate_manifest')
    check(len(current)==1 and all(str(current[0][k])==str(v) for k,v in marker.items() if k!='validated_at'),
          'Release marker differs from reviewed results')
    verify_no_public_access(show(target))
    save(root/'output-schema.json', objects)
    save(root/'release.json', dict(dataset=target,region=REGION,manifest=marker))

    billed = sum(e['billed_bytes'] for e in entries(root) if e['event']=='query_actual')
    logical = sum(int(t['numBytes']) for t in objects.values() if t['type']=='TABLE')
    analysis = billed*RATE/TIB
    month = logical/GIB*0.10
    save(root/'cost-summary.json', dict(billed_bytes=billed,estimated_analysis_usd=analysis,
         logical_storage_bytes=logical,estimated_monthly_storage_usd=month,estimated_batch_load_usd=0,
         estimated_incremental_usd=analysis+month,cumulative_estimated_usd=prior+analysis+month,
         remaining_usd=300-prior-analysis-month))


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=RUN)
    parser.add_argument('--review',type=Path,default=REVIEW)
    args = parser.parse_args()
    publish(args.root,args.review)
