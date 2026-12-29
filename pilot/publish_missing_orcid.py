"""Publish the approved missing-ORCID archive to a separate private BigQuery dataset."""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess

from .extract import GIB, PROJECT, RATE, REGION, TIB, bq, check
from .full_export import temporary_table
from .institution_extract import IMPORTER
from .missing_orcid_scale import ROOT as REVIEW, inputs
from .missing_orcid_scale_archive import COLUMNS, BOOLEANS
from .publish_2026 import absent, digest, log, now, parse, query, read, show
from .publish_orcid_update import (DEST as BASE, ROOT as BASE_REPORT, SQL as ORCID_SQL,
                                   EXPECTED_ASSIGNMENT_COLUMNS, PASSTHROUGH, STORAGE_USD_PER_GIB,
                                   cloud_ref, expect, verify_dataset)
from .publish_profiles import check_artifact, entries
from .publish_replay import write_sql
from .scope_reconciliation import save

ROOT = Path('reports/publish-missing-orcid-2014-2026-v1')
DEST = 'openalex_resolution_sept26_missing_orcid_2014_2026_v1'
ARCHIVE_SHA256 = 'e62b16ecf6d687840f250680641e3def08dd48b9016051507f85485ba394c86a'
SQL = Path(__file__).with_name('publish_missing_orcid_sql')
VIEWS = ('unresolved_reasons','authorship_assignments','group_profiles','author_profiles','standalone_authorships',
         *PASSTHROUGH)
TEMP = {
    'm_inventory':'17inventory_temp', 'm_delta':'31delta_temp', 'm_version_guards':'26version_guards_temp',
    'm_neighborhoods':'28neighborhoods_temp', 'm_clique_policy':'30clique_policy_temp',
    'm_seed_lookup':'32seed_lookup_temp', 'export':'36export_temp','raw_core':'13raw_core_temp',
}


def archive_fingerprint(root, review):
    archive = review/'review.sqlite3'
    approved = read(review/'archive-receipt.json')
    check(approved['sha256']==ARCHIVE_SHA256==digest(archive), 'Approved SQLite archive changed')
    path = root/'archive-fingerprint.json'
    if path.exists():
        receipt = read(path)
        check(receipt['archive_sha256']==ARCHIVE_SHA256 and receipt['n']==approved['rows'],
              'Saved publication fingerprint disagrees with the archive')
        return receipt
    hashes = [0]*4
    n = 0
    boolean_offsets = {COLUMNS.index(name) for name in BOOLEANS}
    with closing(sqlite3.connect(archive.resolve().as_uri()+'?mode=ro&immutable=1',uri=True)) as db:
        for record in db.execute('SELECT '+','.join(COLUMNS)+' FROM assignments'):
            values = [('true' if v else 'false').encode() if i in boolean_offsets else str(v).encode()
                      for i,v in enumerate(record)]
            signature = hashlib.sha256(b''.join(str(len(v)).encode()+b':'+v for v in values)).hexdigest()
            for index in range(4):
                hashes[index] ^= int(signature[index*15:(index+1)*15],16)
            n += 1
    check(n==approved['rows'],'Publication fingerprint omits approved rows')
    receipt = dict(archive_sha256=ARCHIVE_SHA256,n=n,**{f'h{i+1}':v for i,v in enumerate(hashes)})
    save(path,receipt)
    return receipt


def archive_fields():
    expressions = {
        'w':'CAST(work_num AS STRING)', 'k':'CAST(author_offset AS STRING)',
        'source_updated_at':"FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ',source_updated_at,'UTC')",
        'peer_source_updated_at':"FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ',peer_source_updated_at,'UTC')",
        **{field:f'CAST({field} AS STRING)' for field in ('publication_year','peer_w','peer_k',
           'affiliation_offset','peer_affiliation_offset',*BOOLEANS)},
    }
    fields = [expressions.get(name,name) for name in COLUMNS]
    encoded = ','.join(f"CAST(BYTE_LENGTH({field}) AS STRING),':',{field}" for field in fields)
    hashes = ','.join(f"BIT_XOR(CAST(CONCAT('0x',SUBSTR(sig,{i*15+1},15)) AS INT64)) AS h{i+1}" for i in range(4))
    return encoded, hashes


