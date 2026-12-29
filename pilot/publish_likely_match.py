"""Publish the approved corpus-wide likely-match draft to a separately validated dataset."""
import json
import os
from pathlib import Path
import re
import subprocess

from .extract import GIB, PROJECT, RATE, REGION, TIB, bq, check
from .institution_extract import IMPORTER, WORK
from .profile_equilibrium import ref_of
from .likely_match_scale import ROOT as REVIEW
from .publish_equilibrium import ROOT as BASE
from .publish_2026 import absent, digest, log, now, parse, query, read, show
from .publish_orcid_misalignment import expand_references
from .publish_orcid_update import STORAGE_USD_PER_GIB, expect, verify_dataset
from .publish_post_correction import view_schema
from .publish_profiles import check_artifact, entries
from .publish_replay import write_sql
from .publish_seed_promotions import FIELDS, metadata
from .scope_reconciliation import save

ROOT = Path('reports/publish-likely-match-2014-2026-v1')
DEST = 'openalex_resolution_sept26_likely_match_2014_2026_v1'
SQL = Path(__file__).with_name('publish_likely_match_sql')
LIMIT = 150
ANALYSIS_LIMIT = 60
STORAGE_RESERVE = 10
BASE_VIEWS = (
    'group_profiles','provisional_profiles','provisional_index','profile_dispositions',
    'authorship_assignments','profile_redirects','provisional_redirects','author_profiles',
    'provisional_authorships','unresolved_reasons','standalone_authorships','provisional_names',
)
TABLES = ('profile_route_delta','affected_membership','affected_profile_stats')


def definitions(baseline, base_ref, dest, expected, transport, pins, *, repeat=False):
    templates = {p.stem:p.read_text() for p in SQL.glob('*.sql')}
    views = {name:f'SELECT * FROM `{base_ref}.{name}`' for name in baseline
             if name not in {*BASE_VIEWS,'release_manifest',*('attachment_delta','affected_membership','affected_profile_stats','profile_route_delta','route_decisions')}}
    for name in BASE_VIEWS:
        if name=='author_profiles':
            catalog = baseline[name]['view']['query']
            for table in ('group_profiles','provisional_profiles'):
                prior = f'`{base_ref}.{table}`'
                check(catalog.count(prior)==1,'Unknown prior author catalog')
                catalog = catalog.replace(prior,f'`{dest}.{table}`')
            views[name] = catalog
        else:
            views[name] = templates.pop(name)
    if repeat:
        views['authorship_assignments']=views['authorship_assignments'].replace(
            "'likely_match_", "'likely_match_repeat_").replace(
            'r.witness_profile,r.incoming,r.supporting,','r.witness_profile,r.incoming,r.supporting,r.path_refs,r.hops,')
        templates['audit_explanations']=templates['audit_explanations'].replace("'likely_match_'","'likely_match_repeat_'")
    for items in (views,templates):
        for name,value in items.items():
            items[name]=value.replace('__BASE__',base_ref).replace('__DEST__',dest).replace(
                '__EXPECTED__',expected).replace('__TRANSPORT__',transport).replace('__RAW__',WORK).strip()+'\n'
    views,templates=expand_references(views,templates,pins,dest)
    for name in ('authorship_assignments','provisional_authorships','standalone_authorships'):
        for field in ('evidence','explanation'):
            templates[f'preflight_{name}_{field}']=f'SELECT {field} FROM (\n{views[name]}\n)\n'
    return views,templates


