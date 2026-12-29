"""Publish the approved deterministic ORCID archive as a private BigQuery release."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import gzip
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess

from .extract import GIB, PROJECT, RATE, REGION, TIB, bq, check
from .institution_extract import IMPORTER
from .publish_2026 import absent, digest, log, now, query, read, show
from .publish_profiles import check_artifact, entries
from .publish_replay import release_fingerprint, snapshots, write_sql
from .publish_replay_payload import DEST as BASE
from .rules_only_scale import RELEASE, pin
from .scope_reconciliation import save

REVIEW = Path('reports/orcid-deterministic-update-01')
ROOT = Path('reports/publish-orcid-2014-2026-v1')
DEST = 'openalex_resolution_sept26_orcid_2014_2026_v1'
SQL = Path(__file__).with_name('publish_orcid_update_sql')
ARCHIVE_SHA256 = '1a8597f9c9ff5c8a98a38c7ef1f7b051d53f0927bbf42797e1a19d5f2ab3c99a'
SCHEMA = [
    ('work_num', 'INTEGER'), ('source_updated_at', 'TIMESTAMP'), ('author_offset', 'INTEGER'),
    ('publication_year', 'INTEGER'), ('doi', 'STRING'), ('profile_ref', 'STRING'), ('orcid', 'STRING'),
    ('raw_name', 'STRING'), ('canonical_name', 'STRING'), ('is_new', 'BOOLEAN'),
    ('reason_code', 'STRING'), ('name_operation', 'STRING'),
]
PASSTHROUGH = ('work_versions', 'multiple_orcid_holds', 'profile_hold_events',
               'case_profile_holds', 'doi_only_affiliation_holds')
VIEWS = ('assignment_delta_exact', 'authorship_assignments', 'group_profiles', 'author_profiles',
         'standalone_authorships', *PASSTHROUGH)
EXPECTED_ASSIGNMENT_COLUMNS = ('work_id', 'source_updated_at', 'author_offset', 'profile_ref',
                               'profile_state', 'reason_code', 'evidence', 'explanation')
STORAGE_USD_PER_GIB = 0.10


def cloud_ref(dataset, name):
    return f'{PROJECT}.{dataset}.{name}'


def normalize_timestamp(value):
    parsed = datetime.fromisoformat(value.replace(' UTC', '+00:00').replace('Z', '+00:00'))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).isoformat(timespec='microseconds').replace('+00:00', 'Z')


def payload(root, review):
    archive = review / 'review.sqlite3'
    receipt = read(review / 'archive-receipt.json')
    check(receipt['sha256'] == ARCHIVE_SHA256 == digest(archive), 'Approved SQLite archive changed')
    path = root / 'assignment_delta.jsonl.gz'
    manifest = root / 'payload-manifest.json'
    if manifest.exists():
        saved = read(manifest)
        check(saved['archive_sha256'] == ARCHIVE_SHA256 and saved['payload_sha256'] == digest(path)
              and saved['n'] == receipt['rows'], 'Saved upload payload changed')
        return saved
    temp = path.with_suffix('.partial')
    hashes = [0] * 4
    names = [name for name, _ in SCHEMA]
    n = 0
    with sqlite3.connect(archive.resolve().as_uri()+'?mode=ro&immutable=1', uri=True) as db, temp.open('wb') as raw:
        statement = """
            SELECT work_num,source_updated_at,author_offset,publication_year,doi,UPPER(HEX(profile_ref)),
                   orcid,raw_name,canonical_name,is_new,reason_code,name_operation
            FROM assignments JOIN profiles USING(profile_ref)
            ORDER BY work_num,source_updated_at,author_offset
        """
        with gzip.GzipFile(filename='', fileobj=raw, mode='wb', compresslevel=5, mtime=0) as compressed:
            for row in db.execute(statement):
                values = list(row)
                check(all(value is not None for value in values), 'Incomplete approved assignment')
                values[1] = normalize_timestamp(values[1])
                values[9] = bool(values[9])
                encoded = [str(value).lower().encode() if isinstance(value, bool) else str(value).encode()
                           for value in values]
                signature = hashlib.sha256(b''.join(str(len(v)).encode()+b':'+v for v in encoded)).hexdigest()
                for index in range(4):
                    hashes[index] ^= int(signature[index*15:(index+1)*15], 16)
                compressed.write((json.dumps(dict(zip(names, values, strict=True)), ensure_ascii=False)+'\n').encode())
                n += 1
    check(n == receipt['rows'], 'Payload row count differs from the approved archive')
    temp.replace(path)
    saved = dict(archive_sha256=ARCHIVE_SHA256, payload_sha256=digest(path), n=n,
                 **{f'h{i+1}': value for i, value in enumerate(hashes)})
    save(manifest, saved)
    return saved


def fingerprints_sql():
    expressions = []
    for name, kind in SCHEMA:
        if kind == 'TIMESTAMP':
            name = f"FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ',{name},'UTC')"
        elif kind != 'STRING':
            name = f'CAST({name} AS STRING)'
        expressions.append(f"CAST(BYTE_LENGTH({name}) AS STRING),':',{name}")
    signature = ','.join(expressions)
    columns = ','.join(f"BIT_XOR(CAST(CONCAT('0x',SUBSTR(sig,{i*15+1},15)) AS INT64)) AS h{i+1}"
                       for i in range(4))
    return (f"SELECT COUNT(*) AS n,{columns}\nFROM (SELECT TO_HEX(SHA256(CONCAT({signature}))) AS sig "
            f"FROM `{cloud_ref(DEST, 'assignment_delta')}`)\n")


def reference_fingerprints(root, review, expected_rows):
    receipt = root / 'reference-fingerprints.json'
    if receipt.exists():
        value = read(receipt)
        check(value['n'] == expected_rows and value['archive_sha256'] == ARCHIVE_SHA256,
              'Saved reference fingerprints differ from the approved archive')
        return {key: value[key] for key in ('ref_h1','ref_h2','ref_h3','ref_h4')}
    archive = (review/'review.sqlite3').resolve().as_uri()
    hashes = [0]*4
    n = 0
    with sqlite3.connect(archive+'?mode=ro&immutable=1', uri=True) as db:
        for work, offset, reference in db.execute('SELECT work_num,author_offset,UPPER(HEX(previous_profile_ref)) '
                                                  'FROM assignments'):
            signature = hashlib.sha256(f'{work}:{offset}:{reference}'.encode()).hexdigest()
            for index in range(4):
                hashes[index] ^= int(signature[index*15:(index+1)*15], 16)
            n += 1
    check(n == expected_rows, 'Reference fingerprints omit approved rows')
    value = {f'ref_h{i+1}': h for i,h in enumerate(hashes)}
    save(receipt, dict(n=n,archive_sha256=ARCHIVE_SHA256,**value))
    return value


def templates(root):
    folder = root / 'sql'
    folder.mkdir(exist_ok=True)
    final = Path(__file__).with_name('orcid_update_sql') / 'final_assignments.template'
    marker = 'LEFT JOIN update_delta_rows d'
    statement = final.read_text()
    hold = "  WHEN profile_state='held' THEN"
    check(statement.count(marker) == statement.count(hold) == 1, 'Unexpected reviewed explanation template')
    statement = statement.replace(marker, f"LEFT JOIN `{cloud_ref(DEST, 'assignment_delta_exact')}` d")
    statement = statement.replace(hold, "  WHEN reason_code='hold_importer_doi_only' THEN "
                                  "'This work entered scope through the retraction index DOI rule. "
                                  "Its author attribution remains on hold.'\n" + hold)
    generated = {
        'authorship_assignments': statement + 'SELECT * EXCEPT(changed) FROM final_assignments\n',
        'standalone_authorships': f"SELECT * FROM `{cloud_ref(DEST, 'authorship_assignments')}` "
                                  "WHERE profile_state IN ('unresolved','held')\n",
        'audit_payload': fingerprints_sql(),
        **{name: f'SELECT * FROM `{cloud_ref(BASE, name)}`\n' for name in PASSTHROUGH},
    }
    generated.update({path.stem: path.read_text().replace('__DEST__', f'{PROJECT}.{DEST}')
                      .replace('__BASE__', f'{PROJECT}.{BASE}') for path in SQL.glob('*.sql')})
    return {name: write_sql(folder, name, statement) for name, statement in generated.items()}


def pins():
    with ThreadPoolExecutor(max_workers=2) as pool:
        source = pool.submit(pin)
        anchors = pool.submit(snapshots)
        release_objects = {}
        for name in ('release_manifest', 'authorship_assignments', 'author_profiles', 'group_profiles', *PASSTHROUGH):
            obj = show(f'{PROJECT}:{BASE}.{name}')
            check(obj['location'] == REGION, f'Unexpected baseline location: {name}')
            release_objects[name] = {k: obj.get(k) for k in ('etag','schema','view','type','lastModifiedTime')}
        return dict(inputs=source.result(), anchors=release_fingerprint(anchors.result()), replay=release_objects)


def verify_dataset(target, *, destination=DEST):
    obj = show(target)
    check(obj['location']==REGION and obj['datasetReference']==dict(projectId=PROJECT,datasetId=destination),
          'Unexpected publication destination')
    check(not any(isinstance(v,str) and v.casefold() in {'allusers','allauthenticatedusers'}
                  for row in obj.get('access', []) for v in row.values()), 'Unexpected explicit public access')
    return obj


def expect(data, expected, label):
    check(len(data) == 1, f'Unexpected result size: {label}')
    actual = {name: int(data[0][name]) for name in expected}
    check(actual == expected, f'{label} differs from reviewed counts: {actual}')


def publish(root, review):
    incoming = payload(root, review)
    fingerprints = reference_fingerprints(root, review, incoming['n'])
    summary = read(review / 'summary.json')
    prior = summary['cumulative_estimated_usd']
    approved = read(review / 'inputs-before.json')
    check(approved == read(review / 'inputs-after.json'), 'Reviewed inputs changed')
    base = read(RELEASE / 'release.json')['manifest']
    check(digest(IMPORTER)
          == base['importer_sha256'], 'Importer file changed since published replay')
    check(subprocess.check_output(['gcloud','config','get-value','project'],text=True).strip()==PROJECT
          and subprocess.check_output(['gcloud','auth','list','--filter=status:ACTIVE',
                                       '--format=value(account)'],text=True).strip(), 'Unexpected Cloud configuration')
    before = pins()
    check(before['inputs'] == approved, 'Current inputs differ from the approved investigation')
    save(root / 'inputs-before.json', before)
    old = entries(root)
    check({e['job'] for e in old if e['event'].endswith('_submitted')}
          == {e['job'] for e in old if e['event'].endswith('_actual')}, 'Reconcile outstanding jobs before resuming')
    sql = templates(root)
    extra = tuple(cloud_ref(BASE, name) for name in before['replay'])

    def run(stage, dry=False):
        result = root/'results'/f'{stage}.json'
        if result.exists() and not dry:
            check(any(x['event']=='query_actual' and x['stage']==stage and not x.get('error') for x in old)
                  and any(x['event']=='query_plan' and x['stage']==stage and x['query_hash']==digest(sql[stage])
                          for x in old), f'Saved result differs from the publication SQL: {stage}')
            return read(result)
        return query(root,stage,sql[stage],dry_only=dry,destination=DEST,prior=prior,extra_reads=extra)

    target = f'{PROJECT}:{DEST}'
    if not any(e['event']=='dataset_created' and e['dataset']==target for e in old):
        absent(target)
        command = bq('mk','--dataset',
                     '--description=Reviewed deterministic ORCID-only author update for 2014-2026.',
                     target)
        check(command.returncode == 0, (command.stderr or command.stdout)[-500:])
        log(root,event='dataset_created',dataset=target,location=REGION)
    verify_dataset(target)
    objects = {'assignment_delta': check_artifact(root,'assignment_delta',root/'assignment_delta.jsonl.gz',
               SCHEMA,incoming['n'],old,'work_num',destination=DEST)}
    expect(run('audit_payload'), {k: incoming[k] for k in ('n','h1','h2','h3','h4')}, 'Upload fingerprints')
    audit = summary['audit']
    for name in VIEWS:
        obj_ref = f'{target}.{name}'
        if not any(e['event']=='view_created' and e['stage']==name for e in old):
            absent(obj_ref)
            statement = run(name,dry=True)
            command = bq('mk','--use_legacy_sql=false','--view='+statement,obj_ref)
            check(command.returncode == 0, (command.stderr or command.stdout)[-500:])
            log(root,event='view_created',stage=name,query_hash=digest(sql[name]))
        obj = show(obj_ref)
        check(obj['type']=='VIEW' and obj['location']==REGION and not obj['view']['useLegacySql']
              and obj['view']['query'].strip()==sql[name].read_text().strip(), f'Unexpected view definition: {name}')
        if name in ('authorship_assignments','standalone_authorships'):
            check(tuple(f['name'] for f in obj['schema']['fields']) == EXPECTED_ASSIGNMENT_COLUMNS,
                  'Explanations view contains unexpected fields')
        objects[name] = {k:obj[k] for k in ('tableReference','location','type','schema') if k in obj}
        if name == 'assignment_delta_exact':
            expect(run('audit_exact_references'), dict(rows_joined=incoming['n'],invalid_source=0,new_ref_collision=0,
                   invalid_anchor=0,clustered=audit['newly_clustered_positions'],attached=audit['existing_profile_attachments'],
                   new_profiles=audit['new_profiles'],existing_profiles=audit['existing_profiles_touched'],
                   **fingerprints), 'Published changes and recovered version references')

    held = summary['preserved_held_standalone']
    unresolved = summary['projected_unresolved_standalone']
    groups = summary['projected_grouped_profiles']
    grouped = summary['projected_grouped_authorships']
    expect(run('audit_assignments'), dict(authorships=summary['authorships'],grouped=grouped,unresolved=unresolved,
           held=held,grouped_on_hold=audit['held_positions']-held,changes=incoming['n'],incomplete=0,released_holds=0),
           'Final authorship decisions')
    expect(run('audit_doi_holds'), dict(positions=base['doi_only_held_authorships'],mismatches=0),
           'Preserved DOI-only holds')
    expect(run('audit_profiles'), dict(profiles=groups+held+unresolved,authorships=summary['authorships'],shared_profiles=groups,
           grouped_authorships=grouped,groups_on_hold=base['prior_held_group_profiles']+base['additional_profile_review_flags'],
           held_standalone=held,unresolved_standalone=unresolved), 'Final profiles')
    expect(run('audit_group_metadata'), dict(changed_groups=audit['new_profiles']+audit['existing_profiles_touched'],
           invalid_metadata=0), 'Updated group metadata')
    check(pins() == before, 'Existing release or source metadata changed during publication')
    save(root/'inputs-after.json', before)

    marker = dict(release_id=DEST,state='validated',validated_at=now(),baseline_release=BASE,source=base['source'],
                  importer_sha256=base['importer_sha256'],archive_sha256=ARCHIVE_SHA256,
                  payload_sha256=incoming['payload_sha256'],works=base['works'],authorships=summary['authorships'],
                  changed_authorships=incoming['n'],grouped_profiles=groups,grouped_authorships=grouped,
                  new_profiles=audit['new_profiles'],existing_profile_attachments=audit['existing_profile_attachments'],
                  held_authorships=audit['held_positions'],standalone_unresolved=unresolved,
                  standalone_held=held,doi_only_works=base['doi_only_works'],
                  doi_only_held_authorships=base['doi_only_held_authorships'])
    manifest_payload = root/'release_manifest.ndjson'
    if manifest_payload.exists():
        marker['validated_at'] = read(manifest_payload)['validated_at']
        check(read(manifest_payload) == marker, 'Release marker payload changed')
    else:
        manifest_payload.write_text(json.dumps(marker)+'\n')
    schema = [(k,'TIMESTAMP' if k=='validated_at' else 'INTEGER' if isinstance(v,int) else 'STRING')
              for k,v in marker.items()]
    objects['release_manifest'] = check_artifact(root,'release_manifest',manifest_payload,schema,1,old,destination=DEST)
    save(root/'output-schema.json',objects)
    verify_dataset(target)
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
    parser.add_argument('--payload-only', action='store_true')
    args = parser.parse_args()
    os.umask(0o077)
    (ROOT/'results').mkdir(mode=0o700,parents=True,exist_ok=True)
    (ROOT/'publication-ledger.jsonl').touch(exist_ok=True)
    if args.payload_only:
        print(payload(ROOT, REVIEW))
    else:
        publish(ROOT, REVIEW)


if __name__ == '__main__':
    main()