def group_template():
    statement = (ORCID_SQL/'group_profiles.sql').read_text()
    return (statement.replace('ANY_VALUE(canonical_name) AS canonical_name,ANY_VALUE(orcid) AS orcid,\n        ','')
            .replace('SELECT profile_ref,raw_name AS name,','SELECT profile_ref,TRIM(raw_name) AS name,')
            .replace('ORDER BY authorships DESC,last_year DESC,name)) AS aliases_json',
                     'ORDER BY authorships DESC,last_year DESC,name)) AS aliases_json,\n'
                     '        ARRAY_AGG(name ORDER BY authorships DESC,last_year DESC,name LIMIT 1)[OFFSET(0)] AS display_name')
            .replace('COALESCE(b.canonical_name,d.canonical_name)', 'COALESCE(b.canonical_name,a.display_name)')
            .replace("COALESCE(b.orcid,CONCAT(SUBSTR(d.orcid,1,4),'-',SUBSTR(d.orcid,5,4),'-',\n"
                     "                              SUBSTR(d.orcid,9,4),'-',SUBSTR(d.orcid,13,4))) AS orcid",'b.orcid'))


def templates(root, review, temporary):
    folder = root/'sql'
    folder.mkdir(exist_ok=True)
    reviewed = (review/'final_assignments.session.sql').read_text()
    candidates = reviewed.split('), final_assignments AS (',1)[0]
    check(candidates.startswith('WITH candidates AS (') and "WHERE i.role='target'" in candidates,
          'Unexpected reviewed explanation projection')
    explanation = reviewed.split('COALESCE(c.explanation,',1)[1].split(' END) AS explanation',1)[0]+' END'
    explanation = explanation.replace('ELSE a.explanation','ELSE c.baseline_explanation')
    codes = re.findall(r"WHEN '(context_[a-z_]+)' THEN",explanation)
    check(codes and len(codes)==len(set(codes)),'Unexpected reviewed reason dictionary')
    for name in ('m_inventory','m_delta','m_version_guards','m_neighborhoods','m_clique_policy','m_seed_lookup'):
        candidates = re.sub(rf'\b{name}\b',f'`{temporary[name]}`',candidates)
    candidates = candidates.replace("WHERE i.role='target'", "WHERE i.role='target' AND d.profile_ref IS NULL")
    indexed = '\n'.join(f"          WHEN '{code}' THEN {i}" for i,code in enumerate(codes,1))
    reasons = (candidates + '\n)\nSELECT w AS work_num,ts AS source_updated_at,\n'
               '       ARRAY_AGG(STRUCT(k AS author_offset,CASE reason_code\n'+indexed+'\n'
               '          END AS reason_index) ORDER BY k) AS decisions\n'
               'FROM candidates GROUP BY w,ts\n')
    code_list = ','.join(f"'{code}'" for code in codes)
    files = {
        'store_unresolved':reasons,
        'unresolved_reasons': 'SELECT CONCAT(\'https://openalex.org/W\',CAST(p.work_num AS STRING)) AS work_id,\n'
                              '       p.source_updated_at,d.author_offset,\n'
                              f'       [{code_list}][SAFE_ORDINAL(d.reason_index)] AS reason_code\n'
                              'FROM `__DEST__.unresolved_reason_index` p CROSS JOIN UNNEST(p.decisions) d\n',
        'group_profiles':group_template(),
        'audit_profiles':(ORCID_SQL/'audit_profiles.sql').read_text(),
        'audit_group_metadata':(ORCID_SQL/'audit_group_metadata.sql').read_text(),
        'standalone_authorships':"SELECT * FROM `__DEST__.authorship_assignments` WHERE profile_state IN ('unresolved','held')\n",
        'work_versions':'SELECT slice_end,work_id,source_updated_at FROM `__BASE__.work_versions`\n',
        **{name:f'SELECT * FROM `__BASE__.{name}`\n' for name in PASSTHROUGH if name!='work_versions'},
        **{path.stem:path.read_text() for path in SQL.glob('*.sql')},
    }
    encoded, hashes = archive_fields()
    substitutions = {'__DEST__':f'{PROJECT}.{DEST}', '__BASE__':f'{PROJECT}.{BASE}',
                     '__EXPORT__':temporary['export'], '__RAW_CORE__':temporary['raw_core'],
                     '__REVIEWED_EXPLANATION__':explanation, '__ARCHIVE_FIELDS__':encoded, '__HASH_COLUMNS__':hashes}
    for name,statement in files.items():
        for marker,replacement in substitutions.items():
            statement = statement.replace(marker,replacement)
        files[name] = write_sql(folder,name,statement)
    return files


