"""Publish the approved competing-profile overlay and redirects with audited final views."""
import argparse
from dataclasses import dataclass
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3

from .competing_profile_scale import ROOT as REVIEW
from .extract import GIB, PROJECT, RATE, REGION, TIB, bq, check
from .institution_extract import IMPORTER, WORK
from .publish_2026 import absent, digest, log, now, query, read, show
from .publish_missing_orcid import DEST as BASE, ROOT as BASE_REPORT
from .publish_orcid_update import EXPECTED_ASSIGNMENT_COLUMNS, PASSTHROUGH, STORAGE_USD_PER_GIB, expect, verify_dataset
from .publish_profiles import check_artifact, entries
from .publish_replay import write_sql
from .scope_reconciliation import save

DEST='openalex_resolution_sept26_competing_2014_2026_v1'
ROOT=Path('reports/publish-competing-2014-2026-v1')
SQL=Path(__file__).with_name('publish_competing_sql')
APPROVED_SHA='b33e2ceaa150aae707c2d9e0ac218e962de621e7ba93493ff8a8950ff695e313'
DELTA_SCHEMA=[('work_num','INTEGER'),('author_offset','INTEGER'),('source_updated_at','TIMESTAMP'),
              ('previous_ref','STRING'),('profile_ref','STRING'),('reason_code','STRING'),
              ('evidence_json','STRING'),('explanation','STRING'),('publication_year','INTEGER'),('raw_name','STRING')]
REDIRECT_SCHEMA=[('previous_ref','STRING'),('profile_ref','STRING'),('evidence_json','STRING')]
BASE_NAMES=('authorship_assignments','group_profiles','author_profiles','unresolved_reasons','release_manifest',*PASSTHROUGH)


@dataclass(frozen=True)
class Publication:
    root: Path
    review: Path
    destination: str
    baseline: Path
    baseline_name: str
    approved_sha: str
    incremental: bool = False


ORIGINAL = Publication(ROOT, REVIEW, DEST, BASE_REPORT, BASE, APPROVED_SHA)


def fingerprint(row):
    fields=[str(value).encode() for value in row]
    encoded=b''.join(str(len(v)).encode()+b':'+v for v in fields)
    signature=hashlib.sha256(encoded).hexdigest()
    return [int(signature[i:i+15],16) for i in range(0,60,15)]


def payloads(config=ORIGINAL):
    reviewed=read(config.review/'summary.json')
    draft=config.review/'draft.sqlite3'
    check(reviewed['draft_sha256']==config.approved_sha==digest(draft),'Approved draft archive hash changed')
    directory=config.root/'payload'
    directory.mkdir(mode=0o700,exist_ok=True)
    receipt=config.root/'payload-manifest.json'
    if receipt.exists():
        saved=read(receipt)
        check(saved['draft_sha256']==config.approved_sha,'Saved payload was prepared from another draft')
        for name in ('assignment_delta','profile_redirects'):
            check(digest(directory/f'{name}.ndjson')==saved[name]['sha256'],'Saved publication payload changed')
        return saved
    archive=config.review/'contests.sqlite3'
    check(archive.stat().st_size==read(config.review/'contests-archive-receipt.json')['bytes'],'Frozen contest archive size changed')
    with closing(sqlite3.connect(draft.resolve().as_uri()+'?mode=ro&immutable=1',uri=True)) as db:
        db.execute('ATTACH DATABASE ? AS contests',(archive.resolve().as_uri()+'?mode=ro&immutable=1',))
        specs={
            'assignment_delta': (DELTA_SCHEMA,reviewed['assignment_overlay_rows'],"""
                SELECT d.w,d.k,d.source_updated_at,d.previous_ref,d.profile_ref,d.reason_code,d.evidence,d.explanation,
                       COALESCE(c.y,0),COALESCE(JSON_EXTRACT(d.evidence,'$.attachment.left.raw_name'),'')
                FROM assignment_overlay d LEFT JOIN contests.contests c
                 ON d.w=c.w AND d.k=c.k AND d.reason_code='attach_after_profile_merge'
                ORDER BY d.w,d.k"""),
            'profile_redirects': (REDIRECT_SCHEMA,reviewed['redirects'],
                                  'SELECT previous_ref,profile_ref,support FROM redirects ORDER BY previous_ref'),
        }
        result={'draft_sha256':config.approved_sha}
        for name,(schema,expected,statement) in specs.items():
            output=directory/f'{name}.ndjson'
            partial=output.with_suffix('.partial')
            hashes=[0]*4
            count=0
            with partial.open('w') as stream:
                for row in db.execute(statement):
                    if name=='assignment_delta' and row[5]=='attach_after_profile_merge':
                        check(2014<=row[8]<=2026 and row[9].strip(),'An appended byline lacks approved name or year evidence')
                    for i,value in enumerate(fingerprint(row)):
                        hashes[i]^=value
                    stream.write(json.dumps(dict(zip((x[0] for x in schema),row,strict=True)),
                                            ensure_ascii=False,separators=(',',':'))+'\n')
                    count+=1
            check(count==expected,'Prepared payload differs from the reviewed count')
            partial.replace(output)
            result[name]=dict(rows=count,bytes=output.stat().st_size,sha256=digest(output),
                              hashes={f'h{i+1}':v for i,v in enumerate(hashes)})
            print(f'Prepared {count:,} {name} rows',flush=True)
    save(receipt,result)
    return result


