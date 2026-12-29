"""Publish the approved ORCID account-index draft into its own immutable release."""
import json
import os
import re
from pathlib import Path
import subprocess

from .account_index_scale import ROOT as REVIEW
from .extract import GIB, PROJECT, RATE, REGION, TIB, bq, check
from .full_export import temporary_table
from .institution_extract import IMPORTER, WORK
from .newest_profile_pilot import BASE
from .publish_2026 import absent, digest, log, now, parse, query, read, show
from .publish_orcid_misalignment import expand_references
from .publish_orcid_update import STORAGE_USD_PER_GIB, expect, verify_dataset
from .publish_post_correction import view_schema
from .publish_profiles import check_artifact, entries
from .publish_replay import write_sql
from .publish_seed_promotions import FIELDS, metadata, schema_shape
from .scope_reconciliation import save

ROOT=Path('reports/publish-account-index-2014-2026-v1')
SQL=Path(__file__).with_name('publish_account_index_sql')
DEST='openalex_resolution_sept26_account_index_2014_2026_v1'
REASON_CODE='compatible_indexed_orcid_complete_link_v1'
DESCRIPTION='Reviewed OpenAlex 2014–2026 ORCID account-index profiles. Validation is recorded in release_manifest.'
APPROVED={
    'review-reports.json':'58b32a220be1d25c2639399c8f50c245a5425254ef9b43e4aea3ee061f3b22ca',
    'summary.json':'493611a063e610fa1be47262edda2fa34888b0d93c88870f79936e91dca650d4',
    'archive-receipt.json':'2e79b9b6775cc03a965cb8d478118f848cbebfa9c139ffa6cf5b19e074dbb57a',
    'sql/draft_assignment_projection.sql':'c7a45213ea48a177dcfa585da3dafa635b5bf6cb33c5bc64a55252f9b97a0ca5',
}
DRAFT={'draft_routes':'27routes_temp','draft_positions':'20positions_temp','draft_corpus':'11corpus_temp'}
LIMIT=150
ANALYSIS=26
RESERVE=2
EVIDENCE_VIEWS={'authorship_assignments','standalone_authorships'}


def compatible_evidence(sql):
    return re.sub(r'PARSE_JSON\(([a-z]+\.[a-z_]+)\)',
                  r"PARSE_JSON(\1,wide_number_mode=>'round')",sql)


def definitions(base,dest,baseline,pins,refs):
    views={name:f'SELECT * FROM `{base}.{name}`\n' for name,item in baseline.items() if item['type']=='VIEW'}
    audit={}
    for path in SQL.glob('*.sql'):
        (audit if path.stem.startswith(('store_','audit_')) else views)[path.stem]=path.read_text().replace('compatible_indexed_orcid_complete_link_v1',REASON_CODE)
    views['authorship_assignments']=(REVIEW/'sql/draft_assignment_projection.sql').read_text().replace(
        'LEFT JOIN indexed_routes r',f'LEFT JOIN `{dest}.account_merge_routes` r')
    views['approved_orcid_corrections']=f'SELECT * FROM `{base}.approved_orcid_corrections`\n'
    views['orcid_hold_releases']=f'SELECT * FROM `{base}.orcid_hold_releases`\n'
    later=['provisional_authorships','unresolved_reasons','author_profiles']
    views={**{k:v for k,v in views.items() if k not in later},**{k:views[k] for k in later}}

    def fill(items):
        result={}
        for name,sql in items.items():
            for key,ref in dict(base=base,dest=dest,**refs).items():
                sql=sql.replace(f'__{key.upper()}__',ref)
            result[name]=sql
        return result

    views,audit=expand_references(fill(views),fill(audit),pins,dest)
    for name in EVIDENCE_VIEWS:
        views[name]=compatible_evidence(views[name])
    for name in ('authorship_assignments','provisional_authorships','standalone_authorships'):
        for field in ('evidence','explanation'):
            audit[f'preflight_{name}_{field}']=f'SELECT {field} FROM (\n{views[name]}\n)\n'
    return views,audit


