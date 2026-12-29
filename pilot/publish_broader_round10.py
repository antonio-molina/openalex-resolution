"""Publish the separately approved broader-retrieval round 10 draft."""
import json
import os
from pathlib import Path
import re

from .extract import GIB, PROJECT, RATE, REGION, TIB, bq, check
from .institution_extract import IMPORTER, WORK
from .profile_broader_scale import ROOT as REVIEW
from .profile_equilibrium import ledger, ref_of
from .publish_2026 import absent, digest, log, now, parse, query, read, show
from .publish_broader_prepare import DEST, PREP, ROOT, SQL
from .publish_likely_match import BASE_VIEWS
from .publish_orcid_misalignment import expand_references
from .publish_orcid_update import STORAGE_USD_PER_GIB, expect, verify_dataset
from .publish_post_correction import view_schema
from .publish_profiles import check_artifact, entries
from .publish_replay import write_sql
from .publish_seed_promotions import FIELDS, metadata
from .scope_reconciliation import save

BASE=Path('reports/publish-likely-match-repeat-2014-2026-v1')
ANALYSIS=26
STORAGE_RESERVE=12
TABLES=('assignment_delta','profile_route_delta','affected_membership','affected_profile_stats')


def definitions(baseline,base,dest,refs,pins):
    def substitute(text):
        for key,value in refs.items():
            text=text.replace(f'__{key.upper()}__',value)
        return text.strip()+'\n'
    views={name:f'SELECT * FROM `{base}.{name}`' for name in baseline
           if name not in {*BASE_VIEWS,*TABLES,'release_manifest'}}
    for name in BASE_VIEWS:
        if name=='author_profiles':
            catalog=baseline[name]['view']['query']
            for table in ('group_profiles','provisional_profiles'):
                prior=f'`{base}.{table}`'
                check(catalog.count(prior)==1,'Unknown baseline profile catalog')
                catalog=catalog.replace(prior,f'`{dest}.{table}`')
            views[name]=catalog
        else:
            views[name]=(SQL/f'{name}.sql').read_text()
    templates={p.stem:p.read_text() for p in SQL.glob('audit_*.sql')}
    templates.update({f'store_{name}':(SQL/f'store_{name}.sql').read_text() for name in TABLES})
    views={name:substitute(text) for name,text in views.items()}
    templates={name:substitute(text) for name,text in templates.items()}
    views,templates=expand_references(views,templates,pins,dest)
    for name in ('authorship_assignments','provisional_authorships','standalone_authorships'):
        for field in ('explanation','evidence'):
            templates[f'preflight_{name}_{field}']=f'SELECT {field} FROM (\n{views[name]}\n)'
    return views,templates