def pins(config=ORIGINAL):
    scopes=read(config.review/'inputs-after.json')
    check(read(config.review/'inputs-before.json')==scopes,'Reviewed source inputs changed')
    baseline=read(config.baseline/'output-schema.json')
    names=(*BASE_NAMES,'profile_redirects') if config.incremental else BASE_NAMES
    targets={f'{PROJECT}:{config.baseline_name}.{n}':scopes.get(f'{PROJECT}:{config.baseline_name}.{n}',baseline[n]) for n in names}
    targets[WORK.replace('.',':',1)]=scopes[WORK.replace('.',':',1)]
    pinned={}
    keys=('tableReference','location','type','etag','lastModifiedTime','schema','view')
    with ThreadPoolExecutor(max_workers=5) as pool:
        for (ref,expected),metadata in zip(targets.items(),pool.map(show,targets),strict=True):
            check(metadata['location']==REGION and all(metadata.get(k)==v for k,v in expected.items()),
                  f'Reviewed source object changed: {ref}')
            pinned[ref]={k:metadata[k] for k in keys if k in metadata}
    return pinned


def hashes_sql(schema):
    fields=[("FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ',source_updated_at,'UTC')"
             if kind=='TIMESTAMP' else f'CAST({name} AS STRING)') for name,kind in schema]
    encoded=','.join(f"CAST(BYTE_LENGTH({f}) AS STRING),':',{f}" for f in fields)
    aggregate=','.join(f"BIT_XOR(CAST(CONCAT('0x',SUBSTR(sig,{i*15+1},15)) AS INT64)) AS h{i+1}"
                       for i in range(4))
    return encoded,aggregate