def release_inputs():
    pinned = inputs()
    extras = {}
    schemas = read(BASE_REPORT/'output-schema.json')
    for name in ('author_profiles',*PASSTHROUGH):
        value = show(f'{PROJECT}:{BASE}.{name}')
        check(all(value.get(k)==v for k,v in schemas[name].items()),f'Baseline object changed: {name}')
        extras[name] = {k:value.get(k) for k in ('etag','schema','view','type','lastModifiedTime')}
    return dict(review=pinned,additional_baseline=extras)


def reconcile_write(root, events, stage, name, statement):
    completed = [e for e in events if e['event']=='query_actual' and e['stage']==stage and not e.get('error')]
    if not completed:
        return
    check(len(completed)==1 and any(e['event']=='query_plan' and e['stage']==stage
          and e['query_hash']==digest(statement) for e in events),'Stored table has ambiguous job provenance')
    job = completed[0]['job']
    info = parse(bq('show','-j',job))
    config = info['configuration']['query']
    expected = dict(projectId=PROJECT,datasetId=DEST,tableId=name)
    check(info['status']['state']=='DONE' and not info['status'].get('errorResult')
          and config['query'].strip()==statement.read_text().strip() and config['destinationTable']==expected
          and config.get('writeDisposition') in (None,'WRITE_EMPTY'),'Completed write job differs from publication SQL')
    save(root/'results'/f'{stage}.json',dict(job=job,table=expected))
    log(root,event='write_reconciled',stage=stage,original_job=job)


