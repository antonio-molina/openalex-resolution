"""Publish the reviewed 2025 matches with read-only checks against the 2026 release."""
import argparse
import json
import os
from pathlib import Path
import subprocess

from .extract import PROJECT, REGION, SOURCE, bq, check
from .publish_2026 import (
    DEST as ANCHOR, WORK_SCHEMA, absent, digest, load_table, log, now, query, read, show,
)

DEST = 'openalex_resolution_sept26_2025_v1'
SQL = Path(__file__).with_name('publish_2025_sql')
ANCHOR_OBJECTS = ('work_versions', 'authorship_assignments', 'proposed_author_groups',
                  'multiple_orcid_holds', 'release_manifest')
FLAG_SCHEMA = [
    ('published_ref', 'STRING'), ('n_2026', 'INTEGER'), ('earlier_positions', 'INTEGER'),
    ('accepted_2025', 'INTEGER'), ('distinct_full_names', 'INTEGER'), ('missing_names', 'INTEGER'),
    ('name_or_work_conflict', 'BOOLEAN'), ('cross_year_doi', 'BOOLEAN'), ('repeated_work', 'BOOLEAN'),
]
MANIFEST_SCHEMA = [
    ('release_id', 'STRING'), ('state', 'STRING'), ('validated_at', 'TIMESTAMP'),
    ('source', 'STRING'), ('source_modified_ms', 'INTEGER'), ('policy', 'STRING'),
    ('works', 'INTEGER'), ('authorships', 'INTEGER'), ('matched_2026_groups', 'INTEGER'),
    ('proposed_2025_groups', 'INTEGER'), ('flagged_2026_groups', 'INTEGER'),
    ('archive_sha256', 'STRING'), ('anchor_release', 'STRING'), ('anchor_archive_sha256', 'STRING'),
]


def save(path, data):
    path.write_text(json.dumps(data, indent=2, sort_keys=True)+'\n')


def cloud_snapshot(dataset, names):
    ref = f'{PROJECT}:{dataset}'
    metadata = show(ref)
    check(metadata['datasetReference']==dict(projectId=PROJECT, datasetId=dataset)
          and metadata['location']==REGION, 'Unexpected dataset metadata')
    return {'dataset': metadata, 'objects': {name: show(f'{ref}.{name}') for name in names}}


def verify(root, run, audit):
    for stage, expected in (('verify_shards', 'expected-shards.json'),
                            ('verify_anchor_shards', 'expected-anchor-shards.json')):
        actual = {r['shard']:{k:int(v) for k,v in r.items() if k!='shard'} for r in run(stage)}
        check(actual==read(root/expected), f'Archive fingerprint mismatch in {stage}')
    source = run('verify_source_keys')[0]
    check(int(source['errors'])==0 and int(source['works'])==audit['works']
          and int(source['positions'])==sum(audit['statuses'].values()), 'Source key mismatch')
    assignments = run('verify_assignments')
    check({r['disposition']:int(r['occurrences']) for r in assignments}==audit['statuses'],
          'Published dispositions differ from reviewed snapshot')
    group_rows = run('verify_groups')
    check({r['disposition'] for r in group_rows}==audit['metrics'].keys(),
          'Missing or unexpected group disposition')
    for row in group_rows:
        metrics = audit['metrics'][row['disposition']]
        check(int(row['invalid'])==0 and int(row['group_count'])==int(metrics['group_count'])
              and int(row['occurrences'])==int(metrics['positions']), 'Group or cross-year reference mismatch')
    flags = run('verify_anchors')[0]
    check(int(flags['flags'])==int(flags['distinct_flags'])==audit['anchor_impact']['anchors_flagged_for_review']
          and int(flags['invalid'])==0, 'Flagged anchor changed or accepted a 2025 match')


