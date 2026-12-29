"""Publish the reviewed established-profile overlay as a separate validated dataset."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess

from .extract import GIB, PROJECT, RATE, REGION, TIB, bq, check
from .institution_extract import IMPORTER, WORK
from .publish_2026 import absent, digest, log, now, parse, query, read, show
from .publish_established_payload import APPROVED, BASELINE, PAYLOADS, REVIEW, ROOT, export
from .publish_orcid_update import STORAGE_USD_PER_GIB, expect, verify_dataset
from .publish_profiles import check_artifact, entries
from .publish_replay import write_sql
from .scope_reconciliation import save

DEST = 'openalex_resolution_sept26_established_subsets_2014_2026_v1'
SQL = Path(__file__).with_name('publish_established_sql')
BUDGET = 150
FIELDS = ('tableReference','location','type','etag','lastModifiedTime','schema','view','numRows','numBytes','expirationTime')
PASSTHROUGH = (
    'work_versions','journal_priority_works','provisional_index','provisional_names','provisional_redirects',
    'provisional_profiles','provisional_authorships','standalone_authorships','unresolved_reasons',
    'multiple_orcid_holds','case_profile_holds','profile_hold_events','doi_only_affiliation_holds',
    'prior_standalone_hold_history',
)
VIEWS = ('authorship_assignments','profile_redirects','group_profiles','established_attachments',*PASSTHROUGH,'author_profiles')


def pins(base, schema):
    review = read(REVIEW/'inputs-after.json')
    expected = {f'{base}.{name}':obj for name,obj in schema.items()}
    for ref, obj in review.items():
        expected.setdefault(ref,{}).update(obj)

    def verify(pair):
        ref, pin = pair
        obj = show(ref.replace('.',':',1))
        check(obj['location']==REGION and all(obj.get(k)==v for k,v in pin.items()),f'Pinned input changed: {ref}')
        return ref,{k:obj[k] for k in FIELDS if k in obj}

    with ThreadPoolExecutor(max_workers=6) as pool:
        return dict(pool.map(verify,expected.items()))


def prepare_statements(base, reviewed):
    directory = ROOT/'sql'
    directory.mkdir(exist_ok=True)
    kan = reviewed['reviewed_cases'][0]
    values = dict(base=base,dest=f'{PROJECT}.{DEST}',kan_winner=kan['survivor'],kan_sixth=kan['kept_separate'],
                  kan_members=','.join(f"'{ref}'" for ref in kan['merged_profiles']),
                  kan_incoming=kan['incoming_provisional_ref'])
    raw = {p.stem:p.read_text() for p in SQL.glob('*.sql')}
    raw.update({name:f'SELECT * FROM `__BASE__.{name}`\n' for name in PASSTHROUGH})
    paths = {}
    for name,sql in raw.items():
        for key,value in values.items():
            sql = sql.replace(f'__{key.upper()}__',value)
        paths[name] = write_sql(directory,name,sql)
    return paths


def publish():
    target = f'{PROJECT}:{DEST}'
    check(not (ROOT/'release.json').exists(),'Publication is already complete')
    check(subprocess.check_output(['gcloud','config','get-value','project'],text=True).strip()==PROJECT
          and subprocess.check_output(['gcloud','auth','list','--filter=status:ACTIVE',
                                       '--format=value(account)'],text=True).strip(),'Unexpected Cloud configuration')
    receipts = export()
    reviewed = read(REVIEW/'review-reports.json')
    base = read(BASELINE/'release.json')['manifest']
    check(base['state']=='validated' and digest(IMPORTER)==base['importer_sha256'],'Importer or baseline changed')
    prior = reviewed['cost']['cumulative_estimated_usd']
    base_ref = f"{PROJECT}.{base['release_id']}"
    baseline_schema = read(BASELINE/'output-schema.json')
    before = pins(base_ref,baseline_schema)
    (ROOT/'results').mkdir(exist_ok=True)
    (ROOT/'publication-ledger.jsonl').touch(exist_ok=True)
    save(ROOT/'inputs-before.json',before)
    sql = prepare_statements(base_ref,reviewed)
    history = entries(ROOT)
    check({(x['job'],x['event'].removesuffix('_submitted')) for x in history if x['event'].endswith('_submitted')}==
          {(x['job'],x['event'].removesuffix('_actual')) for x in history if x['event'].endswith('_actual')},
          'An outstanding publication job needs reconciliation')
    if not any(x['event']=='dataset_created' and x['dataset']==target for x in history):
        absent(target)
        result = bq('mk','--dataset','--description=Reviewed established-author merges, 2014-2026.',target)
        check(result.returncode==0,(result.stderr or result.stdout)[-500:])
        log(ROOT,event='dataset_created',dataset=target,location=REGION)
    dataset = verify_dataset(target,destination=DEST)
    check(not dataset.get('defaultTableExpirationMs'),'Publication dataset has a table expiration default')

    objects = {}
    for name,(_,schema) in PAYLOADS.items():
        payload = ROOT/'payload'/f'{name}.ndjson'
        check(digest(payload)==receipts[name]['sha256'],'Publication payload changed')
        check_artifact(ROOT,name,payload,schema,receipts[name]['rows'],entries(ROOT),destination=DEST)
        objects[name] = show(f'{target}.{name}')

    def run(name, *, dry_only=False, store=None):
        receipt = ROOT/'results'/f'{name}.json'
        ledger = entries(ROOT)
        plans = [row for row in ledger if row['event']=='query_plan' and row['stage']==name]
        completed = [row for row in ledger if row['event']=='query_actual' and row['stage']==name and not row['error']]
        if not dry_only and receipt.exists():
            check(plans and plans[-1]['query_hash']==digest(sql[name]) and len(completed)==1,
                  f'Saved query differs from receipt: {name}')
            return read(receipt)
        if store and completed:
            expected = dict(projectId=PROJECT,datasetId=DEST,tableId=store)
            info = parse(bq('show','-j',completed[0]['job']))
            config = info['configuration']['query']
            check(len(completed)==1 and info['status']['state']=='DONE' and not info['status'].get('errorResult')
                  and config['destinationTable']==expected and config['query'].strip()==sql[name].read_text().strip(),
                  'Unrecognized completed snapshot write')
            data = dict(job=completed[0]['job'],table=expected)
            save(receipt,data)
            return data
        if store:
            absent(f'{target}.{store}')
        return query(ROOT,name,sql[name],dry_only=dry_only,destination=DEST,prior=prior,extra_reads=before,
                     write_table=store,analysis_limit=18,cumulative_limit=BUDGET)

    run('merged_profiles_store',store='merged_profiles')
    objects['merged_profiles'] = show(f'{target}.merged_profiles')
    check(int(objects['merged_profiles']['numRows'])==reviewed['groups'],'Merged catalog count mismatch')

    for name in VIEWS:
        ref = f'{target}.{name}'
        want = sql[name].read_text().strip()
        created = [row for row in entries(ROOT) if row['event']=='view_created' and row['stage']==name]
        if not created:
            absent(ref)
            result = bq('mk','--use_legacy_sql=false','--view='+run(name,dry_only=True),ref)
            check(result.returncode==0,(result.stderr or result.stdout)[-500:])
            log(ROOT,event='view_created',stage=name,query_hash=digest(sql[name]))
        obj = show(ref)
        check(obj['type']=='VIEW' and obj['location']==REGION and not obj['view']['useLegacySql']
              and obj['view']['query'].strip()==want,f'Unexpected definition of {name}')
        check([(f['name'],f['type']) for f in obj['schema']['fields']]==
              [(f['name'],f['type']) for f in baseline_schema[name]['schema']['fields']],f'Schema changed for {name}')
        objects[name] = obj

    expect(run('audit_exact_delta'),dict(bylines=reviewed['moved_bylines'],assignment_errors=0,
           incomplete_or_held_retirees=0,held_positions=0),'Exact reviewed bylines')
    rows = run('audit_byline_summary')
    counts = Counter()
    years = []
    for row in rows:
        check(row['slice_end'] is not None and int(row['invalid'])==0,'Unexplained or ineligible byline')
        record = dict(slice_end=int(row['slice_end']),state=row['profile_state'],bylines=int(row['bylines']),
                      moved_bylines=int(row['moved_bylines']))
        counts[record['state']] += record['bylines']
        years.append(record)
    held = reviewed['held_bylines_preserved']
    check(counts==dict(grouped=reviewed['established_bylines_after']-held,grouped_on_hold=held,
                     provisional=reviewed['provisional_bylines_preserved'])
          and sum(counts.values())==reviewed['bylines_preserved']
          and sum(r['moved_bylines'] for r in years)==reviewed['moved_bylines'],'Corpus explanation/state counts changed')
    byline_summary = dict(total=sum(counts.values()),statuses=dict(counts),by_slice=years,
                          established_including_held=counts['grouped']+held,
                          moved_bylines=reviewed['moved_bylines'])
    save(ROOT/'byline-summary.json',byline_summary)
    expect(run('audit_profiles'),dict(profiles=reviewed['established_profiles_after'],
           unique_profiles=reviewed['established_profiles_after'],bylines=reviewed['established_bylines_after'],
           merge_errors=0,source_errors=0,active_retirees=0),'Published established catalog')
    expect(run('audit_redirects'),dict(redirects=reviewed['redirects_after'],unique_redirects=reviewed['redirects_after'],
           repointed=reviewed['graph']['existing_alias_targets_updated'],update_errors=0,
           missing_survivors=0,chained_targets=0),'Published redirects')
    expect(run('audit_kan_wang'),dict(in_merged_profile=5,exact_members=5,separate_active=1,sixth_redirects=0,
           incoming_preserved=1),'Reviewed Kan Wang partition')
    after = pins(base_ref,baseline_schema)
    check(after==before,'Source or prior release changed during publication')
    save(ROOT/'inputs-after.json',after)

    manifest = dict(release_id=DEST,state='validated',validated_at=now(),baseline_release=base['release_id'],source=WORK,
                    importer_sha256=base['importer_sha256'],reviewed_draft_sha256=APPROVED['draft.sqlite3'],
                    works=base['works'],authorships=sum(counts.values()),established_profiles=reviewed['established_profiles_after'],
                    established_bylines=reviewed['established_bylines_after'],existing_assigned_holds=held,
                    provisional_profiles=base['provisional_profiles'],provisional_bylines=counts['provisional'],
                    merged_groups=reviewed['groups'],retired_profiles=reviewed['retired_profiles'],
                    moved_bylines=reviewed['moved_bylines'],profile_redirects=reviewed['redirects_after'],
                    prior_standalone_hold_history=base['prior_standalone_hold_history'],vertex_ai_calls=0)
    marker = ROOT/'release_manifest.ndjson'
    if marker.exists():
        manifest['validated_at'] = read(marker)['validated_at']
        check(read(marker)==manifest,'Readiness payload changed')
    else:
        marker.write_text(json.dumps(manifest)+'\n')
    schema = [(k,'TIMESTAMP' if k=='validated_at' else 'INTEGER' if isinstance(v,int) else 'STRING') for k,v in manifest.items()]
    check_artifact(ROOT,'release_manifest',marker,schema,1,entries(ROOT),destination=DEST)
    objects['release_manifest'] = show(f'{target}.release_manifest')
    save(ROOT/'output-schema.json',{name:{k:obj[k] for k in FIELDS if k in obj} for name,obj in objects.items()})
    charged = [row for row in entries(ROOT) if row['event']=='query_actual']
    billed = sum(row['billed_bytes'] for row in charged)
    size = sum(int(obj['numBytes']) for obj in objects.values() if obj['type']=='TABLE')
    analysis = billed*RATE/TIB
    storage = size/GIB*STORAGE_USD_PER_GIB
    check(prior+analysis+storage<BUDGET,'Fresh budget exceeded')
    costs = dict(billed_bytes=billed,bigquery_jobs=len(charged),analysis_usd=analysis,batch_load_usd=0,logical_bytes=size,
                 monthly_storage_estimate_usd=storage,incremental_estimated_usd=analysis+storage,
                 cumulative_estimated_usd=prior+analysis+storage,remaining_usd=BUDGET-prior-analysis-storage,limit_usd=BUDGET,
                 rate_usd_tib=RATE,storage_usd_per_gib_month=STORAGE_USD_PER_GIB,vertex_ai_calls=0)
    save(ROOT/'cost-summary.json',costs)
    save(ROOT/'release.json',dict(dataset=target,region=REGION,manifest=manifest))
    print(json.dumps(dict(manifest=manifest,bylines=byline_summary,cost=costs),indent=2),flush=True)


if __name__ == '__main__':
    os.umask(0o077)
    publish()
