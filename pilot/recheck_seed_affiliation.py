"""Recheck the original unique seed-affiliation proposals against the competing release."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import os
from pathlib import Path
import subprocess

from .extract import GIB, HEADER, PROJECT, RATE, REGION, TIB, check, run
from .full_export import temporary_table
from .institution_extract import IMPORTER, WORK
from .publish_2026 import digest, read, show
from .publish_competing_profiles import DEST, ROOT as RELEASE
from .publish_replay import write_sql
from .scope_reconciliation import save
from .seed_affiliation import ROOT as ORIGINAL

ROOT=Path('reports/seed-affiliation-redirect-recheck-01')
SQL=Path(__file__).with_name('recheck_seed_sql')
RELEASE_REF=f'{PROJECT}.{DEST}'
RELEASE_TABLES=('authorship_assignments','profile_redirects','group_profiles','multiple_orcid_holds','release_manifest')


def pins():
    previous=read(RELEASE/'inputs-after.json')
    schemas=read(RELEASE/'output-schema.json')
    targets={f'{PROJECT}:{DEST}.{name}':schemas[name] for name in RELEASE_TABLES}
    targets[WORK.replace('.',':',1)]=previous[WORK.replace('.',':',1)]
    fields=('tableReference','location','type','etag','lastModifiedTime','schema','view')
    result={}
    with ThreadPoolExecutor(max_workers=5) as pool:
        for (ref,expected),metadata in zip(targets.items(),pool.map(show,targets),strict=True):
            check(metadata['location']==REGION and all(metadata.get(k)==v for k,v in expected.items()),
                  f'Published source changed: {ref}')
            result[ref]={k:metadata[k] for k in fields if k in metadata}
    return result


def frozen_sources():
    size_pins=read(ORIGINAL/'results/temp_sizes.json')
    summary=read(ORIGINAL/'summary.json')
    refs=read(ORIGINAL/'temporary-inputs.json')
    for key,stage in (('proposals','49delta_temp'),('version_guards','21version_guards_temp')):
        job=read(ORIGINAL/'results'/f'{stage}.json')['job']
        if key=='proposals':
            check(job==summary['proposal_job'],'Original proposal job changed')
        ref=temporary_table(job)
        metadata=show(ref)
        check(metadata['location']==REGION and all(metadata.get(k)==v for k,v in size_pins[stage].items()),
              f'Original evidence changed: {stage}')
        refs[key]=ref.replace(':','.',1)
    for key in ('work_scope','raw_core'):
        metadata=show(refs[key].replace('.',':',1))
        check(int(metadata['numRows'])==read(RELEASE/'release.json')['manifest']['works']
              and metadata['location']==REGION,'Original work scope is incomplete')
    return refs


def check_run(end):
    (ROOT/'results').mkdir(mode=0o700,parents=True,exist_ok=True)
    (ROOT/'sql').mkdir(exist_ok=True)
    ledger=ROOT/'cost-ledger.csv'
    if not ledger.exists():
        ledger.write_text(HEADER+'\n')
    release=read(RELEASE/'release.json')['manifest']
    check(release['state']=='validated' and digest(IMPORTER)==release['importer_sha256'],
          'The ready release and exact importer predicate are required')
    check(subprocess.check_output(['gcloud','config','get-value','project'],text=True).strip()==PROJECT
          and subprocess.check_output(['gcloud','auth','list','--filter=status:ACTIVE',
                                       '--format=value(account)'],text=True).strip(),'Unexpected Cloud configuration')
    before=pins()
    save(ROOT/'inputs-before.json',before)
    refs=frozen_sources()
    save(ROOT/'temporary-inputs.json',refs)
    prior=read(RELEASE/'cost-summary.json')['cumulative_estimated_usd']
    approved=read(ORIGINAL/'summary.json')
    fingerprint=(ORIGINAL/'seed_affiliation_sql/56fingerprint.sql').read_text().replace(
         'FROM p2_delta_numeric',f"FROM `{refs['proposals']}`")
    statements=[('10start','SELECT 1 AS session_ready\n'),('11fingerprint',fingerprint)]
    statements.extend((path.stem,path.read_text()) for path in sorted(SQL.glob('*.sql')) if int(path.stem[:2])<=end)
    for stage,sql in statements:
        for key,value in (refs|dict(release=RELEASE_REF)).items():
            sql=sql.replace(f'__{key.upper()}__',value)
        source=write_sql(ROOT/'sql',stage,sql)
        result=ROOT/'results'/f'{stage}.json'
        if result.exists():
            with ledger.open() as stream:
                check(any(r['purpose']==stage and r['status']=='done' and r['sha256']==digest(source)
                          for r in csv.DictReader(stream)),'Saved result differs from the original query receipt')
        else:
            run(ROOT,prior,source,extra_reads=(*refs.values(),*(f'{RELEASE_REF}.{n}' for n in RELEASE_TABLES)))
        if stage=='11fingerprint':
            check({k:int(v) for k,v in read(result)[0].items()}==approved['fingerprints'],
                  'Original proposal fingerprint differs from the reviewed rules-only cohort')
        if stage=='16counts':
            rows=read(result)
            check(sum(int(r['positions']) for r in rows)==approved['audit']['proposed'],'Original cohort drift')
            check(not {r['decision'] for r in rows}&{'missing_published_source','inexact_work_version',
                 'source_or_witness_seed_changed','redirect_chain','incomplete_survivor_history','missing_surviving_profile'},
                 'The release or source is missing required exact evidence')
        if stage=='18audit_draft':
            actual={k:int(v) for k,v in read(result)[0].items()}
            check(actual['proposed']==actual['unique_positions'] and actual['invalid']==0,'Draft key or evidence mismatch')
        if stage=='19final_audit':
            n=int(read(ROOT/'results/18audit_draft.json')[0]['proposed'])
            expected=dict(positions=release['authorships'],changed=n,grouped=release['grouped_authorships']+n,
                          held=release['held_authorships'],unresolved=release['standalone_unresolved']-n,
                          changed_holds=0,missing=0)
            check({k:int(v) for k,v in read(result)[0].items()}==expected,
                  'Projected release does not reconcile to the published total, holds and unresolved positions')
            projector=sql.split('\nSELECT COUNT(*) AS positions',1)[0]
            target=ROOT/'final_assignments.session.sql'
            final=projector+'\nSELECT * EXCEPT(changed,changed_hold) FROM final_assignments\n'
            if target.exists():
                check(target.read_text()==final,'Final explanation projection changed')
            else:
                target.write_text(final)
    if end>=21:
        check(pins()==before,'Previously published or raw input changed')
        save(ROOT/'inputs-after.json',before)
        counts=read(ROOT/'results/16counts.json')
        draft={k:int(v) for k,v in read(ROOT/'results/18audit_draft.json')[0].items()}
        final={k:int(v) for k,v in read(ROOT/'results/19final_audit.json')[0].items()}
        save(ROOT/'summary.json',dict(state='rechecked_unpublished',baseline_release=DEST,works=release['works'],
             evaluated=approved['audit']['proposed'],draft=draft,projected_final=final,
             original_redirected=sum(int(r['redirected']) for r in counts),outcomes={
                r['decision']:int(r['positions']) for r in counts},new_profiles=0,vertex_ai_calls=0))
        print(read(ROOT/'summary.json'),flush=True)


def costs():
    with (ROOT/'cost-ledger.csv').open() as stream:
        rows=list(csv.DictReader(stream))
    actual=[r for r in rows if r['status'] in {'done','error'}]
    check({r['job'] for r in rows if r['status']=='submitted'}=={r['job'] for r in actual},
          'Unreconciled query cost')
    billed=sum(int(r['billed'] or 0) for r in actual)
    objects=[]
    for path in sorted((ROOT/'results').glob('*_temp.json')):
        ref=temporary_table(read(path)['job'])
        obj=show(ref)
        objects.append(dict(stage=path.stem,table=ref,rows=int(obj['numRows']),bytes=int(obj['numBytes']),
                            creation_ms=int(obj['creationTime']),expiration_ms=int(obj['expirationTime'])))
    storage=sum(o['bytes']/GIB*(o['expiration_ms']-o['creation_ms'])/(1000*86400*30)*0.10 for o in objects)
    analysis=billed*RATE/TIB
    prior=read(RELEASE/'cost-summary.json')['cumulative_estimated_usd']
    result=dict(billed_bytes=billed,bigquery_jobs=len(actual),analysis_usd=analysis,
       temporary_storage_upper_usd=storage,incremental_estimated_usd=analysis+storage,
       cumulative_estimated_usd=prior+analysis+storage,remaining_usd=300-prior-analysis-storage,
       vertex_ai_calls=0,publisher_requests=0)
    check(result['remaining_usd']>0,'Cumulative budget exceeded')
    save(ROOT/'temporary-storage.json',objects)
    save(ROOT/'cost-summary.json',result)
    print(result,flush=True)


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--end',type=int,default=23)
    parser.add_argument('--cost',action='store_true')
    args=parser.parse_args()
    costs() if args.cost else check_run(args.end)