def main():
    os.umask(0o077)
    if (ROOT/'release.json').exists():
        check(read(ROOT/'release.json')['manifest']['state']=='validated','Unrecognized release checkpoint')
        return
    check(bq('show',f'{PROJECT}:openalex_sept26').returncode==0,'Check the Scitility Cloud CLI account')
    stats=read(REVIEW/'round-10.json')['after']
    review=read(REVIEW/'local-replay-audit.json')
    verified=read(PREP/'results/24_delta_audit.json')[0]
    retired=read(PREP/'results/27_retired_audit.json')[0]
    affected=read(PREP/'results/26_affected_audit.json')[0]
    prep_analysis=sum(int(r['billed'] or 0) for r in ledger(PREP))*RATE/TIB
    names=read(ROOT/'next-study'/'cost-summary.json')
    name_study=names['estimated_analysis_usd']+names['temporary_storage_estimated_usd']
    previous=read(REVIEW/'cost-summary.json')['cumulative_estimated_usd']
    prior=previous+prep_analysis+name_study
    release=read(BASE/'release.json')['manifest']
    new_routes=release['established_profiles']+release['provisional_profiles']-stats['active_profiles']
    check(int(verified['invalid'])==int(verified['no_change'])==int(retired['invalid'])==0 and
          int(retired['retired_refs'])==int(retired['unique_sources'])==new_routes and
          review['rounds']==[7,8,9,10] and review['final_active_profiles']==stats['active_profiles'] and
          release['state']=='validated' and release['importer_sha256']==digest(IMPORTER),
          'The approved exact overlay or source scope failed reconciliation')
    check(prior+ANALYSIS+STORAGE_RESERVE<=200,'The publication envelope exceeds the remaining balance')
    base=f"{PROJECT}.{release['release_id']}"
    dest=f'{PROJECT}.{DEST}'
    target=f'{PROJECT}:{DEST}'
    refs=dict(base=base,dest=dest,raw=WORK,
              expected=read(PREP/'source-refs.json')['final10'],
              assignment_delta=ref_of(PREP,'23_delta_temp'),route_delta=ref_of(PREP,'15redirects_temp'),
              membership_keys=ref_of(PREP,'25_affected_keys_temp'))
    baseline=read(BASE/'output-schema.json')
    pins={f'{base}.{name}':obj for name,obj in baseline.items()}
    pins[WORK]=read(BASE/'inputs-after.json')[WORK]
    for key in ('expected','assignment_delta','route_delta','membership_keys'):
        ref=refs[key]
        obj=show(ref.replace('.',':',1))
        check(obj['type']=='TABLE' and obj['location']==REGION,'Unexpected review table')
        pins[ref]={k:obj[k] for k in FIELDS if k in obj}
    check(int(pins[refs['expected']]['numRows'])==245510500 and
          int(pins[refs['assignment_delta']]['numRows'])==int(verified['positions']) and
          int(pins[refs['route_delta']]['numRows'])==new_routes,'The approved replay tables differ from their audit')
    views,queries=definitions(baseline,base,dest,refs,pins)
    before=metadata(pins)
    (ROOT/'sql').mkdir(exist_ok=True)
    (ROOT/'results').mkdir(exist_ok=True)
    (ROOT/'publication-ledger.jsonl').touch(exist_ok=True)
    save(ROOT/'inputs-before.json',before)
    save(ROOT/'publication-resume-cap.json',dict(previous_usd=previous,prep_analysis_usd=prep_analysis,name_study_usd=name_study,
         analysis_limit_usd=ANALYSIS,first_month_storage_reserve_usd=STORAGE_RESERVE,limit_usd=200))
    paths={name:write_sql(ROOT/'sql',name,text) for name,text in (views|queries).items()}
    history=entries(ROOT)
    check({x['job'] for x in history if x['event']=='query_submitted'}==
          {x['job'] for x in history if x['event']=='query_actual'},'A submitted job requires reconciliation')
    if not any(x['event']=='dataset_created' and x['dataset']==target for x in history):
        absent(target)
        command=bq('mk','--dataset',
            '--description=Audited author profile resolution through round 10, 2014–2026. Consult release_manifest for validation state.',target)
        check(command.returncode==0,(command.stderr or command.stdout)[-500:])
        log(ROOT,event='dataset_created',dataset=target,location=REGION)
    check(not verify_dataset(target,destination=DEST).get('defaultTableExpirationMs'),
          'Publication dataset has a table expiration default')
    objects={}

    def run(name,store=None):
        result=ROOT/'results'/f'{name}.json'
        stages=entries(ROOT)
        success=[x for x in stages if x['event']=='query_actual' and x['stage']==name and not x['error']]
        if result.exists():
            check(len(success)==1 and any(x['event']=='query_plan' and x['stage']==name and
                  x['query_hash']==digest(paths[name]) for x in stages),'A saved query differs from its receipt')
            return read(result)
        if store and success:
            config=parse(bq('show','-j',success[0]['job']))['configuration']['query']
            expected=dict(projectId=PROJECT,datasetId=DEST,tableId=store)
            check(len(success)==1 and config['destinationTable']==expected
                  and config['query'].strip()==paths[name].read_text().strip(),'Unrecognized table creation job')
            recovered=dict(job=success[0]['job'],table=expected)
            save(result,recovered)
            return recovered
        if store:
            absent(f'{target}.{store}')
        return query(ROOT,name,paths[name],destination=DEST,prior=prior,extra_reads=pins,write_table=store,
                     analysis_limit=ANALYSIS,cumulative_limit=200,reserve=STORAGE_RESERVE)

    def note_table(name):
        obj=show(f'{target}.{name}')
        check(obj['type']=='TABLE' and obj['location']==REGION and not obj.get('expirationTime'),
              'Publication snapshot is not durable')
        objects[name]=obj
        size=sum(int(x['numBytes']) for x in objects.values() if x['type']=='TABLE')
        check(size*STORAGE_USD_PER_GIB/GIB<STORAGE_RESERVE,'First month storage reserve exceeded')
        return obj

    for name in TABLES:
        run(f'store_{name}',store=name)
        note_table(name)
    check(int(objects['assignment_delta']['numRows'])==int(verified['positions'])
          and int(objects['profile_route_delta']['numRows'])==new_routes,'Published overlay has unexpected size')
    expect(run('audit_membership'),dict(affected_profiles=int(affected['profiles']),
           affected_bylines=int(affected['positions']),invalid=0),'Affected membership')
    created={x['stage']:x for x in entries(ROOT) if x['event']=='view_created'}
    for name,text in views.items():
        ref=f'{target}.{name}'
        if name not in created:
            absent(ref)
            checks=(f'preflight_{name}_explanation',f'preflight_{name}_evidence') if name in (
                'authorship_assignments','provisional_authorships','standalone_authorships') else (name,)
            for stage in checks:
                response=bq('query','--use_legacy_sql=false','--dry_run=true',paths[stage].read_text().strip())
                out=response.stdout+response.stderr
                match=re.search(r'(\d+) bytes',out) or re.search(r'"totalBytesProcessed"\s*:\s*"?(\d+)',out)
                check(response.returncode==0 and match,f'{stage} failed view preflight: {out[-500:]}')
                log(ROOT,event='view_dry_run',stage=stage,query_hash=digest(paths[stage]),dry_bytes=int(match[1]))
            result=bq('mk','--use_legacy_sql=false','--view='+text.strip(),ref)
            check(result.returncode==0,(result.stderr or result.stdout)[-500:])
            log(ROOT,event='view_created',stage=name,query_hash=digest(paths[name]))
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
    expect(positions,dict(positions=245510500,held=0,provisional=stats['provisional_bylines'],invalid=0),
           'Exact reviewed assignments')
    # The exact position audit proves the unique overlay join. Each side
    # supplies a nonempty explanation, so coalescing them is total.
    expect(run('audit_baseline_explanations'),dict(positions=245510500,empty_explanations=0,
           broader_reason_codes=0),'Inherited explanations')
    expect(run('audit_delta_explanations'),dict(positions=int(verified['positions']),empty_explanations=0,
           broader_reason_codes=int(verified['positions'])),'Updated explanations')
    expect(run('audit_catalog'),dict(profiles=stats['active_profiles'],unique_profiles=stats['active_profiles'],
           positions=245510500,grouped_profiles=stats['established_profiles'],held_profiles=0,
           provisional_profiles=stats['provisional_profiles'],provisional_bylines=stats['provisional_bylines'],
           held_bylines=0,invalid=0),'Final author catalog')
    redirect_total=release['profile_redirects']+new_routes
    expect(run('audit_redirects'),dict(redirects=redirect_total,unique_sources=redirect_total,
           missing_before=141612,missing_after=141612,live_sources=0),'Redirect key and destination registry')
    expect(run('audit_orcid'),dict(corrections=release['orcid_corrections']),'ORCID corrections')
    after=metadata(pins)
    check(after==before,'The source, draft inputs, or earlier releases changed during publication')
    save(ROOT/'inputs-after.json',after)

    manifest=dict(release,release_id=DEST,state='validated',validated_at=now(),baseline_release=release['release_id'],
       reviewed_draft_sha256=digest(REVIEW/'round-10.json'),route_archive_sha256=digest(REVIEW/'followup-replay.json'),
       policy='broader_retrieval_exact_orcid_round10_v1',reviewed_round=10,
       established_profiles=stats['established_profiles'],provisional_profiles=stats['provisional_profiles'],
       provisional_bylines=stats['provisional_bylines'],established_bylines=stats['established_bylines'],
       pending_missing_orcid_bylines=int(positions[0]['pending_missing_orcid']),profile_redirects=redirect_total,
       new_redirects=new_routes,legacy_unresolved_redirects=141612,
       retired_provisional_profiles=release['provisional_profiles']-stats['provisional_profiles'],
       retired_established_profiles=release['established_profiles']-stats['established_profiles'],
       newly_grouped_bylines=stats['established_bylines']-release['established_bylines'],
       moved_bylines=int(verified['positions']),existing_assigned_holds=0,held_profiles=0,released_holds=0,
       released_hold_profiles=0,promoted_profiles=0,promoted_bylines=0,vertex_ai_calls=0)
    path=ROOT/'release_manifest.ndjson'
    if path.exists():
        manifest['validated_at']=read(path)['validated_at']
        check(read(path)==manifest,'Release readiness payload changed')
    else:
        path.write_text(json.dumps(manifest)+'\n')
    schema=[(k,'TIMESTAMP' if k=='validated_at' else 'INTEGER' if isinstance(v,int) else 'STRING') for k,v in manifest.items()]
    check_artifact(ROOT,'release_manifest',path,schema,1,entries(ROOT),destination=DEST)
    note_table('release_manifest')
    save(ROOT/'output-schema.json',{name:{k:obj[k] for k in FIELDS if k in obj} for name,obj in objects.items()})
    billed=sum(x['billed_bytes'] for x in entries(ROOT) if x['event']=='query_actual')
    size=sum(int(obj['numBytes']) for obj in objects.values() if obj['type']=='TABLE')
    analysis=billed*RATE/TIB
    storage=size/GIB*STORAGE_USD_PER_GIB
    check(prior+analysis+storage<=200,'Publication budget exceeded')
    cost=dict(billed_bytes=billed,bigquery_publication_analysis_usd=analysis,preparation_and_study_analysis_usd=prep_analysis,
       source_name_study_analysis_usd=names['estimated_analysis_usd'],
       source_name_study_temporary_storage_estimated_usd=names['temporary_storage_estimated_usd'],
       first_month_storage_estimated_usd=storage,batch_load_usd=0,logical_storage_bytes=size,
       incremental_estimated_usd=prep_analysis+name_study+analysis+storage,cumulative_estimated_usd=prior+analysis+storage,
       remaining_usd=200-prior-analysis-storage,limit_usd=200,vertex_ai_calls=0)
    save(ROOT/'cost-summary.json',cost)
    save(ROOT/'release.json',dict(dataset=dest,manifest=manifest,cost=cost))
    print(json.dumps(dict(dataset=dest,cost=cost)),flush=True)


if __name__=='__main__':
    main()