def publish():
    if (ROOT/'release.json').exists():
        check(read(ROOT/'release.json')['manifest']['state']=='validated','Unrecognized release marker')
        return
    check(subprocess.check_output(['gcloud','config','get-value','project'],text=True).strip()==PROJECT
          and subprocess.check_output(['gcloud','auth','list','--filter=status:ACTIVE',
                                       '--format=value(account)'],text=True).strip(),'Unexpected Cloud configuration')
    check(all(digest(REVIEW/file)==sha for file,sha in APPROVED.items()),'Approved review artifact changed')
    review=read(REVIEW/'summary.json')
    old=read(BASE/'release.json')['manifest']
    check(old['state']=='validated' and old['authorships']==review['before']['positions']
          and old['importer_sha256']==digest(IMPORTER),'Importer or release differs')
    routes,counts,redirects=(review[k] for k in ('routes','after_draft','redirects'))
    check(not review['published'] and review['unchanged_inputs'] and not any(
          routes[k] for k in ('invalid_route','invalid_state','protected_moves','invalid_proof'))
          and not any(review['membership'][k] for k in ('work_conflicts','account_conflicts','doi_conflicts'))
          and redirects['existing_redirects']==old['profile_redirects']
          and review['coverage']['scored_accounts']==review['coverage']['expected']
          and read(REVIEW/'inputs-before.json')==read(REVIEW/'inputs-after.json'),'Unverified approved draft')
    archive=read(REVIEW/'archive-receipt.json')
    check(archive['sha256']==digest(REVIEW/'draft-routes.sqlite3') and archive['rows']==routes['routes']
          and archive['moved_bylines']==routes['moved'],'Approved draft archive differs')
    base=f"{PROJECT}.{old['release_id']}"
    dest=f'{PROJECT}.{DEST}'
    target=f'{PROJECT}:{DEST}'
    baseline=read(BASE/'output-schema.json')
    pins={f'{base}.{name}':obj for name,obj in baseline.items()}
    pins[WORK]=read(BASE/'inputs-after.json')[WORK]
    refs={}
    sizes=read(REVIEW/'temporary-storage.json')['tables']
    for key,stage in DRAFT.items():
        job=read(REVIEW/'results'/f'{stage}.json')['job']
        ref=temporary_table(job).replace(':','.',1)
        if key=='draft_routes':
            check(job==archive['job'] and int(sizes[stage]['numRows'])==archive['rows'],'Draft table differs from archive')
        pins[ref]=sizes[stage]
        refs[key]=ref
    views,audit=definitions(base,dest,baseline,pins,refs)
    before=metadata(pins)
    (ROOT/'results').mkdir(mode=0o700,parents=True,exist_ok=True)
    (ROOT/'sql').mkdir(exist_ok=True)
    (ROOT/'publication-ledger.jsonl').touch(exist_ok=True)
    save(ROOT/'inputs-before.json',before)
    sql={name:write_sql(ROOT/'sql',name,text) for name,text in (views|audit).items()}
    prior=review['costs']['estimated_cumulative_usd']
    check(prior+ANALYSIS+RESERVE<=LIMIT,'Publication budget envelope is insufficient')
    save(ROOT/'budget-plan.json',dict(prior_estimated_usd=prior,limit_usd=LIMIT,
         maximum_analysis_usd=ANALYSIS,maximum_first_month_storage_usd=RESERVE))
    ledger=entries(ROOT)
    check({x['job'] for x in ledger if x['event'].endswith('_submitted')}==
          {x['job'] for x in ledger if x['event'].endswith('_actual')},'A publication job needs reconciliation')
    if not any(x['event']=='dataset_created' and x['dataset']==target for x in ledger):
        absent(target)
        command=bq('mk','--dataset',
                   '--description='+DESCRIPTION,
                   target)
        check(command.returncode==0,(command.stderr or command.stdout)[-500:])
        log(ROOT,event='dataset_created',dataset=target,location=REGION)
    dataset=verify_dataset(target,destination=DEST)
    check(not dataset.get('defaultTableExpirationMs'),'Publication dataset has an expiration default')

    def run(name,dry=False,store=None):
        receipt=ROOT/'results'/f'{name}.json'
        history=entries(ROOT)
        success=[x for x in history if x['event']=='query_actual' and x['stage']==name and not x['error']]
        if receipt.exists() and not dry:
            check(len(success)==1 and any(x['event']=='query_plan' and x['stage']==name and
                                         x['query_hash']==digest(sql[name]) for x in history),'Saved job differs from ledger')
            return read(receipt)
        if store and success:
            config=parse(bq('show','-j',success[0]['job']))['configuration']['query']
            expected=dict(projectId=PROJECT,datasetId=DEST,tableId=store)
            check(len(success)==1 and config['destinationTable']==expected and
                  config['query'].strip()==sql[name].read_text().strip(),'Unrecognized completed snapshot write')
            data=dict(job=success[0]['job'],table=expected)
            save(receipt,data)
            return data
        if store:
            absent(f'{target}.{store}')
        return query(ROOT,name,sql[name],dry_only=dry,destination=DEST,prior=prior,extra_reads=pins,
                     write_table=store,analysis_limit=ANALYSIS,cumulative_limit=LIMIT,reserve=RESERVE)

    objects={}
    for name,n in (('account_merge_routes',routes['routes']),
                   ('merged_profile_history',review['membership']['participating_bylines']),
                   ('merged_profile_stats',routes['targets'])):
        run('store_'+name,store=name)
        obj=show(f'{target}.{name}')
        check(obj['type']=='TABLE' and obj['location']==REGION and not obj.get('expirationTime')
              and int(obj['numRows'])==n,'Snapshot table count or storage differs')
        objects[name]=obj
        check(sum(int(o['numBytes']) for o in objects.values())/GIB*STORAGE_USD_PER_GIB<RESERVE,
              'Publication storage budget exceeded')
    check(schema_shape(objects['account_merge_routes']['schema']['fields'])==
          schema_shape(before[refs['draft_routes']]['schema']['fields']),'Reviewed route schema changed')
    expect(run('audit_routes'),dict(routes=routes['routes'],sources=routes['distinct_sources'],
           moved=routes['moved'],missing=0,extra=0),'Approved route snapshot')
    expect(run('audit_history'),dict(profiles=routes['targets'],bylines=review['membership']['participating_bylines'],
                                     errors=0),'Rebuilt profile memberships')

    created={x['stage']:x for x in entries(ROOT) if x['event'] in {'view_created','view_evidence_compatibility'}}
    for name,text in views.items():
        ref=f'{target}.{name}'
        if name not in created:
            absent(ref)
            if 'preflight_'+name+'_evidence' in sql:
                for field in ('evidence','explanation'):
                    run(f'preflight_{name}_{field}',dry=True)
            else:
                run(name,dry=True)
            outcome=bq('mk','--use_legacy_sql=false','--view='+text.strip(),ref)
            check(outcome.returncode==0,(outcome.stderr or outcome.stdout)[-500:])
            log(ROOT,event='view_created',stage=name,query_hash=digest(sql[name]))
        elif created[name]['query_hash']!=digest(sql[name]):
            previous=ROOT/'sql'/f'{name}.before_numeric_compatibility.sql'
            check(name in EVIDENCE_VIEWS and previous.exists() and digest(previous)==created[name]['query_hash']
                  and compatible_evidence(previous.read_text())==text,'Unrecognized publication schema revision')
            actual=show(ref)['view']['query'].strip()
            if actual!=text.strip():
                check(actual==previous.read_text().strip(),'Unexpected pre-existing view definition')
                for field in ('evidence','explanation'):
                    run(f'preflight_{name}_{field}',dry=True)
                outcome=bq('update','--use_legacy_sql=false','--view='+text.strip(),ref)
                check(outcome.returncode==0,(outcome.stderr or outcome.stdout)[-500:])
            log(ROOT,event='view_evidence_compatibility',stage=name,query_hash=digest(sql[name]),
                prior_query_hash=digest(previous))
        obj=show(ref)
        check(obj['type']=='VIEW' and obj['location']==REGION and obj['view']['query'].strip()==text.strip()
              and view_schema(obj['schema']['fields'],baseline[name]['type']=='TABLE')==
              view_schema(baseline[name]['schema']['fields'],baseline[name]['type']=='TABLE'),
              f'Published view or schema differs: {name}')
        objects[name]=obj

    provisional_profiles=old['provisional_profiles']-routes['routes']
    expect(run('audit_assignments'),{k:counts[k] for k in ('positions','grouped','provisional','held','moved')}|dict(invalid=0),
           'Published byline states')
    check(run('audit_keys_expected')==run('audit_keys_published'),'Published assignments differ from approved routes')
    expect(run('audit_final_evidence'),dict(moved=routes['moved'],invalid=0),'Final assignment explanations and evidence')
    expect(run('audit_catalog'),dict(refs=old['established_profiles']+provisional_profiles,
               positions=old['authorships'],grouped=old['established_profiles']-old['held_profiles'],
               held=old['held_profiles'],provisional=provisional_profiles,provisional_bylines=counts['provisional'],
               held_bylines=counts['held'],invalid=0),'Published catalog counts')
    expected_redirects=redirects['existing_redirects']+routes['routes']
    expect(run('audit_redirects'),dict(redirects=expected_redirects,invalid=0),'Published redirects')
    expect(run('audit_orcid'),dict(corrections=old['orcid_corrections'],invalid=0),'Preserved raw and effective ORCIDs')
    after=metadata(pins)
    check(before==after,'Source or prior release changed during publication')
    save(ROOT/'inputs-after.json',after)

    manifest=dict(old,release_id=DEST,baseline_release=old['release_id'],validated_at=now(),
        reviewed_draft_sha256=APPROVED['review-reports.json'],route_archive_sha256=archive['sha256'],
        established_bylines=counts['grouped']+counts['held'],existing_assigned_holds=counts['held'],
        provisional_profiles=provisional_profiles,provisional_bylines=counts['provisional'],
        profile_redirects=expected_redirects,merged_profile_groups=routes['targets'],moved_bylines=routes['moved'],
        newly_grouped_bylines=routes['established_moves'],new_redirects=routes['routes'],
        promoted_profiles=0,promoted_bylines=0,retired_provisional_profiles=routes['routes'],
        released_holds=0,released_hold_profiles=0,baseline_hold_overlay_sha256=old['hold_overlay_sha256'],
        vertex_ai_calls=0)
    marker=ROOT/'release_manifest.ndjson'
    if marker.exists():
        manifest['validated_at']=read(marker)['validated_at']
        check(manifest==read(marker),'Readiness manifest changed')
    else:
        marker.write_text(json.dumps(manifest)+'\n')
    schema=[(k,'TIMESTAMP' if k=='validated_at' else 'INTEGER' if isinstance(v,int) else 'STRING') for k,v in manifest.items()]
    check_artifact(ROOT,'release_manifest',marker,schema,1,entries(ROOT),destination=DEST)
    objects['release_manifest']=show(f'{target}.release_manifest')
    save(ROOT/'output-schema.json',{name:{k:obj[k] for k in FIELDS if k in obj} for name,obj in objects.items()})
    billed=sum(x['billed_bytes'] for x in entries(ROOT) if x['event']=='query_actual')
    logical=sum(int(obj['numBytes']) for obj in objects.values() if obj['type']=='TABLE')
    storage=logical/GIB*STORAGE_USD_PER_GIB
    analysis=billed*RATE/TIB
    cumulative=prior+analysis+storage
    check(cumulative<LIMIT,'Publication budget exceeded')
    save(ROOT/'cost-summary.json',dict(billed_bytes=billed,analysis_usd=analysis,batch_load_usd=0,logical_bytes=logical,
         monthly_storage_estimate_usd=storage,incremental_estimated_usd=analysis+storage,cumulative_estimated_usd=cumulative,
         remaining_usd=LIMIT-cumulative,limit_usd=LIMIT,rate_usd_tib=RATE,
         storage_usd_per_gib_month=STORAGE_USD_PER_GIB,vertex_ai_calls=0))
    save(ROOT/'byline-summary.json',counts)
    save(ROOT/'release.json',dict(dataset=target,region=REGION,manifest=manifest))


if __name__=='__main__':
    os.umask(0o077)
    publish()
