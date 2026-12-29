"""Reapply the reviewed numeric-preserving seed rules to the new published profile state."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from dataclasses import dataclass
import os
from pathlib import Path
import re
import subprocess

from .extract import GIB, HEADER, PROJECT, RATE, REGION, TIB, check, run
from .full_export import temporary_table
from .institution_extract import IMPORTER, WORK
from .publish_2026 import digest, read, show
from .publish_seed_recheck import DEST, ROOT as RELEASE
from .publish_replay import write_sql
from .recheck_seed_affiliation import ROOT as RECHECK
from .scope_reconciliation import save
from .seed_affiliation import (ROOT as PREVIOUS, SQL as STANDARD, EVIDENCE_STAGES,
                               numeric_evidence_stages)

ROOT=Path('reports/seed-affiliation-repeat-01')
SQL=Path(__file__).with_name('repeat_seed_sql')
RELEASE_REF=f'{PROJECT}.{DEST}'
OBJECTS=('release_manifest','authorship_assignments','group_profiles','assignment_delta',
         'multiple_orcid_holds','profile_redirects')


@dataclass(frozen=True)
class PassInputs:
    root: Path
    destination: str
    release: Path

    @property
    def release_ref(self):
        return f'{PROJECT}.{self.destination}'


FIRST = PassInputs(ROOT, DEST, RELEASE)
NEXT = PassInputs(
    Path('reports/seed-affiliation-repeat-02'),
    'openalex_resolution_sept26_seed_affiliation_repeat_2014_2026_v1',
    Path('reports/publish-seed-affiliation-repeat-2014-2026-v1'),
)


def pins(inputs=FIRST):
    previous=read(inputs.release/'inputs-after.json')
    output=read(inputs.release/'output-schema.json')
    targets={f'{PROJECT}:{inputs.destination}.{name}':output[name] for name in OBJECTS}
    targets[WORK.replace('.',':',1)]=previous[WORK.replace('.',':',1)]
    fields=('tableReference','location','type','etag','lastModifiedTime','schema','view')
    observed={}
    with ThreadPoolExecutor(max_workers=5) as pool:
        for (ref,expected),obj in zip(targets.items(),pool.map(show,targets),strict=True):
            check(obj['location']==REGION and all(obj.get(k)==v for k,v in expected.items()),
                  f'Object differs from the published baseline: {ref}')
            observed[ref]={k:obj[k] for k in fields if k in obj}
    return observed


def frozen(works,authorships,inputs=FIRST):
    refs=read(PREVIOUS/'temporary-inputs.json')
    metadata={}
    for name in ('work_scope','raw_core','rule_positions'):
        ref=refs[name].replace('.',':',1)
        obj=show(ref)
        check(obj['location']==REGION and int(obj['numRows'])==(authorships if name=='rule_positions' else works),
              f'The original eligible source is incomplete: {name}')
        metadata[name]={k:obj[k] for k in ('etag','numRows','numBytes','creationTime','expirationTime')}
    save(inputs.root/'temporary-inputs.json',refs)
    save(inputs.root/'temporary-source-metadata.json',metadata)
    return refs


def statements(refs,inputs=FIRST):
    merged={f.stem:f.read_text() for f in STANDARD.glob('*.sql')}
    merged.update({f.stem:f.read_text() for f in SQL.glob('*.sql')})
    merged['28duplicate_guards_temp']=merged['28duplicate_guards_temp'].replace(
         "WHERE i.profile_state='grouped'","WHERE i.profile_state IN ('grouped','grouped_on_hold')")
    numeric_evidence_stages(merged)
    for name in EVIDENCE_STAGES:
        del merged[name]
    merged['10start']='SELECT 1 AS session_ready\n'
    prior='singular-ally-404614.openalex_resolution_sept26_missing_orcid_2014_2026_v1'
    declined=[r for r in read(RECHECK/'results/21review_sample.json') if r['decision']!='approved_draft']
    check(len(declined)==1,'Expected the verified previously declined case')
    d=declined[0]
    timestamp=d['source_updated_at']
    check(re.fullmatch(r'[0-9TZ:.-]+',timestamp) is not None,'Invalid exact declined-case timestamp')
    replacements={name:f'`{ref}`' for name,ref in refs.items()}
    replacements.update(release=inputs.release_ref,declined_work=str(int(d['work_id'].rsplit('/W',1)[1])),
                        declined_offset=str(int(d['author_offset'])),declined_timestamp=timestamp)
    for stage,text in merged.items():
        text=text.replace(prior,inputs.release_ref)
        for key,value in replacements.items():
            text=text.replace(f'__{key.upper()}__',value)
        merged[stage]=text
    history=read(inputs.release/'output-schema.json')['assignment_delta']['schema']['fields']
    if 'work_num' in {field['name'] for field in history}:
        merged['57lineage_audit']=merged['57lineage_audit'].replace('n.w','n.work_num').replace('n.k','n.author_offset').replace('n.ts','n.source_updated_at')
    return merged


def main_run(end,inputs=FIRST):
    (inputs.root/'results').mkdir(mode=0o700,parents=True,exist_ok=True)
    (inputs.root/'sql').mkdir(exist_ok=True)
    ledger=inputs.root/'cost-ledger.csv'
    if not ledger.exists():
        ledger.write_text(HEADER+'\n')
    release=read(inputs.release/'release.json')['manifest']
    check(release['state']=='validated' and digest(IMPORTER)==release['importer_sha256'],
          'The ready release and exact importer predicate are required')
    check(subprocess.check_output(['gcloud','config','get-value','project'],text=True).strip()==PROJECT
          and subprocess.check_output(['gcloud','auth','list','--filter=status:ACTIVE',
                                       '--format=value(account)'],text=True).strip(),'Unexpected Cloud configuration')
    before=pins(inputs)
    save(inputs.root/'inputs-before.json',before)
    refs=frozen(release['works'],release['authorships'],inputs)
    prior=read(inputs.release/'cost-summary.json')['cumulative_estimated_usd']
    sqls=statements(refs,inputs)
    for stage,sql in sorted(sqls.items()):
        if int(stage[:2])>end:
            break
        source=write_sql(inputs.root/'sql',stage,sql)
        result=inputs.root/'results'/f'{stage}.json'
        if result.exists():
            with ledger.open() as stream:
                check(any(r['purpose']==stage and r['status']=='done' and r['sha256']==digest(source)
                          for r in csv.DictReader(stream)),'Saved stage differs from its receipt')
        else:
            run(inputs.root,prior,source,extra_reads=(*refs.values(),*(f'{inputs.release_ref}.{n}' for n in OBJECTS)))
        if stage=='17inventory':
            inventory={k:int(v) for k,v in read(result)[0].items()}
            check(inventory['targets']==release['standalone_unresolved']
                  and inventory['missing_orcid_targets']==release['missing_orcid_unresolved']
                  and inventory['prior_declines']==1,'Unresolved cohort or retained decline differs from release')
        if stage=='50audit':
            audit={k:int(v) for k,v in read(result)[0].items()}
            check(audit['proposed']==audit['unique_positions'] and not any(audit[k] for k in
                  ('invalid_source','invalid_anchor','invalid_evidence')),'Draft evidence did not reconcile')
        if stage=='53final_audit':
            n=int(read(inputs.root/'results/50audit.json')[0]['proposed'])
            check({k:int(v) for k,v in read(result)[0].items()}==dict(
                positions=release['authorships'],changed=n,held=release['held_authorships'],
                grouped=release['grouped_authorships']+n,unresolved=release['standalone_unresolved']-n,missing=0
            ),'Projected totals do not reconcile')
            projector=sql.split('\nSELECT COUNT(*) AS positions',1)[0]
            target=inputs.root/'final_assignments.session.sql'
            final=projector+'\nSELECT * EXCEPT(changed) FROM final_assignments\n'
            if target.exists():
                check(target.read_text()==final,'Final explanation projection changed')
            else:
                target.write_text(final)
        if stage=='57lineage_audit':
            lineage={k:int(v) for k,v in read(result)[0].items()}
            check(lineage['positions']==int(read(inputs.root/'results/50audit.json')[0]['proposed'])
                  and all(lineage[k]==0 for k in ('invalid_recipient','explicit_hold_changes','declined_changes')),
                  'Redirect, held position, or earlier declined position affected')
    if end>=57:
        check(pins(inputs)==before,'Previously published or raw input changed')
        save(inputs.root/'inputs-after.json',before)
        audit={k:int(v) for k,v in read(inputs.root/'results/50audit.json')[0].items()}
        final={k:int(v) for k,v in read(inputs.root/'results/53final_audit.json')[0].items()}
        inventory={k:int(v) for k,v in read(inputs.root/'results/17inventory.json')[0].items()}
        funnel={r['gate']:int(r['positions']) for r in read(inputs.root/'results/51funnel.json')}
        fingerprints={k:int(v) for k,v in read(inputs.root/'results/56fingerprint.json')[0].items() if v is not None}
        lineage={k:int(v) for k,v in read(inputs.root/'results/57lineage_audit.json')[0].items()}
        save(inputs.root/'summary.json',dict(state='tested_unpublished',baseline_release=inputs.destination,works=release['works'],
             inventory=inventory,funnel=funnel,audit=audit,final=final,lineage=lineage,fingerprints=fingerprints,
             new_profiles=0,vertex_ai_calls=0))
        print(read(inputs.root/'summary.json'),flush=True)


def costs(inputs=FIRST):
    with (inputs.root/'cost-ledger.csv').open() as stream:
        rows=list(csv.DictReader(stream))
    actual=[r for r in rows if r['status'] in {'done','error'}]
    check({r['job'] for r in rows if r['status']=='submitted'}=={r['job'] for r in actual},
          'Unreconciled query cost')
    billed=sum(int(r['billed'] or 0) for r in actual)
    paths=sorted((inputs.root/'results').glob('*_temp.json'))

    def inspect(path):
        ref=temporary_table(read(path)['job'])
        obj=show(ref)
        return dict(stage=path.stem,table=ref,rows=int(obj['numRows']),bytes=int(obj['numBytes']),
                    creation_ms=int(obj['creationTime']),expiration_ms=int(obj['expirationTime']))

    with ThreadPoolExecutor(max_workers=5) as pool:
        objects=list(pool.map(inspect,paths))
    storage=sum(o['bytes']/GIB*(o['expiration_ms']-o['creation_ms'])/(1000*86400*30)*0.10 for o in objects)
    analysis=billed*RATE/TIB
    previous=read(inputs.release/'cost-summary.json')['cumulative_estimated_usd']
    result=dict(billed_bytes=billed,bigquery_jobs=len(actual),analysis_usd=analysis,
       temporary_storage_upper_usd=storage,incremental_estimated_usd=analysis+storage,
       cumulative_estimated_usd=previous+analysis+storage,remaining_usd=300-previous-analysis-storage,
       vertex_ai_calls=0,publisher_requests=0)
    check(result['remaining_usd']>0,'Cumulative budget exceeded')
    save(inputs.root/'temporary-storage.json',objects)
    save(inputs.root/'results/temp_sizes.json',{
        o['stage']:dict(numRows=str(o['rows']),numBytes=str(o['bytes']),
                        creationTime=str(o['creation_ms']),expirationTime=str(o['expiration_ms']))
        for o in objects
    })
    save(inputs.root/'cost-summary.json',result)
    print(result,flush=True)


def reports(inputs=FIRST):
    from .seed_affiliation_review_pair import report_pair

    def report_pins(root):
        observed=pins(inputs)
        check(observed==read(root/'inputs-after.json'),'Published report inputs changed')
        return observed

    print(report_pair(inputs.root,destination=inputs.destination,snapshot_fn=report_pins),flush=True)


def archive(inputs=FIRST):
    from .recheck_seed_archive import archive as pack

    count=read(inputs.root/'summary.json')['audit']['proposed']
    pack(inputs.root,stage='58archive_temp',audit_stage='59archive_check',positions=count,approved=count,page_size=1024)


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--next',action='store_true',help='Use the validated first repeat release')
    parser.add_argument('--end',type=int,default=59)
    options=parser.add_mutually_exclusive_group()
    options.add_argument('--cost',action='store_true')
    options.add_argument('--reports',action='store_true')
    options.add_argument('--archive',action='store_true')
    args=parser.parse_args()
    inputs = NEXT if args.next else FIRST
    if args.cost:
        costs(inputs)
    elif args.reports:
        reports(inputs)
    elif args.archive:
        archive(inputs)
    else:
        main_run(args.end,inputs)