def publish(root,review):
    summary = read(review/'summary.json')
    prior = summary['cumulative_estimated_usd']
    approved = read(review/'inputs-before.json')
    base = read(BASE_REPORT/'release.json')['manifest']
    check(approved==read(review/'inputs-after.json') and digest(IMPORTER)==base['importer_sha256'],
          'Reviewed inputs or exact importer predicate changed')
    check(subprocess.check_output(['gcloud','config','get-value','project'],text=True).strip()==PROJECT
          and subprocess.check_output(['gcloud','auth','list','--filter=status:ACTIVE',
                                       '--format=value(account)'],text=True).strip(),'Unexpected Cloud configuration')
    before = release_inputs()
    check(before['review']==approved,'Current inputs differ from the approved run')
    save(root/'inputs-before.json',before)
    old = entries(root)
    check({e['job'] for e in old if e['event'].endswith('_submitted')}
          == {e['job'] for e in old if e['event'].endswith('_actual')},'Reconcile outstanding jobs before resuming')
    temporary = {name:temporary_table(read(review/'results'/f'{stage}.json')['job']).replace(':','.',1)
                 for name,stage in TEMP.items()}
    sql = templates(root,review,temporary)
    extra = (*temporary.values(), *(cloud_ref(BASE,name) for name in ('authorship_assignments','group_profiles',
             'author_profiles',*PASSTHROUGH)))
    target = f'{PROJECT}:{DEST}'
    audit = summary['audit']
    expected_unresolved = summary['missing_orcid_targets']-audit['changes']

    def run(stage, dry=False, write_table=None):
        result = root/'results'/f'{stage}.json'
        if result.exists() and not dry:
            check(any(x['event']=='query_actual' and x['stage']==stage and not x.get('error') for x in old)
                  and any(x['event']=='query_plan' and x['stage']==stage and x['query_hash']==digest(sql[stage])
                          for x in old), f'Saved result differs from the publication SQL: {stage}')
            return read(result)
        return query(root,stage,sql[stage],dry_only=dry,destination=DEST,prior=prior,extra_reads=extra,
                     write_table=write_table)

    if not any(e['event']=='dataset_created' and e['dataset']==target for e in old):
        absent(target)
        command = bq('mk','--dataset',
                     '--description=Reviewed deterministic missing-ORCID author clustering for 2014-2026.',target)
        check(command.returncode==0,(command.stderr or command.stdout)[-500:])
        log(root,event='dataset_created',dataset=target,location=REGION)
    verify_dataset(target,destination=DEST)
    objects = {}
    sizes = read(review/'results/temp_sizes.json')
    for name,stage in (('assignment_delta','store_delta'),('unresolved_reason_index','store_unresolved')):
        ref = f'{target}.{name}'
        if not (root/'results'/f'{stage}.json').exists():
            reconcile_write(root,old,stage,name,sql[stage])
        if not (root/'results'/f'{stage}.json').exists():
            absent(ref)
            required = ('export','raw_core') if stage=='store_delta' else tuple(k for k in TEMP if k.startswith('m_'))
            for key in required:
                obj = show(temporary[key].replace('.',':',1))
                check(all(obj.get(field)==value for field,value in sizes[TEMP[key]].items()),
                      f'Review staging input changed: {key}')
        run(stage,write_table=name)
        obj = show(ref)
        check(obj['type']=='TABLE' and obj['location']==REGION,'Unexpected stored overlay destination')
        objects[name] = {k:obj[k] for k in ('tableReference','location','type','numRows','numBytes','schema')}
    check(int(objects['assignment_delta']['numRows'])==audit['changes'],'Assignment delta size changed')
    incoming = archive_fingerprint(root,review)
    expect(run('audit_overlay'),dict(**{k:incoming[k] for k in ('n','h1','h2','h3','h4')},invalid_source=0,
           invalid_anchor=0,new_ref_collision=0,invalid_raw_name=0,**{k:audit[k] for k in
           ('attached','clustered','touched_profiles','new_profiles')}),'Published archive and assignment evidence')

    for name in VIEWS:
        obj_ref = f'{target}.{name}'
        if not any(e['event']=='view_created' and e['stage']==name for e in old):
            absent(obj_ref)
            statement = run(name,dry=True)
            command = bq('mk','--use_legacy_sql=false','--view='+statement,obj_ref)
            check(command.returncode==0,(command.stderr or command.stdout)[-500:])
            log(root,event='view_created',stage=name,query_hash=digest(sql[name]))
        obj = show(obj_ref)
        check(obj['type']=='VIEW' and obj['location']==REGION and not obj['view']['useLegacySql']
              and obj['view']['query'].strip()==sql[name].read_text().strip(),f'Unexpected view definition: {name}')
        if name in ('authorship_assignments','standalone_authorships'):
            check(tuple(f['name'] for f in obj['schema']['fields'])==EXPECTED_ASSIGNMENT_COLUMNS,
                  'Final explanation view contains unexpected fields')
        objects[name] = {k:obj[k] for k in ('tableReference','location','type','schema') if k in obj}

    expect(run('audit_unresolved'),dict(n=expected_unresolved,invalid_source=0,overlaps=0),'Unresolved occurrence parity')
    expected = read(review/'results/35final_explanation_audit.json')
    check(run('audit_final')==expected,'Published final decision counts differ from the review')
    held = base['standalone_held']
    unresolved = summary['projected_unresolved_standalone']
    groups = summary['projected_grouped_profiles']
    grouped = summary['projected_grouped_authorships']
    groups_on_hold = int(read(BASE_REPORT/'results/audit_profiles.json')[0]['groups_on_hold'])
    expect(run('audit_profiles'),dict(profiles=groups+held+unresolved,authorships=summary['authorships'],
           shared_profiles=groups,grouped_authorships=grouped,groups_on_hold=groups_on_hold,
           held_standalone=held,unresolved_standalone=unresolved),'Published author profile totals')
    expect(run('audit_group_metadata'),dict(changed_groups=audit['new_profiles']+audit['touched_profiles'],
           invalid_metadata=0),'Updated group metadata')
    expect(run('audit_doi_holds'),dict(positions=base['doi_only_held_authorships'],mismatches=0),'Preserved DOI-only holds')
    check(release_inputs()==before,'Previously published or source inputs changed')
    save(root/'inputs-after.json',before)

    marker = dict(release_id=DEST,state='validated',validated_at=now(),baseline_release=BASE,source=base['source'],
                  importer_sha256=base['importer_sha256'],archive_sha256=ARCHIVE_SHA256,works=summary['works'],
                  authorships=summary['authorships'],changed_authorships=audit['changes'],grouped_profiles=groups,
                  grouped_authorships=grouped,new_profiles=audit['new_profiles'],existing_profile_attachments=audit['attached'],
                  held_authorships=base['held_authorships'],standalone_unresolved=unresolved,standalone_held=held,
                  missing_orcid_unresolved=expected_unresolved,doi_only_works=base['doi_only_works'],
                  doi_only_held_authorships=base['doi_only_held_authorships'])
    manifest = root/'release_manifest.ndjson'
    if manifest.exists():
        marker['validated_at'] = read(manifest)['validated_at']
        check(read(manifest)==marker,'Release marker payload changed')
    else:
        manifest.write_text(json.dumps(marker)+'\n')
    schema = [(k,'TIMESTAMP' if k=='validated_at' else 'INTEGER' if isinstance(v,int) else 'STRING')
              for k,v in marker.items()]
    objects['release_manifest'] = check_artifact(root,'release_manifest',manifest,schema,1,old,destination=DEST)
    save(root/'output-schema.json',objects)
    verify_dataset(target,destination=DEST)
    billed = sum(e['billed_bytes'] for e in entries(root) if e['event']=='query_actual')
    logical = sum(int(t['numBytes']) for t in objects.values() if t['type']=='TABLE')
    analysis = billed*RATE/TIB
    storage = logical/GIB*STORAGE_USD_PER_GIB
    save(root/'cost-summary.json',dict(billed_bytes=billed,analysis_usd=analysis,batch_load_usd=0,logical_bytes=logical,
         monthly_storage_estimate_usd=storage,incremental_estimated_usd=analysis+storage,
         cumulative_estimated_usd=prior+analysis+storage,remaining_usd=300-prior-analysis-storage,
         rate_usd_tib=RATE,storage_usd_per_gib_month=STORAGE_USD_PER_GIB,vertex_ai_calls=0,publisher_requests=0))
    save(root/'release.json',dict(dataset=target,region=REGION,manifest=marker))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fingerprint-only', action='store_true')
    args = parser.parse_args()
    os.umask(0o077)
    (ROOT/'results').mkdir(mode=0o700,parents=True,exist_ok=True)
    (ROOT/'publication-ledger.jsonl').touch(exist_ok=True)
    if args.fingerprint_only:
        print(json.dumps(archive_fingerprint(ROOT,REVIEW)))
    else:
        publish(ROOT,REVIEW)


if __name__=='__main__':
    main()
