"""Publish the approved provisional corpus as an audited private BigQuery release."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess

from .extract import GIB, PROJECT, RATE, REGION, TIB, bq, check
from .institution_extract import IMPORTER, WORK
from .provisional_scale import ROOT as REVIEW, RELEASE, BUDGET
from .publish_2026 import absent, digest, log, now, parse, query, read, show
from .publish_orcid_update import EXPECTED_ASSIGNMENT_COLUMNS, STORAGE_USD_PER_GIB, expect, verify_dataset
from .publish_profiles import check_artifact, entries
from .publish_replay import write_sql
from .scope_reconciliation import save

ROOT=Path('reports/publish-provisional-2014-2026-v1')
DEST='openalex_resolution_sept26_provisional_2014_2026_v1'
SQL=Path(__file__).with_name('publish_provisional_sql')
BASE=read(RELEASE/'release.json')['dataset'].replace(':','.',1)
ARCHIVE_SHA='8da1690adfc3caa8b096cc78555516624a4bfe4d9125e0e04c76015b63dddcef'
APPROVED_FILES={
    'draft_assignments.sql':'786aa0ec9cbad1979e4d9070b597e64ffb4a8ae69dbe258c9b2715f4f701e98d',
    'draft_provisional_redirects.sql':'eb8a11be6a30a7007db96a8f69dc0151ddfa3472e532e02c97dcdc817bca8311',
    'results/57journal_selection_keys.json':'1d1222ce2c308b00b5a2f1e2a7850d63bbed0ac453083250a1104064fbd8235a',
}
HOLDS=('multiple_orcid_holds','profile_hold_events','case_profile_holds','doi_only_affiliation_holds')
LEGACY_RELEASES=(
    RELEASE,Path('reports/seed-affiliation-iteration-01/round-02/release'),
    Path('reports/seed-affiliation-iteration-01/round-01/release'),
    Path('reports/publish-seed-affiliation-repeat-02-2014-2026-v1'),
    Path('reports/publish-seed-affiliation-repeat-2014-2026-v1'),
    Path('reports/publish-seed-affiliation-2014-2026-v1'),
    Path('reports/publish-competing-2014-2026-v1'),
)
FIELDS=('tableReference','location','type','etag','lastModifiedTime','schema','view','numRows','numBytes','expirationTime')


def verify_review():
    summary=read(REVIEW/'summary.json')
    check(summary['state']=='audited_unpublished' and summary['cost']['vertex_ai_calls']==0,'Missing approved rules-only draft')
    archive_path=REVIEW/'archive/manifest.json'
    check(digest(archive_path)==ARCHIVE_SHA and all(digest(REVIEW/name)==sha for name,sha in APPROVED_FILES.items()),
          'Approved artifact changed')
    manifest=read(archive_path)
    checksum=read(REVIEW/'results/60compact_archive_audit.json')[0]
    check(all(manifest[k]==int(v) for k,v in checksum.items()),
          'Approved archive checksums differ from the audited draft')
    expected=summary['attachments']['attachments']+summary['splits']['reassigned_bylines']+sum(
        item['bylines'] for item in summary['provisional_groups'].values())
    check(manifest['positions']==manifest['approved']==expected,'Approved archive size changed')

    def verify(part):
        path=REVIEW/'archive'/part['path']
        check(path.stat().st_size==part['bytes'] and digest(path)==part['sha256'],'Approved archive part changed')

    with ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(verify,manifest['parts']))
    return summary


def legacy_objects():
    views, sources = {}, {}
    for directory in LEGACY_RELEASES:
        release=read(directory/'release.json')['dataset'].replace(':','.',1)
        objects=read(directory/'output-schema.json')
        ref=f'{release}.authorship_assignments'
        views[ref]=(directory/'sql/authorship_assignments.sql').read_text().strip()
        sources[ref]=objects['authorship_assignments']
        sources[f'{release}.assignment_delta']=objects['assignment_delta']
    return views,sources


def expand_legacy(sql,views):
    for ref,body in views.items():
        check(sql.count(f'`{ref}`')==1,'Unexpected legacy authorship dependency')
        body=body.replace('PARSE_JSON(d.evidence_json)',
                          'COALESCE(SAFE.PARSE_JSON(d.evidence_json),TO_JSON(STRUCT(d.evidence_json AS legacy_evidence_json)))')
        sql=sql.replace(f'`{ref}`',f'(\n{body}\n)')
    return sql


def pinned():
    stages={row['stage']:row for row in read(REVIEW/'temporary-tables.json')}
    chosen=dict(index='42draft_index_temp',scope='11work_scope_temp',established='28established_delta_temp',
                provisional='35provisional_delta_temp',split='40split_delta_temp',archive='59compact_archive_temp')
    params={key:stages[stage]['table'].replace(':','.',1) for key,stage in chosen.items()}
    schema=read(RELEASE/'output-schema.json')
    approved=read(REVIEW/'inputs-after.json')
    expected={f'{BASE}.{name}':schema[name] for name in (
        'authorship_assignments','group_profiles','work_versions','profile_redirects','release_manifest',*HOLDS)}
    expected[WORK]=approved[WORK]
    views,legacy=legacy_objects()
    expected.update(legacy)
    terminal=Path('reports/publish-missing-orcid-2014-2026-v1')
    terminal_ref=read(terminal/'release.json')['dataset'].replace(':','.',1)+'.authorship_assignments'
    expected[terminal_ref]=read(terminal/'output-schema.json')['authorship_assignments']
    for key,stage in chosen.items():
        item=stages[stage]
        expected[params[key]]=dict(type='TABLE',numRows=str(item['rows']),numBytes=str(item['bytes']),
                                   expirationTime=str(item['expiration_ms']))
    expected[params['archive']]['etag']=read(REVIEW/'archive/inputs.json')['etag']

    def inspect(pair):
        ref,values=pair
        info=show(ref.replace('.',':',1))
        if ref in views:
            check(info['view']['query'].strip()==views[ref],'Archived legacy assignment SQL changed')
        check(info['location']==REGION and all(info.get(k)==v for k,v in values.items()),f'Input changed: {ref}')
        return ref,{k:info[k] for k in FIELDS if k in info}

    with ThreadPoolExecutor(max_workers=6) as pool:
        observed=dict(pool.map(inspect,expected.items()))
    return observed,params


def statements(params):
    assigned=expand_legacy((REVIEW/'draft_assignments.sql').read_text(),legacy_objects()[0])
    redirects=(REVIEW/'draft_provisional_redirects.sql').read_text()
    templates={p.stem:p.read_text() for p in SQL.glob('*.sql')}
    counters=Path(__file__).with_name('publish_seed_recheck_sql')/'group_profiles.sql'
    templates.update({'01authorship_assignments_store':assigned,'05provisional_redirects_store':redirects,
                      'group_profiles':counters.read_text().replace('__DEST__.assignment_delta','__DEST__.established_attachments'),
                      **{name:f'SELECT * FROM `__BASE__.{name}`\n' for name in HOLDS}})
    variables=params|dict(base=BASE,dest=f'{PROJECT}.{DEST}',raw=WORK)
    directory=ROOT/'sql'
    directory.mkdir(exist_ok=True)
    paths={}
    for name,sql in templates.items():
        for key,value in variables.items():
            sql=sql.replace(f'__{key.upper()}__',value)
        paths[name]=write_sql(directory,name,sql)
    return paths


def publish(through):
    (ROOT/'results').mkdir(mode=0o700,parents=True,exist_ok=True)
    (ROOT/'publication-ledger.jsonl').touch(exist_ok=True)
    check(not (ROOT/'release.json').exists(),'Publication is already complete')
    check(subprocess.check_output(['gcloud','config','get-value','project'],text=True).strip()==PROJECT
          and subprocess.check_output(['gcloud','auth','list','--filter=status:ACTIVE',
                                       '--format=value(account)'],text=True).strip(),'Unexpected Cloud configuration')
    approved=verify_review()
    base=read(RELEASE/'release.json')['manifest']
    check(digest(IMPORTER)==base['importer_sha256'],'Importer scope changed')
    prior=approved['cost']['total_usd']
    before,params=pinned()
    save(ROOT/'inputs-before.json',before)
    sql=statements(params)
    target=f'{PROJECT}:{DEST}'
    start_history=entries(ROOT)
    check({x['job'] for x in start_history if x['event'].endswith('_submitted')}==
          {x['job'] for x in start_history if x['event'].endswith('_actual')},'An outstanding job needs reconciliation')
    if not any(x['event']=='dataset_created' and x['dataset']==target for x in start_history):
        absent(target)
        result=bq('mk','--dataset','--description=Audited provisional and established author resolution, 2014-2026.',target)
        check(result.returncode==0,(result.stderr or result.stdout)[-500:])
        log(ROOT,event='dataset_created',dataset=target,location=REGION)
    dataset=verify_dataset(target,destination=DEST)
    check(not dataset.get('defaultTableExpirationMs'),'Publication dataset has a default table expiration')

    counts={'authorship_assignments':approved['draft']['bylines'],
            'established_attachments':approved['attachments']['attachments'],
            'provisional_index':approved['draft']['provisional_profiles'],
            'provisional_names':approved['draft']['provisional_profiles'],
            'provisional_redirects':approved['inventory']['provisional']-approved['draft']['provisional_profiles']}
    objects={}

    def run(name, *, write_table=None, dry_only=False):
        path=ROOT/'results'/f'{name}.json'
        if path.exists() and not dry_only:
            check(any(x['event']=='query_actual' and x['stage']==name and not x.get('error') for x in entries(ROOT))
                  and any(x['event']=='query_plan' and x['stage']==name and x['query_hash']==digest(sql[name])
                          for x in entries(ROOT)),'Saved publication job differs from its receipt')
            return read(path)
        if write_table:
            ref=f'{target}.{write_table}'
            completed=[x for x in entries(ROOT) if x['event']=='query_actual' and x['stage']==name and not x.get('error')]
            if completed:
                check(len(completed)==1,'Multiple successful writes require reconciliation')
                info=parse(bq('show','-j',completed[0]['job']))
                config=info['configuration']['query']
                table=dict(projectId=PROJECT,datasetId=DEST,tableId=write_table)
                check(info['status']['state']=='DONE' and not info['status'].get('errorResult')
                      and config['destinationTable']==table and config['query'].strip()==sql[name].read_text().strip(),
                      'Unrecognized completed snapshot write')
                receipt=dict(job=completed[0]['job'],table=table)
                save(path,receipt)
                return receipt
            absent(ref)
        return query(ROOT,name,sql[name],dry_only=dry_only,destination=DEST,prior=prior,extra_reads=before,
                     write_table=write_table,analysis_limit=24,cumulative_limit=BUDGET)

    for name in sorted(sql):
        if not name[:2].isdigit() or int(name[:2])>through:
            continue
        if name.endswith('_store'):
            table=name[2:-6]
            run(name,write_table=table)
            obj=show(f'{target}.{table}')
            check(obj['type']=='TABLE' and obj['location']==REGION and not obj.get('expirationTime')
                  and int(obj['numRows'])==counts[table],f'Stored {table} differs from the reviewed scope')
            if table=='authorship_assignments':
                check(tuple(f['name'] for f in obj['schema']['fields'])==EXPECTED_ASSIGNMENT_COLUMNS,
                      'Authorship output does not have one final explanation')
            objects[table]={k:obj[k] for k in FIELDS if k in obj}
    if through>=90:
        finish(approved,base,before,params,sql,run,target,objects,counts,prior)



def finish(approved,base,before,params,sql,run,target,objects,counts,prior):
    previous=entries(ROOT)
    journal=read(REVIEW/'results/57journal_selection_keys.json')
    check(len(journal)==len({r['work_id'] for r in journal})==9401,'Journal-priority work keys changed')
    journal_path=ROOT/'journal_priority_works.ndjson'
    formatted=[dict(r,publication_year=int(r['publication_year']),authors_count=int(r['authors_count'])) for r in journal]
    content=''.join(json.dumps(r,sort_keys=True)+'\n' for r in formatted)
    if journal_path.exists():
        check(journal_path.read_text()==content,'Journal-priority payload changed')
    else:
        journal_path.write_text(content)
    journal_schema=(('work_id','STRING'),('source_updated_at','TIMESTAMP'),('publication_year','INTEGER'),
                    ('authors_count','INTEGER'),('doi','STRING'))
    objects['journal_priority_works']=check_artifact(ROOT,'journal_priority_works',journal_path,journal_schema,
                                                      len(journal),previous,destination=DEST)

    views=('work_versions','group_profiles','provisional_profiles','author_profiles','profile_redirects',
           'provisional_authorships','standalone_authorships','unresolved_reasons','prior_standalone_hold_history',*HOLDS)
    baseline=read(RELEASE/'output-schema.json')
    for name in views:
        expected_sql=sql[name].read_text().strip()
        ref=f'{target}.{name}'
        if not any(x['event']=='view_created' and x['stage']==name for x in previous):
            absent(ref)
            result=bq('mk','--use_legacy_sql=false','--view='+run(name,dry_only=True),ref)
            check(result.returncode==0,(result.stderr or result.stdout)[-500:])
            log(ROOT,event='view_created',stage=name,query_hash=digest(sql[name]))
        obj=show(ref)
        check(obj['type']=='VIEW' and obj['location']==REGION and not obj['view']['useLegacySql']
              and obj['view']['query'].strip()==expected_sql,'Published view differs from its reviewed SQL')
        shape=baseline.get(name,{}).get('schema',{}).get('fields')
        if name=='provisional_profiles':
            shape=baseline['author_profiles']['schema']['fields']
        if shape:
            check([(f['name'],f['type']) for f in obj['schema']['fields']]==[(f['name'],f['type']) for f in shape],
                  f'Existing view shape changed: {name}')
        objects[name]={k:obj[k] for k in FIELDS if k in obj}

    draft=approved['draft']
    preview=approved['attachments']
    linked=draft['bylines']-draft['provisional_bylines']
    multi=sum(record['profiles'] for record in approved['provisional_groups'].values())
    check(approved['splits']['split_profiles']==0,'Unexpected split overlay in reviewed release')
    expect(run('audit_exact_draft'),dict(positions=draft['bylines'],mismatches=0),'Exact reviewed assignments')
    expect(run('audit_explanations'),dict(bylines=draft['bylines'],provisional=draft['provisional_bylines'],
        established=linked,linked_holds=draft['unchanged_linked_holds'],invalid=0,mislabeled=0),'Final explanations and states')
    evidence=run('audit_evidence')
    expect(evidence,dict(missing_new_evidence=0),'New decision evidence')
    fallback=int(evidence[0]['exact_text_fallbacks'])
    expect(run('audit_provisional_profiles'),dict(profiles=draft['provisional_profiles'],
        unique_profiles=draft['provisional_profiles'],bylines=draft['provisional_bylines'],
        one_work_profiles=draft['provisional_profiles']-multi,multi_work_profiles=multi,invalid=0),'Provisional catalog')
    expect(run('audit_established_profiles'),dict(profiles=base['grouped_profiles'],unique_profiles=base['grouped_profiles'],
            linked_positions=linked,mislabeled=0),'Established catalog')
    expect(run('audit_attached_profiles'),dict(profiles=preview['profiles'],attachments=preview['attachments'],invalid=0),
           'Established profile identity and revised membership counts')
    expect(run('audit_holds'),dict(linked_holds=draft['unchanged_linked_holds'],
           previously_standalone_holds=approved['inventory']['lifted_holds'],changed_linked_holds=0,missing_byline=0),
           'Previously published holds and archived standalone positions')
    redirects=counts['provisional_redirects']+base['profile_redirects']
    expect(run('audit_redirects'),dict(redirects=redirects,duplicate_old_refs=0,
            provisional_redirects=counts['provisional_redirects'],invalid=0),'Prior and new direct redirects')
    works=base['works']+len(journal)
    expect(run('audit_work_versions'),dict(works=works,versions=works,duplicate_work_ids=0,additional_works=len(journal),
            additional_bylines=approved['inventory']['newly_eligible']),'Journal-priority additions')
    expect(run('audit_prior_decline'),dict(positions=1,still_provisional=1),'Previously declined work collision')
    check(pinned()[0]==before,'An earlier release or draft input changed during publication')
    save(ROOT/'inputs-after.json',before)

    manifest=dict(release_id=DEST,state='validated',validated_at=now(),baseline_release=base['release_id'],source=WORK,
        importer_sha256=base['importer_sha256'],archive_manifest_sha256=ARCHIVE_SHA,works=works,
        journal_priority_added_works=len(journal),authorships=draft['bylines'],established_profiles=base['grouped_profiles'],
        established_bylines=linked,provisional_profiles=draft['provisional_profiles'],
        provisional_bylines=draft['provisional_bylines'],multi_work_provisional_profiles=multi,
        new_established_attachments=preview['attachments'],existing_assigned_holds=draft['unchanged_linked_holds'],
        prior_standalone_hold_history=approved['inventory']['lifted_holds'],profile_redirects=redirects,
        prior_profile_redirects=base['profile_redirects'],new_provisional_redirects=counts['provisional_redirects'],
        exact_text_legacy_evidence_rows=fallback,vertex_ai_calls=0)
    marker=ROOT/'release_manifest.ndjson'
    if marker.exists():
        manifest['validated_at']=read(marker)['validated_at']
        check(read(marker)==manifest,'Existing readiness payload changed')
    else:
        marker.write_text(json.dumps(manifest)+'\n')
    schema=[(k,'TIMESTAMP' if k=='validated_at' else 'INTEGER' if isinstance(v,int) else 'STRING') for k,v in manifest.items()]
    objects['release_manifest']=check_artifact(ROOT,'release_manifest',marker,schema,1,entries(ROOT),destination=DEST)
    save(ROOT/'output-schema.json',objects)
    billed=sum(e['billed_bytes'] for e in entries(ROOT) if e['event']=='query_actual')
    size=sum(int(obj['numBytes']) for obj in objects.values() if obj['type']=='TABLE')
    analysis=billed*RATE/TIB
    storage=size/GIB*STORAGE_USD_PER_GIB
    increment=analysis+storage
    check(prior+increment<BUDGET,'Fresh budget exceeded')
    save(ROOT/'cost-summary.json',dict(billed_bytes=billed,analysis_usd=analysis,batch_load_usd=0,logical_bytes=size,
          monthly_storage_estimate_usd=storage,incremental_estimated_usd=increment,
          cumulative_estimated_usd=prior+increment,remaining_usd=BUDGET-prior-increment,limit_usd=BUDGET,
          rate_usd_tib=RATE,storage_usd_per_gib_month=STORAGE_USD_PER_GIB,vertex_ai_calls=0))
    save(ROOT/'release.json',dict(dataset=target,region=REGION,manifest=manifest))


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--through',type=int,default=90)
    publish(parser.parse_args().through)