def publish(*, repeat=False):
    if repeat:
        from .likely_match_repeat import ROOT as repeat_review
        root=Path('reports/publish-likely-match-repeat-2014-2026-v1')
        review=repeat_review
        base_path=ROOT
        destination='openalex_resolution_sept26_likely_match_repeat_2014_2026_v1'
        analysis_limit=35
        expected_catalog=78968076
        expected_routes=15864491
        policy='corpus_likely_match_repeat_v1'
    else:
        root,review,base_path,destination=ROOT,REVIEW,BASE,DEST
        analysis_limit=ANALYSIS_LIMIT
        expected_catalog=94832567
        expected_routes=12722309
        policy='corpus_likely_match_v1'

    if (root/'release.json').exists():
        check(read(root/'release.json')['manifest']['state']=='validated','Unrecognized release marker')
        return
    check(subprocess.check_output(['gcloud','config','get-value','project'],text=True).strip()==PROJECT
          and subprocess.check_output(['gcloud','auth','list','--filter=status:ACTIVE',
                                       '--format=value(account)'],text=True).strip(),'Unexpected Cloud project or account')
    summary=read(review/'summary.json')
    approved_sha=digest(review/'summary.json')
    latest=summary['census']
    archive=read(review/'profile-route-draft-archive.json')
    seal=read(review/'profile-route-draft.checkpoint.json')
    prior=summary['cost']['cumulative_estimated_usd']
    check(not summary['published'] and latest['bylines']==245510500 and latest['active_profiles']==expected_catalog
          and summary['net_profiles_retired']==archive['rows']==expected_routes and summary['redirects']['created_profiles']==0
          and summary['explanations']['incompatible_held_bylines_split']==0 and not summary['witnesses']['invalid']
          and digest(review/'profile-route-draft.jsonl.gz')==archive['sha256']
          and prior+analysis_limit+STORAGE_RESERVE<=LIMIT,'Reviewed draft or cumulative budget differs')
    if repeat:
        check(not summary['paths']['malformed'] and not summary['path_integrity']['missing_link_steps']
              and not summary['manual']['merged_verified_distinct_pairs'],'Repeat route paths failed validation')
    baseline=read(base_path/'output-schema.json')
    prior_release=read(base_path/'release.json')['manifest']
    check(prior_release['state']=='validated' and prior_release['importer_sha256']==digest(IMPORTER),
          'Importer or baseline release changed')
    base=f"{PROJECT}.{prior_release['release_id']}"
    dest,target=f'{PROJECT}.{destination}',f'{PROJECT}:{destination}'
    check(prior_release['release_id']==summary['baseline'],'Reviewed baseline changed')
    expected=ref_of(review,'45final_temp')
    transport=ref_of(review,'60transport_temp')
    transport_metadata=show(transport.replace('.',':',1))
    check(archive['table']==seal['signature']['table']==transport.replace('.',':',1)
          and transport_metadata['etag']==seal['signature']['etag']
          and int(transport_metadata['numRows'])==archive['rows'],'Approved transport changed')
    expected_metadata=show(expected.replace('.',':',1))
    check(expected_metadata['location']==REGION and int(expected_metadata['numRows'])==latest['bylines'],
          'Approved BigQuery snapshot unavailable or changed')
    expected_pin={k:expected_metadata[k] for k in FIELDS if k in expected_metadata}
    pins={f'{base}.{name}':obj for name,obj in baseline.items()} | {expected:expected_pin,transport:{k:transport_metadata[k] for k in FIELDS if k in transport_metadata}}
    pins[WORK]=read(base_path/'inputs-after.json')[WORK]
    views,queries=definitions(baseline,base,dest,expected,transport,pins,repeat=repeat)
    before=metadata(pins)
    for name in ('sql','results'):
        (root/name).mkdir(parents=True,exist_ok=True)
    (root/'publication-ledger.jsonl').touch(exist_ok=True)
    save(root/'budget-plan.json',dict(limit_usd=LIMIT,prior_estimated_usd=prior,analysis_max_usd=analysis_limit,
        first_month_storage_reserve_usd=STORAGE_RESERVE,previous_investigation_counter_reset=False,ai_calls=0))
    before_path=root/'inputs-before.json'
    if before_path.exists():
        check(read(before_path)==before,'Published inputs differ from the original publication pins')
    else:
        save(before_path,before)
    paths={name:write_sql(root/'sql',name,body) for name,body in (views|queries).items()}
    history=entries(root)
    check({x['job'] for x in history if x['event'].endswith('_submitted')}==
          {x['job'] for x in history if x['event'].endswith('_actual')},'A submitted job requires reconciliation')
    if not any(x['event']=='dataset_created' and x['dataset']==target for x in history):
        absent(target)
        command=bq('mk','--dataset',
            f'--description=Audited {policy} author profiles, 2014–2026. Consult release_manifest for validation state.',target)
        check(command.returncode==0,(command.stderr or command.stdout)[-500:])
        log(root,event='dataset_created',dataset=target,location=REGION)
    check(not verify_dataset(target,destination=destination).get('defaultTableExpirationMs'),'Publication has an expiration default')

    objects={}
    def note_table(name):
        obj=show(f'{target}.{name}')
        check(obj['type']=='TABLE' and obj['location']==REGION and not obj.get('expirationTime'),
              'Publication snapshot is not durable')
        objects[name]=obj
        size=sum(int(o['numBytes']) for o in objects.values() if o['type']=='TABLE')
        check(size*STORAGE_USD_PER_GIB/GIB<STORAGE_RESERVE,'First month storage reserve exceeded')
        return obj

    def run(name, *, store=None):
        receipt=root/'results'/f'{name}.json'
        stages=entries(root)
        success=[x for x in stages if x['event']=='query_actual' and x['stage']==name and not x['error']]
        if receipt.exists():
            check(len(success)==1 and any(x['event']=='query_plan' and x['stage']==name and
                  x['query_hash']==digest(paths[name]) for x in stages),'Saved job differs from the ledger')
            return read(receipt)
        if store and success:
            config=parse(bq('show','-j',success[0]['job']))['configuration']['query']
            expected_destination=dict(projectId=PROJECT,datasetId=destination,tableId=store)
            check(len(success)==1 and config['destinationTable']==expected_destination and
                  config['query'].strip()==paths[name].read_text().strip(),'Unrecognized table creation job')
            result=dict(job=success[0]['job'],table=expected_destination)
            save(receipt,result)
            return result
        if store:
            absent(f'{target}.{store}')
        return query(root,name,paths[name],destination=destination,prior=prior,extra_reads=pins,
            write_table=store,analysis_limit=analysis_limit,cumulative_limit=LIMIT,reserve=STORAGE_RESERVE)

    def preflight(name):
        path=paths[name]
        response=bq('query','--use_legacy_sql=false','--dry_run=true',path.read_text().strip())
        out=response.stdout+response.stderr
        match=re.search(r'(\d+) bytes',out) or re.search(r'"totalBytesProcessed"\s*:\s*"?(\d+)',out)
        check(response.returncode==0 and match,f'{name} failed dry run: {out[-500:]}')
        log(root,event='view_dry_run',stage=name,query_hash=digest(path),dry_bytes=int(match[1]))

    run('store_profile_route_delta',store='profile_route_delta')
    retired=archive['rows']
    check(int(note_table('profile_route_delta')['numRows'])==retired,'Published route count differs')
    routes=run('audit_routes')
    expect(routes,dict(routes=retired,unique_sources=retired,invalid=0),'Approved flat route graph')
    for name in TABLES[1:]:
        run(f'store_{name}',store=name)
        note_table(name)
    expect(run('audit_membership'),dict(profiles=int(routes[0]['active_targets']),invalid=0),'Affected membership')

    created={x['stage']:x for x in entries(root) if x['event']=='view_created'}
    for name,text in views.items():
        ref=f'{target}.{name}'
        if name not in created:
            absent(ref)
            if name in ('authorship_assignments','provisional_authorships','standalone_authorships'):
                for field in ('explanation','evidence'):
                    preflight(f'preflight_{name}_{field}')
            else:
                preflight(name)
            result=bq('mk','--use_legacy_sql=false','--view='+text.strip(),ref)
            check(result.returncode==0,(result.stderr or result.stdout)[-500:])
            log(root,event='view_created',stage=name,query_hash=digest(paths[name]))
        else:
            check(created[name]['query_hash']==digest(paths[name]),'Saved publication view changed')
        obj=show(ref)
        check(obj['type']=='VIEW' and obj['location']==REGION and obj['view']['query'].strip()==text.strip(),
              f'Published view differs: {name}')
        check(view_schema(obj['schema']['fields'],baseline[name]['type']=='TABLE')==
              view_schema(baseline[name]['schema']['fields'],baseline[name]['type']=='TABLE'),
              f'Published schema differs: {name}')
        objects[name]=obj

    positions=run('audit_positions')
    expect(positions,dict(positions=latest['bylines'],held=0,
        provisional=latest['provisional_bylines'],invalid=0),'Exact reviewed assignments')
    explanations=run('audit_explanations')
    updated=latest['bylines_moved']+summary['explanations']['holds_lifted']-summary['explanations']['held_bylines_moved']
    expect(explanations,dict(positions=latest['bylines'],empty_explanations=0,updated_explanations=updated),
           'One final explanation per byline')
    expect(run('audit_catalog'),dict(profiles=latest['active_profiles'],unique_profiles=latest['active_profiles'],
        positions=latest['bylines'],grouped_profiles=latest['established_profiles'],
        held_profiles=0,provisional_profiles=latest['provisional_profiles'],
        provisional_bylines=latest['provisional_bylines'],held_bylines=0,invalid=0),'Final author catalog')
    redirects=prior_release['profile_redirects']+retired
    expect(run('audit_redirects'),dict(redirects=redirects,unique_sources=redirects,invalid=0),'Redirect registry')
    expect(run('audit_orcid'),dict(corrections=prior_release['orcid_corrections']),'ORCID corrections')
    after=metadata(pins)
    check(before==after,'A source or prior release changed during publication')
    save(root/'inputs-after.json',after)

    manifest=dict(prior_release,release_id=destination,state='validated',validated_at=now(),
        baseline_release=prior_release['release_id'],reviewed_draft_sha256=approved_sha,
        route_archive_sha256=archive['sha256'],policy=policy,
        established_profiles=latest['established_profiles'],provisional_profiles=latest['provisional_profiles'],
        established_bylines=latest['bylines']-latest['provisional_bylines'],
        provisional_bylines=latest['provisional_bylines'],
        pending_missing_orcid_bylines=int(positions[0]['pending_missing_orcid']),
        profile_redirects=redirects,new_redirects=retired,
        retired_provisional_profiles=prior_release['provisional_profiles']-latest['provisional_profiles'],
        retired_established_profiles=prior_release['established_profiles']-latest['established_profiles'],
        merged_profile_groups=int(routes[0]['established_merge_targets']),
        moved_bylines=latest['bylines_moved'],newly_grouped_bylines=summary['explanations']['newly_established'],
        released_holds=summary['explanations']['holds_lifted'],released_hold_profiles=prior_release['held_profiles'],
        existing_assigned_holds=0,held_profiles=0,promoted_profiles=0,promoted_bylines=0,depleted_provisional_profiles=0,
        vertex_ai_calls=0)
    marker=root/'release_manifest.ndjson'
    if marker.exists():
        manifest['validated_at']=read(marker)['validated_at']
        check(read(marker)==manifest,'Readiness payload changed')
    else:
        marker.write_text(json.dumps(manifest)+'\n')
    schema=[(k,'TIMESTAMP' if k=='validated_at' else 'INTEGER' if isinstance(v,int) else 'STRING') for k,v in manifest.items()]
    check_artifact(root,'release_manifest',marker,schema,1,entries(root),destination=destination)
    note_table('release_manifest')
    save(root/'output-schema.json',{name:{k:obj[k] for k in FIELDS if k in obj} for name,obj in objects.items()})
    billed=sum(x['billed_bytes'] for x in entries(root) if x['event']=='query_actual')
    size=sum(int(obj['numBytes']) for obj in objects.values() if obj['type']=='TABLE')
    analysis=billed*RATE/TIB
    storage=size/GIB*STORAGE_USD_PER_GIB
    check(prior+analysis+storage<=LIMIT,'Publication budget exceeded')
    cost=dict(billed_bytes=billed,bigquery_analysis_usd=analysis,batch_load_usd=0,logical_storage_bytes=size,
              first_month_storage_estimated_usd=storage,incremental_estimated_usd=analysis+storage,
              cumulative_estimated_usd=prior+analysis+storage,remaining_usd=LIMIT-prior-analysis-storage,
              limit_usd=LIMIT,rate_usd_tib=RATE,storage_usd_per_gib_month=STORAGE_USD_PER_GIB,vertex_ai_calls=0)
    save(root/'cost-summary.json',cost)
    save(root/'release.json',dict(dataset=dest,manifest=manifest,cost=cost))
    print(json.dumps(dict(dataset=dest,cost=cost)),flush=True)


if __name__=='__main__':
    os.umask(0o077)
    publish()
