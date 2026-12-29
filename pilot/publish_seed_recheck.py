"""Publish the approved redirect-aware seed-affiliation recheck into a new dataset."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import gzip
import json
import os
from pathlib import Path
import re
import subprocess
from typing import Callable

from .extract import GIB, PROJECT, RATE, REGION, TIB, bq, check
from .institution_extract import IMPORTER, WORK
from .publish_2026 import absent, digest, log, now, parse, query, read, show
from .publish_competing_profiles import ROOT as BASE_REPORT, SQL as COMPETING_SQL
from .publish_orcid_update import (EXPECTED_ASSIGNMENT_COLUMNS, PASSTHROUGH, STORAGE_USD_PER_GIB,
                                   expect, verify_dataset)
from .publish_profiles import check_artifact, entries
from .publish_replay import write_sql
from .recheck_seed_affiliation import ROOT as REVIEW, RELEASE_REF, pins
from .scope_reconciliation import save

ROOT=Path('reports/publish-seed-affiliation-2014-2026-v1')
DEST='openalex_resolution_sept26_seed_affiliation_2014_2026_v1'
SQL=Path(__file__).with_name('publish_seed_recheck_sql')
ARCHIVE_SHA='3ee10ba215cd1ba09bab13df13ed6afd9bcbd5cffb14398ff9541c38f16ccb52'
PASSTHROUGH_VIEWS=(*PASSTHROUGH,'profile_redirects')
VIEWS=('authorship_assignments','group_profiles','author_profiles','standalone_authorships','unresolved_reasons',
       *PASSTHROUGH_VIEWS)


@dataclass(frozen=True)
class Publication:
    root: Path
    review: Path
    destination: str
    baseline: Path
    release_ref: str
    input_pins: Callable
    archive_sha: str
    draft_stage: str
    draft_name: str
    repeat: bool=False
    budget_checkpoint: Path | None=None
    checkpoint_groups: bool=False


ORIGINAL=Publication(ROOT,REVIEW,DEST,BASE_REPORT,RELEASE_REF,pins,ARCHIVE_SHA,'17draft_temp','seed_recheck_draft')


def verify_archive(config):
    directory=config.review/'archive'
    manifest=directory/'manifest.json'
    check(digest(manifest)==config.archive_sha,'Approved archive manifest changed')
    archive=read(manifest)
    reviewed=read(config.review/'summary.json')
    approved=reviewed['audit']['proposed'] if config.repeat else reviewed['draft']['proposed']
    retained=approved if config.repeat else reviewed['evaluated']
    check(archive['approved']==approved and archive['positions']==retained,
          'Archive and approved cohort totals differ')

    def check_part(part):
        file=directory/part['path']
        check(file.stat().st_size==part['bytes'] and digest(file)==part['sha256'],
              f'An approved archive part changed: {file.name}')

    with ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(check_part,archive['parts']))
    declined=[p for p in archive['parts'] if p['positions']!=p['approved']]
    sample=[r for r in read(REVIEW/'results/21review_sample.json') if r['decision']!='approved_draft']
    check(len(sample)==1,'Expected the previously retained unresolved case')
    if config.repeat:
        check(not declined,'The repeat archive contains an unapproved position')
        return archive,None,sample[0]
    check(len(declined)==1,'Expected the exact single declined case')
    with gzip.open(directory/declined[0]['path'],'rt') as stream:
        rejected=[r for line in stream for r in json.loads(line)['records'] if len(r)==6]
    check(len(rejected)==len(sample)==1 and f'{rejected[0][0]}:{rejected[0][1]}'==sample[0]['case_id']
          and rejected[0][3]==sample[0]['decision'],'Declined case differs from the review')
    return archive,rejected[0],sample[0]


def source_inputs(config):
    published=read(config.review/'inputs-after.json')
    check(read(config.review/'inputs-before.json')==published and config.input_pins()==published,
          'Current release differs from the approved recheck')
    baseline=read(config.baseline/'output-schema.json')
    refs={f'{config.release_ref}.{n}'.replace('.',':',1):baseline[n]
          for n in ('author_profiles','unresolved_reasons',*PASSTHROUGH_VIEWS)}
    history=read(config.review/'temporary-storage.json')
    draft=next(row for row in history if row['stage']==config.draft_stage)
    raw_ref=read(config.review/'temporary-inputs.json')['raw_core'].replace('.',':',1)
    expected=read(config.review/'summary.json')
    refs[draft['table']]=dict(location=REGION,numRows=str(draft['rows']),numBytes=str(draft['bytes']),
                              creationTime=str(draft['creation_ms']),expirationTime=str(draft['expiration_ms']))
    refs[raw_ref]=dict(location=REGION,numRows=str(expected['works']))
    fields=('tableReference','location','type','etag','lastModifiedTime','schema','view')
    observed={}
    with ThreadPoolExecutor(max_workers=5) as pool:
        for (ref,expectation),metadata in zip(refs.items(),pool.map(show,refs),strict=True):
            check(all(metadata.get(k)==v for k,v in expectation.items()),f'Object differs from the approved input: {ref}')
            observed[ref]={k:metadata[k] for k in fields if k in metadata}
    return published|observed,draft['table'].replace(':','.',1),raw_ref.replace(':','.',1)


def templates(config,draft,raw_core,declined,sample):
    ref=f'{PROJECT}.{config.destination}'
    reviewed=(config.review/'final_assignments.session.sql').read_text()
    approved_join=f'LEFT JOIN {config.draft_name} d'
    check(reviewed.count(approved_join)==1,'Reviewed assignment projection changed')
    assignments=reviewed.replace(approved_join,'LEFT JOIN `__DEST__.assignment_delta` d')
    statements={p.stem:p.read_text() for p in SQL.glob('*.sql')}
    statements.update({
        'authorship_assignments':assignments,
        'author_profiles':(COMPETING_SQL/'author_profiles.sql').read_text().replace('d.work_num','d.w')
             .replace('d.source_updated_at','d.ts').replace("d.author_offset\n AND d.reason_code='attach_after_profile_merge'",'d.k'),
        'unresolved_reasons':(COMPETING_SQL/'unresolved_reasons.sql').read_text().replace('d.work_num','d.w')
             .replace('d.source_updated_at','d.ts').replace("d.author_offset\n AND d.reason_code='attach_after_profile_merge'",'d.k'),
        'audit_profiles':(COMPETING_SQL/'audit_profiles.sql').read_text(),
        'audit_holds':(COMPETING_SQL/'audit_holds.sql').read_text(),
        'standalone_authorships':"SELECT * FROM `__DEST__.authorship_assignments` WHERE profile_state IN ('unresolved','held')\n",
        **{n:f'SELECT * FROM `__BASE__.{n}`\n' for n in PASSTHROUGH_VIEWS},
    })
    for name in ('author_profiles','unresolved_reasons'):
        check('d.k' in statements[name] and 'd.author_offset' not in statements[name],
              'Profile view did not adapt to the approved delta schema')
    check(re.fullmatch(r'https://openalex.org/W[0-9]+',sample['work_id']) is not None
          and re.fullmatch(r'[0-9TZ:.-]+',sample['source_updated_at']) is not None,
          'Unexpected literal in the archived decline')
    if config.repeat:
        start=statements['audit_archive'].index(' UNION ALL')
        end=statements['audit_archive'].index('\n), buckets',start)
        statements['audit_archive']=statements['audit_archive'][:start]+statements['audit_archive'][end:]
        statements['store_delta']=statements['store_delta'].replace(
             'SELECT d.*,','SELECT d.*,d.profile_ref AS reviewed_profile_ref,',1)
        statements['audit_full_fingerprint']=(config.review/'sql/56fingerprint.sql').read_text().replace(
             'FROM p2_delta_numeric','FROM `__DEST__.assignment_delta`')
    if config.checkpoint_groups:
        statements['baseline_group_checkpoint']='SELECT * FROM `__BASE__.group_profiles`\n'
        for name in ('group_profiles','audit_group_additions'):
            statements[name+'_checkpoint']=statements.pop(name).replace(
                '__BASE__.group_profiles','__DEST__.baseline_group_profiles')
    record=json.dumps(declined,separators=(',',':'))
    check(re.fullmatch(r'[0-9A-Za-z_,\[\]"+/=]+',record) is not None,'Malformed archive record')
    work=int(sample['work_id'].rsplit('/W',1)[-1])
    offset=int(sample['author_offset'])
    values={'DEST':ref,'BASE':config.release_ref,'DRAFT':draft,'RAW_CORE':raw_core,
            'DECLINED_WORK':str(work),'DECLINED_OFFSET':str(offset),
            'DECLINED_CASE':f'{work}:{offset}','DECLINED_RECORD':record,
            'DECLINED_TIMESTAMP':sample['source_updated_at']}
    directory=config.root/'sql'
    directory.mkdir(exist_ok=True)
    for name,sql in statements.items():
        for key,value in values.items():
            sql=sql.replace(f'__{key}__',value)
        statements[name]=write_sql(directory,name,sql)
    return statements


def reconcile_store(config,old,sql):
    result=config.root/'results/store_delta.json'
    executions=[e for e in old if e['event']=='query_actual' and e['stage']=='store_delta' and not e.get('error')]
    if result.exists() or not executions:
        return
    check(len(executions)==1,'Multiple source writes require review')
    job=executions[0]['job']
    info=parse(bq('show','-j',job))
    query_config=info['configuration']['query']
    target=dict(projectId=PROJECT,datasetId=config.destination,tableId='assignment_delta')
    check(info['status']['state']=='DONE' and not info['status'].get('errorResult')
          and query_config['destinationTable']==target and query_config['query'].strip()==sql.read_text().strip(),
          'Completed overlay write differs from the reviewed SQL')
    save(result,dict(job=job,table=target))
    log(config.root,event='write_reconciled',stage='store_delta',original_job=job)


def publish(config=ORIGINAL):
    root=config.root
    destination=config.destination
    target=f'{PROJECT}:{destination}'
    report_index=config.review/'review-reports.json'
    cost_file=report_index if config.repeat else config.review/'review/cost-summary.json'
    prior=read(cost_file)['cumulative_estimated_usd']
    if config.budget_checkpoint is not None:
        prior=max(prior,read(config.budget_checkpoint)['cumulative_estimated_usd'])
    approved=read(config.review/'summary.json')
    base=read(config.baseline/'release.json')['manifest']
    check(digest(IMPORTER)==base['importer_sha256'],'Exact importer SQL changed')
    check(subprocess.check_output(['gcloud','config','get-value','project'],text=True).strip()==PROJECT
          and subprocess.check_output(['gcloud','auth','list','--filter=status:ACTIVE',
                                       '--format=value(account)'],text=True).strip(),'Unexpected Cloud configuration')
    archive,declined,sample=verify_archive(config)
    before,draft,raw_core=source_inputs(config)
    save(root/'inputs-before.json',before)
    old=entries(root)
    check({e['job'] for e in old if e['event'].endswith('_submitted')}==
          {e['job'] for e in old if e['event'].endswith('_actual')},'An outstanding BigQuery job needs reconciliation')
    check(not (root/'release.json').exists(),'Publication is already complete')
    if not any(e['event']=='dataset_created' and e['dataset']==target for e in old):
        absent(target)
        command=bq('mk','--dataset','--description=Reviewed unique seed-affiliation attachments, 2014-2026.',target)
        check(command.returncode==0,(command.stderr or command.stdout)[-500:])
        log(root,event='dataset_created',dataset=target,location=REGION)
    verify_dataset(target,destination=destination)
    sql=templates(config,draft,raw_core,declined,sample)
    extra=(draft,raw_core,*(f'{config.release_ref}.{n}' for n in
           ('group_profiles','author_profiles','authorship_assignments','unresolved_reasons',*PASSTHROUGH_VIEWS)))

    def run(stage,dry=False,write_table=None):
        result=root/'results'/f'{stage}.json'
        if result.exists() and not dry:
            check(any(x['event']=='query_actual' and x['stage']==stage and not x.get('error') for x in old)
                  and any(x['event']=='query_plan' and x['stage']==stage and x['query_hash']==digest(sql[stage])
                          for x in old),'Saved audit differs from its query receipt')
            return read(result)
        return query(root,stage,sql[stage],dry_only=dry,destination=destination,prior=prior,extra_reads=extra,
                     write_table=write_table)

    reconcile_store(config,old,sql['store_delta'])
    if not (root/'results/store_delta.json').exists():
        absent(f'{target}.assignment_delta')
    run('store_delta',write_table='assignment_delta')
    delta=show(f'{target}.assignment_delta')
    check(delta['type']=='TABLE' and delta['location']==REGION and int(delta['numRows'])==archive['approved'],
          'Stored overlay has the wrong count or destination')
    objects={'assignment_delta':{k:delta[k] for k in ('tableReference','location','type','schema','numRows','numBytes')}}
    expect(run('audit_archive'),{k:archive[k] for k in ('buckets','positions','approved','h1','h2','h3','h4')},
           'Full approved archive')
    if config.repeat:
        expect(run('audit_full_fingerprint'),approved['fingerprints'],'Full reviewed decision fingerprints')
    approved_profiles=approved['audit']['profiles_touched'] if config.repeat else approved['draft']['profiles_touched']
    rerouted=0 if config.repeat else approved['draft']['redirected']
    expect(run('audit_delta'),dict(positions=archive['approved'],unique_positions=archive['approved'],
           profiles_touched=approved_profiles,rerouted=rerouted,
           invalid_source=0,invalid_recipient=0,invalid_evidence=0),'Exact positions, recipients, redirects, holds and evidence')

    schemas=read(config.baseline/'output-schema.json')
    if config.checkpoint_groups:
        run('baseline_group_checkpoint',write_table='baseline_group_profiles')
        source=show(f'{target}.baseline_group_profiles')
        check(source['type']=='TABLE' and int(source['numRows'])==base['grouped_profiles'],
              'Baseline profile checkpoint count differs from the release')
        objects['baseline_group_profiles']={k:source[k] for k in ('tableReference','location','type','schema','numRows','numBytes')}
    for name in VIEWS:
        obj_ref=f'{target}.{name}'
        stage='group_profiles_checkpoint' if config.checkpoint_groups and name=='group_profiles' else name
        if not any(e['event']=='view_created' and e['stage']==stage for e in old):
            absent(obj_ref)
            statement=run(stage,dry=True)
            result=bq('mk','--use_legacy_sql=false','--view='+statement,obj_ref)
            check(result.returncode==0,(result.stderr or result.stdout)[-500:])
            log(root,event='view_created',stage=stage,query_hash=digest(sql[stage]))
        obj=show(obj_ref)
        check(obj['type']=='VIEW' and obj['location']==REGION and not obj['view']['useLegacySql']
              and obj['view']['query'].strip()==sql[stage].read_text().strip(),'Unexpected view definition')
        old_fields=schemas[name]['schema']['fields']
        check([(f['name'],f['type']) for f in obj['schema']['fields']]==[(f['name'],f['type']) for f in old_fields],
              f'Output shape differs from its baseline: {name}')
        if name=='authorship_assignments':
            check(tuple(f['name'] for f in obj['schema']['fields'])==EXPECTED_ASSIGNMENT_COLUMNS,
                  'Output must expose one current explanation')
        objects[name]={k:obj[k] for k in ('tableReference','location','type','schema')}

    final=approved['final'] if config.repeat else approved['projected_final']
    prior_attachments = base.get('cumulative_seed_affiliation_attachments', base.get('existing_profile_attachments', 0))
    cumulative_attachments = archive['approved'] + (prior_attachments if config.repeat else 0)
    live_attachments=archive['approved']+base.get('live_seed_affiliation_attachments',prior_attachments) if config.repeat else archive['approved']
    expect(run('audit_final'),dict(positions=final['positions'],held=final['held'],unresolved=final['unresolved'],
           grouped=final['grouped'],missing=0,bad_retired_refs=0,appended=live_attachments),
           'Final assignments and explanations')
    expect(run('audit_profiles'),dict(shared_profiles=base['grouped_profiles'],positions=final['positions'],
           grouped=final['grouped'],held_standalone=base['standalone_held'],unresolved=final['unresolved']),
           'Published author profile totals')
    expect(run('audit_group_additions_checkpoint' if config.checkpoint_groups else 'audit_group_additions'),dict(profiles=approved_profiles,invalid=0),
           'Affected author profile identity and membership totals')
    expect(run('audit_holds'),dict(positions=final['held'],mismatches=0,
           doi_only_positions=base['doi_only_held_authorships']),'Preserved holds including DOI-only positions')
    expect(run('audit_declined'),dict(positions=1,mismatches=0),'Unchanged declined position')
    check(source_inputs(config)[0]==before,'Previously published or raw input changed')
    save(root/'inputs-after.json',before)

    marker=dict(release_id=destination,state='validated',validated_at=now(),baseline_release=base['release_id'],source=WORK,
        importer_sha256=base['importer_sha256'],archive_manifest_sha256=config.archive_sha,
        works=base['works'],authorships=final['positions'],changed_authorships=archive['approved'],
        grouped_profiles=base['grouped_profiles'],grouped_authorships=final['grouped'],held_authorships=final['held'],
        standalone_unresolved=final['unresolved'],standalone_held=base['standalone_held'],profile_redirects=base['profile_redirects'],
        doi_only_works=base['doi_only_works'],doi_only_held_authorships=base['doi_only_held_authorships'],
        missing_orcid_unresolved=base['missing_orcid_unresolved']-archive['approved'],
        existing_profile_attachments=archive['approved'],redirected_attachments=rerouted,
        profiles_touched=approved_profiles,declined_preserved=1,new_profiles=0)
    if config.repeat:
        marker['cumulative_seed_affiliation_attachments']=cumulative_attachments
        if 'live_seed_affiliation_attachments' in base:
            marker['live_seed_affiliation_attachments']=live_attachments
    manifest=root/'release_manifest.ndjson'
    if manifest.exists():
        marker['validated_at']=read(manifest)['validated_at']
        check(read(manifest)==marker,'Saved manifest does not describe this publication')
    else:
        manifest.write_text(json.dumps(marker)+'\n')
    schema=[(k,'TIMESTAMP' if k=='validated_at' else 'INTEGER' if isinstance(v,int) else 'STRING') for k,v in marker.items()]
    objects['release_manifest']=check_artifact(root,'release_manifest',manifest,schema,1,old,destination=destination)
    save(root/'output-schema.json',objects)
    billed=sum(e['billed_bytes'] for e in entries(root) if e['event']=='query_actual')
    size=sum(int(obj['numBytes']) for obj in objects.values() if obj['type']=='TABLE')
    analysis=billed*RATE/TIB
    storage=size/GIB*STORAGE_USD_PER_GIB
    save(root/'cost-summary.json',dict(billed_bytes=billed,analysis_usd=analysis,batch_load_usd=0,logical_bytes=size,
        monthly_storage_estimate_usd=storage,incremental_estimated_usd=analysis+storage,
        cumulative_estimated_usd=prior+analysis+storage,remaining_usd=300-prior-analysis-storage,
        rate_usd_tib=RATE,storage_usd_per_gib_month=STORAGE_USD_PER_GIB,vertex_ai_calls=0))
    save(root/'release.json',dict(dataset=target,region=REGION,manifest=marker))


if __name__=='__main__':
    os.umask(0o077)
    (ROOT/'results').mkdir(mode=0o700,parents=True,exist_ok=True)
    (ROOT/'publication-ledger.jsonl').touch(exist_ok=True)
    publish()
