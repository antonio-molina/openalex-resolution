"""Publish the frozen provisional-profile promotion draft as a validated release."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess

from .extract import GIB,PROJECT,RATE,REGION,TIB,bq,check
from .institution_extract import IMPORTER,WORK
from .publish_2026 import absent,digest,log,now,parse,query,read,show
from .publish_orcid_update import STORAGE_USD_PER_GIB,expect,verify_dataset
from .publish_profiles import check_artifact,entries
from .publish_replay import write_sql
from .scope_reconciliation import save

REVIEW=Path('reports/provisional-seed-scale-01')
BASELINE=Path('reports/publish-established-subsets-2014-2026-v1')
ROOT=Path('reports/publish-seed-promotions-2014-2026-v1')
DEST='openalex_resolution_sept26_seed_promotions_2014_2026_v1'
SQL=Path(__file__).with_name('publish_seed_promotions_sql')
BUDGET=150
FIELDS=('tableReference','location','type','etag','lastModifiedTime','schema','view','numRows','numBytes','expirationTime')
TABLES=dict(delta='assignment_delta',routes='promotion_routes',profiles='promoted_profiles',
            aliases='redirect_target_updates')
PASSTHROUGH=('work_versions','journal_priority_works','provisional_names','established_attachments',
             'multiple_orcid_holds','case_profile_holds','profile_hold_events','doi_only_affiliation_holds',
             'prior_standalone_hold_history')
VIEWS=('authorship_assignments','profile_redirects','group_profiles','provisional_index','provisional_profiles',
       'provisional_redirects','provisional_authorships','standalone_authorships','unresolved_reasons',
       *PASSTHROUGH,'author_profiles')
APPROVED={
    'review-reports.json':'e6852cf639da6e47a4ac360f9f866841a0ad1c02b9bdd219844f01aa228df8ee',
    'draft-tables.json':'fe01463f9322a363e451b50bfca0fcec97cdd4168f92921da34b1fa778089c31',
    'draft-sql/authorship_assignments.sql':'9b78da8d11dedd5396aeda8ad8ea6ee69a00ed63318299da702d5f03f4804278',
    'draft-sql/group_profiles.sql':'4730cbcc3983d04757829ace7316192cef831bd5c1c59e1c641f660a61f297c6',
    'draft-sql/profile_redirects.sql':'1673f83456bdb579576196a724d7e0e823ee189a4453e90f1824e2578d50cd01',
    'draft-sql/provisional_profiles.sql':'85717a060c1154014bc920b59d18ee875de20ef3d8e2f53651a3a003b94076eb',
}


def schema_shape(fields):
    return [(f['name'],f['type'],f.get('mode','NULLABLE'),schema_shape(f.get('fields',[]))) for f in fields]


def metadata(expected):
    def inspect(pair):
        ref,want=pair
        obj=show(ref.replace('.',':',1))
        check(obj['location']==REGION and all(obj.get(k)==v for k,v in want.items()),f'Pinned input changed: {ref}')
        return ref,{key:obj[key] for key in FIELDS if key in obj}
    with ThreadPoolExecutor(max_workers=6) as pool:
        return dict(pool.map(inspect,expected.items()))


def prepare(base,source,dest):
    sql_dir=ROOT/'sql'
    sql_dir.mkdir(exist_ok=True)
    views={p.stem:p.read_text() for p in (REVIEW/'draft-sql').glob('*.sql') if p.stem in VIEWS}
    for key,table in TABLES.items():
        views={name:sql.replace(source[key]['table'],f'{dest}.{table}') for name,sql in views.items()}
    templates=views | {p.stem:p.read_text() for p in SQL.glob('*.sql')}
    templates.update({f'store_{table}':f"SELECT * FROM `{source[key]['table']}`\n"
                      for key,table in TABLES.items()})
    templates.update({name:f'SELECT * FROM `{base}.{name}`\n' for name in PASSTHROUGH})
    for label,columns in (
        ('explanation','work_id,source_updated_at,author_offset,profile_ref,profile_state,reason_code,explanation'),
        ('evidence','evidence'),
    ):
        templates[f'preflight_assignment_{label}']=(
            f'SELECT {columns} FROM (\n'+views['authorship_assignments'].strip()+'\n)\n')
    copies=[]
    for key,table in TABLES.items():
        for side,ref in (('reviewed',source[key]['table']),('published',f'{dest}.{table}')):
            copies.append(f"SELECT '{table}' AS snapshot_name,'{side}' AS stage,COUNT(*) AS n, "
                          f"BIT_XOR(FARM_FINGERPRINT(TO_JSON_STRING(t))) AS xor_hash, "
                          f"SUM(CAST(FARM_FINGERPRINT(TO_JSON_STRING(t)) AS BIGNUMERIC)) AS sum_hash "
                          f"FROM `{ref}` t")
    templates['audit_snapshot_parity']='\nUNION ALL\n'.join(copies)+'\n'
    return {name:write_sql(sql_dir,name,sql.replace('__BASE__',base).replace('__DEST__',dest))
            for name,sql in templates.items()}


def publish(copies_only):
    check(not (ROOT/'release.json').exists(),'Publication is already complete')
    check(subprocess.check_output(['gcloud','config','get-value','project'],text=True).strip()==PROJECT
          and subprocess.check_output(['gcloud','auth','list','--filter=status:ACTIVE',
                                       '--format=value(account)'],text=True).strip(),'Unexpected Cloud configuration')
    check(all(digest(REVIEW/file)==sha for file,sha in APPROVED.items()),'Reviewed release artifact changed')
    reviewed=read(REVIEW/'review-reports.json')
    check(reviewed['state']=='audited_unpublished' and not any(reviewed['holds'].values())
          and reviewed['byline_explanation_audit']['invalid']==0,'Missing clean draft audit')
    base=read(BASELINE/'release.json')['manifest']
    check(base['state']=='validated' and base['release_id']==reviewed['baseline']
          and digest(IMPORTER)==base['importer_sha256'],'Importer or validated baseline changed')
    baseline_schema=read(BASELINE/'output-schema.json')
    source=read(REVIEW/'draft-tables.json')
    base_ref=f"{PROJECT}.{base['release_id']}"
    dest=f'{PROJECT}.{DEST}'
    target=f'{PROJECT}:{DEST}'
    prior=reviewed['cost']['cumulative_estimated_usd']
    source_schema={source[key]['table']:dict(type='TABLE',**{k:source[key][k] for k in ('numRows','numBytes','expirationTime')})
                   for key in TABLES}
    base_expected={f'{base_ref}.{name}':obj for name,obj in baseline_schema.items()}
    base_expected[WORK]=read(REVIEW/'inputs-after.json')[WORK]
    before=metadata(base_expected | source_schema)
    (ROOT/'results').mkdir(mode=0o700,parents=True,exist_ok=True)
    (ROOT/'publication-ledger.jsonl').touch(exist_ok=True)
    save(ROOT/'inputs-before.json',before)
    sql=prepare(base_ref,source,dest)
    history=entries(ROOT)
    check({(x['job'],x['event'].removesuffix('_submitted')) for x in history if x['event'].endswith('_submitted')}==
          {(x['job'],x['event'].removesuffix('_actual')) for x in history if x['event'].endswith('_actual')},
          'An outstanding publication job needs reconciliation')
    if not any(x['event']=='dataset_created' and x['dataset']==target for x in history):
        absent(target)
        result=bq('mk','--dataset','--description=Reviewed OpenAlex author profile promotions, 2014-2026.',target)
        check(result.returncode==0,(result.stderr or result.stdout)[-500:])
        log(ROOT,event='dataset_created',dataset=target,location=REGION)
    dataset=verify_dataset(target,destination=DEST)
    check(not dataset.get('defaultTableExpirationMs'),'Publication dataset has a table expiration default')

    def run(name, *, dry_only=False, store=None):
        receipt=ROOT/'results'/f'{name}.json'
        ledger=entries(ROOT)
        plans=[row for row in ledger if row['event']=='query_plan' and row['stage']==name]
        completed=[row for row in ledger if row['event']=='query_actual' and row['stage']==name and not row['error']]
        if not dry_only and receipt.exists():
            check(plans and plans[-1]['query_hash']==digest(sql[name]) and len(completed)==1,
                  f'Saved query differs from receipt: {name}')
            return read(receipt)
        if store and completed:
            expected=dict(projectId=PROJECT,datasetId=DEST,tableId=store)
            info=parse(bq('show','-j',completed[0]['job']))
            config=info['configuration']['query']
            check(len(completed)==1 and info['status']['state']=='DONE' and not info['status'].get('errorResult')
                  and config['destinationTable']==expected and config['query'].strip()==sql[name].read_text().strip(),
                  'Unrecognized completed snapshot write')
            data=dict(job=completed[0]['job'],table=expected)
            save(receipt,data)
            return data
        if store:
            absent(f'{target}.{store}')
        return query(ROOT,name,sql[name],dry_only=dry_only,destination=DEST,prior=prior,extra_reads=before,
                     write_table=store,analysis_limit=22,cumulative_limit=BUDGET)

    objects={}
    for key,table in TABLES.items():
        run(f'store_{table}',store=table)
        obj=show(f'{target}.{table}')
        expected=before[source[key]['table']]
        check(obj['location']==REGION and obj['type']=='TABLE' and not obj.get('expirationTime')
              and obj['numRows']==expected['numRows'] and schema_shape(obj['schema']['fields'])==schema_shape(expected['schema']['fields']),
              f'Published overlay differs from reviewed draft: {table}')
        objects[table]=obj
    if not copies_only:
        finish(run,sql,objects,baseline_schema,base_expected,before,base,reviewed,prior,target)


def finish(run,sql,objects,baseline_schema,base_expected,before,base,reviewed,prior,target):
    pairs={}
    for row in run('audit_snapshot_parity'):
        key=row['snapshot_name']
        sides=pairs.setdefault(key,{})
        check(row['stage'] not in sides,'Duplicate snapshot parity result')
        sides[row['stage']]={k:row[k] for k in ('n','xor_hash','sum_hash')}
    check(set(pairs)==set(TABLES.values()) and all(sides['reviewed']==sides['published'] for sides in pairs.values()),
          'Materialized overlays differ from the approved snapshots')
    check(run('audit_fingerprints')==[reviewed['fingerprints']],'Published identities differ from the reviewed fingerprint')

    for name in VIEWS:
        ref=f'{target}.{name}'
        want=sql[name].read_text().strip()
        created=[row for row in entries(ROOT) if row['event']=='view_created' and row['stage']==name]
        if not created:
            absent(ref)
            if name=='authorship_assignments':
                # Validate both column projections of the exact view body under the byte cap.
                run('preflight_assignment_explanation',dry_only=True)
                run('preflight_assignment_evidence',dry_only=True)
            else:
                run(name,dry_only=True)
            result=bq('mk','--use_legacy_sql=false','--view='+want,ref)
            check(result.returncode==0,(result.stderr or result.stdout)[-500:])
            log(ROOT,event='view_created',stage=name,query_hash=digest(sql[name]))
        obj=show(ref)
        check(obj['type']=='VIEW' and obj['location']==REGION and not obj['view']['useLegacySql']
              and obj['view']['query'].strip()==want,f'Unexpected definition of {name}')
        check(schema_shape(obj['schema']['fields'])==schema_shape(baseline_schema[name]['schema']['fields']),
              f'Schema changed for {name}')
        objects[name]=obj

    membership=reviewed['membership']
    states=reviewed['byline_states']
    promoted=membership['positions']
    expect(run('audit_exact_delta'),dict(positions=promoted,baseline_errors=0,proof_errors=0,
           explicit_held_bylines_moved=0,held_case_profiles_moved=0,flagged_profiles_moved=0),
           'Exact reviewed bylines and hold positions')
    expected_states={name:states[name] for name in ('grouped','grouped_on_hold','provisional')}
    counts={name:0 for name in expected_states}
    actual_by_slice={}
    rows=[]
    for row in run('audit_byline_summary'):
        status=row['profile_state']
        check(status in counts and row['slice_end'] is not None and not int(row['invalid']),
              'Missing or invalid byline explanation')
        season=int(row['slice_end'])
        record=dict(slice_end=season,state=status,bylines=int(row['bylines']),promoted=int(row['promoted']))
        counts[status]+=record['bylines']
        actual_by_slice[season]=actual_by_slice.get(season,0)+record['promoted']
        rows.append(record)
    expected_by_slice={}
    for row in reviewed['by_year']:
        season=max(row['y'],2024)
        expected_by_slice[season]=expected_by_slice.get(season,0)+row['promoted']
    check(counts==expected_states and sum(counts.values())==states['total']
          and actual_by_slice==expected_by_slice,'Published byline or cohort counts differ from the approved draft')
    summary=dict(total=states['total'],statuses=counts,established_including_held=counts['grouped']+counts['grouped_on_hold'],
                 promoted_bylines=promoted,by_slice=rows,promotions_by_publication_year=reviewed['by_year'])
    save(ROOT/'byline-summary.json',summary)

    expect(run('audit_profiles'),dict(established_profiles=states['established_profiles'],
           unique_established_profiles=states['established_profiles'],established_bylines=summary['established_including_held'],
           provisional_profiles=states['provisional_profiles'],provisional_bylines=states['provisional'],
           withheld_account_display=membership['withheld_account_display'],invalid_new_groups=0),'Published author catalog')
    redirects=reviewed['redirects']
    redirect_count=redirects['prior_redirects']+redirects['new_redirects']
    expect(run('audit_redirects'),dict(redirects=redirect_count,unique_redirects=redirect_count,
           direct_new_redirects=redirects['new_redirects'],
           repointed_existing_aliases=redirects['repointed']),'Published profile redirects')
    after=metadata(base_expected)
    check(after=={ref:before[ref] for ref in base_expected},'Source or prior release changed during publication')
    save(ROOT/'inputs-after.json',after)

    manifest=dict(release_id=DEST,state='validated',validated_at=now(),baseline_release=base['release_id'],source=WORK,
                  importer_sha256=base['importer_sha256'],reviewed_draft_sha256=APPROVED['review-reports.json'],
                  works=states['works'],authorships=states['total'],established_profiles=states['established_profiles'],
                  established_bylines=summary['established_including_held'],existing_assigned_holds=counts['grouped_on_hold'],
                  provisional_profiles=states['provisional_profiles'],provisional_bylines=counts['provisional'],
                  promoted_profiles=membership['promoted_profiles'],promoted_bylines=promoted,
                  retired_provisional_profiles=membership['retired_references'],profile_redirects=redirect_count,
                  prior_standalone_hold_history=base['prior_standalone_hold_history'],vertex_ai_calls=0)
    marker=ROOT/'release_manifest.ndjson'
    if marker.exists():
        manifest['validated_at']=read(marker)['validated_at']
        check(read(marker)==manifest,'Readiness payload changed')
    else:
        marker.write_text(json.dumps(manifest)+'\n')
    schema=[(k,'TIMESTAMP' if k=='validated_at' else 'INTEGER' if isinstance(v,int) else 'STRING') for k,v in manifest.items()]
    check_artifact(ROOT,'release_manifest',marker,schema,1,entries(ROOT),destination=DEST)
    objects['release_manifest']=show(f'{target}.release_manifest')
    save(ROOT/'output-schema.json',{name:{k:obj[k] for k in FIELDS if k in obj} for name,obj in objects.items()})
    charges=[row for row in entries(ROOT) if row['event']=='query_actual']
    billed=sum(row['billed_bytes'] for row in charges)
    logical_bytes=sum(int(obj['numBytes']) for obj in objects.values() if obj['type']=='TABLE')
    analysis=billed*RATE/TIB
    storage=logical_bytes/GIB*STORAGE_USD_PER_GIB
    check(prior+analysis+storage<BUDGET,'Fresh budget exceeded')
    costs=dict(billed_bytes=billed,bigquery_jobs=len(charges),analysis_usd=analysis,batch_load_usd=0,logical_bytes=logical_bytes,
               monthly_storage_estimate_usd=storage,incremental_estimated_usd=analysis+storage,
               cumulative_estimated_usd=prior+analysis+storage,remaining_usd=BUDGET-prior-analysis-storage,limit_usd=BUDGET,
               rate_usd_tib=RATE,storage_usd_per_gib_month=STORAGE_USD_PER_GIB,vertex_ai_calls=0)
    save(ROOT/'cost-summary.json',costs)
    save(ROOT/'release.json',dict(dataset=target,region=REGION,manifest=manifest))
    print(json.dumps(dict(manifest=manifest,bylines=summary,cost=costs),indent=2),flush=True)


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--copies-only',action='store_true')
    publish(parser.parse_args().copies_only)