def templates(config=ORIGINAL):
    statements={p.stem:p.read_text() for p in SQL.glob('*.sql')}
    statements.update({n:f'SELECT * FROM `__BASE__.{n}`\n' for n in PASSTHROUGH})
    statements['standalone_authorships']="SELECT * FROM `__DEST__.authorship_assignments` WHERE profile_state IN ('unresolved','held')\n"
    redirects='new_profile_redirects' if config.incremental else 'profile_redirects'
    if config.incremental:
        for name in ('group_profiles','audit_survivors','audit_redirects','audit_delta'):
            statements[name]=statements[name].replace('__DEST__.profile_redirects','__DEST__.new_profile_redirects')
        statements['profile_redirects'] = """SELECT r.previous_ref,COALESCE(n.profile_ref,r.profile_ref) AS profile_ref,r.evidence_json
FROM `__BASE__.profile_redirects` r
LEFT JOIN `__DEST__.new_profile_redirects` n ON n.previous_ref=r.profile_ref
UNION ALL SELECT * FROM `__DEST__.new_profile_redirects`
"""
        statements['audit_redirect_union'] = """SELECT COUNT(*) AS redirects,
 COUNT(*)-COUNT(DISTINCT r.previous_ref) AS duplicates,
 COUNTIF(r.previous_ref=r.profile_ref OR retired.previous_ref IS NOT NULL OR g.profile_ref IS NULL) AS invalid
FROM `__DEST__.profile_redirects` r
LEFT JOIN `__DEST__.profile_redirects` retired ON retired.previous_ref=r.profile_ref
LEFT JOIN `__DEST__.group_profiles` g ON g.profile_ref=r.profile_ref
"""
        statements['audit_final']=statements['audit_final'].replace(
            "COUNTIF(a.reason_code='attach_after_profile_merge')", "COUNTIF(d.reason_code='attach_after_profile_merge')").replace(
            "COUNTIF(a.reason_code='profile_fragment_merged') AS relocated", "COUNTIF(d.reason_code='profile_fragment_merged') AS relocated,\n       COUNTIF(a.reason_code='attach_seed_name_raw_affiliation') AS live_seed_attachments").replace(
            'a\nLEFT JOIN', 'a\nLEFT JOIN `__DEST__.assignment_delta` d ON a.work_id=CONCAT(\'https://openalex.org/W\',CAST(d.work_num AS STRING))\n AND a.source_updated_at=d.source_updated_at AND a.author_offset=d.author_offset\nLEFT JOIN', 1)
    for table,schema in (('assignment_delta',DELTA_SCHEMA),(redirects,REDIRECT_SCHEMA)):
        fields,hashes=hashes_sql(schema)
        statements['audit_hash_'+table]=(f'WITH fingerprints AS (SELECT TO_HEX(SHA256(CONCAT({fields}))) AS sig '
            f'FROM `__DEST__.{table}`) SELECT COUNT(*) AS n,{hashes} FROM fingerprints\n')
    directory=config.root/'sql'
    directory.mkdir(exist_ok=True)
    return {n:write_sql(directory,n,sql.replace('__BASE__',f'{PROJECT}.{config.baseline_name}').replace('__DEST__',f'{PROJECT}.{config.destination}'))
            for n,sql in statements.items()}