def publish(root, pilot):
    active = subprocess.check_output(['gcloud','auth','list','--filter=status:ACTIVE',
                                       '--format=value(account)'],text=True).strip()
    configured = subprocess.check_output(['gcloud','config','get-value','project'],text=True).strip()
    check(active and configured==PROJECT, 'Unexpected Cloud profile')
    cloud_snapshot(SOURCE, ())
    dest = f'{PROJECT}:{DEST}'
    absent(dest)
    audit = read(pilot/'audit.json')
    prior = audit['cumulative_estimate_usd']
    payload = read(root/'payload-manifest.json')
    receipt = read(pilot/'archive-receipt.json')
    check(audit['verified_local_archive'] and payload['works']==audit['works']
          and payload['positions']==sum(audit['statuses'].values())
          and payload['source_archive_sha256']==receipt['sha256']
          and payload['anchor_flags']==audit['anchor_impact']['anchors_flagged_for_review'], 'Unverified pilot input')
    for name,file in payload['files'].items():
        local = root/'payload'/name
        check(local.stat().st_size==file['bytes'] and digest(local)==file['sha256'], 'Payload changed')
    (root/'results').mkdir(exist_ok=True)
    (root/'publication-ledger.jsonl').touch()
    pin = read(root/'expected-source.json')
    expected_anchor = read(root/'expected-anchor.json')

    def run(stage, template=None, dry_only=False):
        anchor_reads = tuple(f'{PROJECT}.{ANCHOR}.{name}' for name in ('release_manifest','proposed_author_groups'))
        return query(root, stage, SQL/f'{template or stage}.sql', dry_only=dry_only,
                     destination=DEST, prior=prior, extra_reads=anchor_reads)

    check(run('source_before','source_metadata')==[pin], 'Reviewed raw snapshot changed')
    check(run('anchor_before','anchor_metadata')==expected_anchor, 'Reviewed 2026 release changed')
    before = cloud_snapshot(ANCHOR, ANCHOR_OBJECTS)
    save(root/'anchor-before.json', before)
    description = ('Reviewed 2025 authorship release with published 2026 group references and held conflicts. '
                   'Read release_manifest for validation state.')
    made = bq('mk','--dataset','--description='+description,dest)
    check(made.returncode==0, (made.stderr or made.stdout)[-400:])
    cloud_snapshot(DEST, ())
    log(root,event='dataset_created',dataset=dest,location=REGION)
    tables = {}
    tables['work_versions'] = load_table(root,'work_versions',root/'payload/work_versions.json.gz',
                                        WORK_SCHEMA,audit['works'],'work_id',destination=DEST)
    tables['anchor_review'] = load_table(root,'anchor_review',root/'payload/anchor_review.jsonl',
                                        FLAG_SCHEMA,payload['anchor_flags'],destination=DEST)
    for name in ('authorship_assignments','proposed_author_groups'):
        ref = f'{dest}.{name}'
        absent(ref)
        select = run(name,dry_only=True)
        created = bq('mk','--use_legacy_sql=false','--view='+select,ref)
        check(created.returncode==0,(created.stderr or created.stdout)[-500:])
        view = show(ref)
        check(view['type']=='VIEW' and view['location']==REGION and not view['view']['useLegacySql'], 'Invalid view')
        tables[name] = {k:view[k] for k in ('tableReference','location','type','schema') if k in view}
        log(root,event='view_created',stage=name,query_hash=digest(SQL/f'{name}.sql'))
    verify(root, run, audit)
    check(run('source_after','source_metadata')==[pin], 'Source changed during publication')
    check(run('anchor_after','anchor_metadata')==expected_anchor, 'Anchor release changed during publication')
    after = cloud_snapshot(ANCHOR, ANCHOR_OBJECTS)
    save(root/'anchor-after.json', after)
    check(before==after, '2026 release metadata changed during publication')
    row = dict(release_id=DEST,state='validated',validated_at=now(),
               source=f'{PROJECT}.{SOURCE}.works_raw',source_modified_ms=int(pin['last_modified_time']),
               policy='2025-orcid-name-cross-year-v1',works=payload['works'],authorships=payload['positions'],
               matched_2026_groups=int(audit['metrics']['matched_2026_orcid_name']['group_count']),
               proposed_2025_groups=int(audit['metrics']['proposed_orcid_name']['group_count']),
               flagged_2026_groups=payload['anchor_flags'],archive_sha256=payload['source_archive_sha256'],
               anchor_release=ANCHOR,anchor_archive_sha256=expected_anchor[0]['archive_sha256'])
    manifest_payload = root/'payload/release_manifest.jsonl'
    manifest_payload.write_text(json.dumps(row)+'\n')
    tables['release_manifest'] = load_table(root,'release_manifest',manifest_payload,MANIFEST_SCHEMA,1,
                                            destination=DEST)
    save(root/'output-schema.json',tables)
    save(root/'release.json',dict(dataset=dest,region=REGION,manifest=row))


if __name__=='__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument('run_directory',type=Path)
    parser.add_argument('--pilot',type=Path,default=Path('reports/pilot-match-2025'))
    options = parser.parse_args()
    publish(options.run_directory, options.pilot)