def publish(config=ORIGINAL):
    target=f'{PROJECT}:{config.destination}'
    prior=read(config.review/'cost-summary.json')['cumulative_estimated_usd']
    review=read(config.review/'summary.json')
    base=read(config.baseline/'release.json')['manifest']
    check(digest(IMPORTER)==base['importer_sha256'],'Exact importer SQL changed')
    prepared=payloads(config)
    before=pins(config)
    save(config.root/'inputs-before.json',before)
    old=entries(config.root)
    check({e['job'] for e in old if e['event'].endswith('_submitted')}==
          {e['job'] for e in old if e['event'].endswith('_actual')},'An outstanding BigQuery job needs reconciliation')
    check(not (config.root/'release.json').exists(),'Publication is already complete')
    if not any(e['event']=='dataset_created' and e['dataset']==target for e in old):
        absent(target)
        command=bq('mk','--dataset','--description=Reviewed competing-profile author resolution, 2014-2026.',target)
        check(command.returncode==0,(command.stderr or command.stdout)[-500:])
        log(config.root,event='dataset_created',dataset=target,location=REGION)
    verify_dataset(target,destination=config.destination)
    sql=templates(config)
    names=(*BASE_NAMES,'profile_redirects') if config.incremental else BASE_NAMES
    extra=tuple(f'{PROJECT}.{config.baseline_name}.{n}' for n in names)

    def run(stage, dry=False, write_table=None):
        result=config.root/'results'/f'{stage}.json'
        if result.exists() and not dry:
            check(any(x['event']=='query_actual' and x['stage']==stage and not x.get('error') for x in old)
                  and any(x['event']=='query_plan' and x['stage']==stage and x['query_hash']==digest(sql[stage])
                          for x in old),'Saved audit differs from its query receipt')
            return read(result)
        return query(config.root,stage,sql[stage],dry_only=dry,destination=config.destination,prior=prior,extra_reads=extra,write_table=write_table)

    objects={}
    redirects='new_profile_redirects' if config.incremental else 'profile_redirects'
    for name,payload,schema,cluster in (('assignment_delta','assignment_delta',DELTA_SCHEMA,'work_num'),
                                        (redirects,'profile_redirects',REDIRECT_SCHEMA,'previous_ref')):
        objects[name]=check_artifact(config.root,name,config.root/'payload'/f'{payload}.ndjson',schema,prepared[payload]['rows'],
                                     old,cluster,destination=config.destination)
        expect(run('audit_hash_'+name),dict(n=prepared[payload]['rows'],**prepared[payload]['hashes']),name)

    expect(run('audit_delta'),dict(positions=review['assignment_overlay_rows'],bad_baseline=0,explicit_holds=0,
           bad_redirect=0,duplicate_positions=0,appended=review['appended'],relocated=review['relocated']),
           'Reviewed occurrence keys, previous references, and holds')
    expect(run('audit_redirects'),dict(redirects=review['redirects'],duplicate_refs=0,
           bad_redirects=0,survivors=review['surviving_merged_profiles']), 'Profile reference lineage')
    view_names=('authorship_assignments','group_profiles','author_profiles','standalone_authorships',
                'unresolved_reasons',*PASSTHROUGH)
    if config.incremental:
        view_names=('profile_redirects',*view_names)
    schemas=read(config.baseline/'output-schema.json')
    for name in view_names:
        ref=f'{target}.{name}'
        checkpoint=config.incremental and name=='group_profiles'
        if checkpoint:
            run(name,write_table=name)
        elif not any(e['event']=='view_created' and e['stage']==name for e in old):
            absent(ref)
            statement=run(name,dry=True)
            result=bq('mk','--use_legacy_sql=false','--view='+statement,ref)
            check(result.returncode==0,(result.stderr or result.stdout)[-500:])
            log(config.root,event='view_created',stage=name,query_hash=digest(sql[name]))
        obj=show(ref)
        if checkpoint:
            check(obj['type']=='TABLE' and obj['location']==REGION and int(obj['numRows'])==base['grouped_profiles']-review['redirects'],
                  'Group checkpoint differs from reviewed survivor count')
        else:
            check(obj['type']=='VIEW' and obj['location']==REGION and not obj['view']['useLegacySql']
                  and obj['view']['query'].strip()==sql[name].read_text().strip(),'Unexpected view definition')
        old_fields=schemas[name]['schema']['fields']
        check([(f['name'],f['type']) for f in obj['schema']['fields']]==[(f['name'],f['type']) for f in old_fields],
              f'Output shape differs from its baseline: {name}')
        if name=='authorship_assignments':
            check(tuple(f['name'] for f in obj['schema']['fields'])==EXPECTED_ASSIGNMENT_COLUMNS,
                  'Output must expose one current explanation')
        objects[name]={k:obj[k] for k in ('tableReference','location','type','schema','numRows','numBytes') if k in obj}
    groups=base['grouped_profiles']-review['redirects']
    final=run('audit_final')
    live_seed=int(final[0]['live_seed_attachments']) if config.incremental else 0
    if config.incremental:
        expect(run('audit_redirect_union'),dict(redirects=base['profile_redirects']+review['redirects'],
               duplicates=0,invalid=0),'Cumulative flat profile redirect registry')
        final=[{k:v for k,v in final[0].items() if k!='live_seed_attachments'}]
    expect(final,dict(positions=review['eligible_authorships'],held=review['held_baseline'],
        unresolved=review['unresolved_after'],grouped=review['grouped_after'],missing=0,bad_retired_refs=0,
        appended=review['appended'],relocated=review['relocated']),'Final assignments and explanations')
    expect(run('audit_profiles'),dict(shared_profiles=groups,positions=review['eligible_authorships'],
        grouped=review['grouped_after'],held_standalone=base['standalone_held'],
        unresolved=review['unresolved_after']),'Final author profiles')
    expect(run('audit_survivors'),dict(survivors=review['surviving_merged_profiles'],bad_survivors=0),
           'Survivor membership, annual counts and reference identity')
    expect(run('audit_holds'),dict(positions=review['held_baseline'],mismatches=0,
        doi_only_positions=base['doi_only_held_authorships']),'All held assignments and DOI-only holds')
    check(pins(config)==before,'Previously published inputs changed during publication')
    save(config.root/'inputs-after.json',before)

    marker=dict(release_id=config.destination,state='validated',validated_at=now(),baseline_release=config.baseline_name,source=WORK,
        importer_sha256=base['importer_sha256'],archive_sha256=config.approved_sha,rule=review['rule'],
        works=review['eligible_works'],authorships=review['eligible_authorships'],
        changed_authorships=review['assignment_overlay_rows'],grouped_profiles=groups,
        grouped_authorships=review['grouped_after'],held_authorships=review['held_baseline'],
        standalone_unresolved=review['unresolved_after'],standalone_held=base['standalone_held'],
        doi_only_works=base['doi_only_works'],doi_only_held_authorships=base['doi_only_held_authorships'],
        missing_orcid_unresolved=base['missing_orcid_unresolved']-review['appended'],
        existing_profile_attachments=review['appended'],merged_survivors=review['surviving_merged_profiles'],
        profile_redirects=review['redirects'],relocated_authorships=review['relocated'],new_profiles=0)
    if config.incremental:
        marker['profile_redirects'] += base['profile_redirects']
        marker['cumulative_seed_affiliation_attachments'] = base['cumulative_seed_affiliation_attachments']
        marker['live_seed_affiliation_attachments'] = live_seed
        marker['new_profile_redirects'] = review['redirects']
    manifest=config.root/'release_manifest.ndjson'
    if manifest.exists():
        marker['validated_at']=read(manifest)['validated_at']
        check(read(manifest)==marker,'Saved manifest does not describe this publication')
    else:
        manifest.write_text(json.dumps(marker)+'\n')
    schema=[(k,'TIMESTAMP' if k=='validated_at' else 'INTEGER' if isinstance(v,int) else 'STRING') for k,v in marker.items()]
    objects['release_manifest']=check_artifact(config.root,'release_manifest',manifest,schema,1,old,destination=config.destination)
    save(config.root/'output-schema.json',objects)
    billed=sum(e['billed_bytes'] for e in entries(config.root) if e['event']=='query_actual')
    size=sum(int(obj['numBytes']) for obj in objects.values() if obj['type']=='TABLE')
    analysis=billed*RATE/TIB
    storage=size/GIB*STORAGE_USD_PER_GIB
    save(config.root/'cost-summary.json',dict(billed_bytes=billed,analysis_usd=analysis,batch_load_usd=0,logical_bytes=size,
        monthly_storage_estimate_usd=storage,incremental_estimated_usd=analysis+storage,
        cumulative_estimated_usd=prior+analysis+storage,remaining_usd=300-prior-analysis-storage,
        rate_usd_tib=RATE,storage_usd_per_gib_month=STORAGE_USD_PER_GIB,vertex_ai_calls=0))
    save(config.root/'release.json',dict(dataset=target,region=REGION,manifest=marker))


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--payload-only',action='store_true')
    args=parser.parse_args()
    (ROOT/'results').mkdir(mode=0o700,parents=True,exist_ok=True)
    (ROOT/'publication-ledger.jsonl').touch(exist_ok=True)
    payloads() if args.payload_only else publish()
