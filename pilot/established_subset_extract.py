"""Freeze established-profile contests and complete current histories for a review draft."""
import argparse
import csv
from decimal import Decimal
import os
import subprocess
from pathlib import Path

from . import competing_profile_scale
from .extract import HEADER, PROJECT, REGION, check, run
from .institution_extract import IMPORTER, WORK
from .publish_2026 import digest, read, show
from .publish_replay import write_sql
from .scope_reconciliation import save

ROOT = Path(os.environ.get('OPENALEX_COMPETING_RUN', 'reports/established-subsets-01'))
ROUND = Path('reports/seed-affiliation-iteration-01/round-03/competing')
FOLLOWUP = Path('reports/provisional-corpus-02')
RELEASE = Path('reports/publish-provisional-2014-2026-v1')
SQL = Path(__file__).with_name('competing_scale_sql')
SUBSETS = Path(__file__).with_name('established_subset_sql')


def receipt(directory, file, stage):
    return next(row['table'].replace(':', '.', 1) for row in read(directory/file)
                if row['stage'] == stage)


def extract(release=RELEASE, followup=FOLLOWUP, historical=ROUND, *, reuse_archive=True):
    check(subprocess.check_output(['gcloud','config','get-value','project'],text=True).strip()==PROJECT
          and subprocess.check_output(['gcloud','auth','list','--filter=status:ACTIVE',
                                       '--format=value(account)'],text=True).strip(),'Unexpected Cloud configuration')
    manifest = read(release/'release.json')['manifest']
    check(manifest['state'] == 'validated' and digest(IMPORTER) == manifest['importer_sha256'],
          'The validated importer scope changed')
    base = f"{PROJECT}.{manifest['release_id']}"
    refs = dict(base=base, raw=WORK,
                old_contests=receipt(historical,'temporary-storage.json','11contests_temp'),
                **{name:receipt(followup,'temporary-tables.json',stage) for name,stage in (
                    ('hits','25context_hits_temp'), ('inventory','13inventory_temp'), ('work_scope','11work_scope_temp'))})
    schema = read(release/'output-schema.json')
    names = ('group_profiles','authorship_assignments','profile_redirects','multiple_orcid_holds',
             'case_profile_holds','doi_only_affiliation_holds','profile_hold_events','prior_standalone_hold_history')
    published = [f'{base}.{name}' for name in names]
    raw_pin = read(followup/'inputs-after.json')[WORK]
    def pins(include_temporary):
        expected = {WORK:raw_pin, **dict(zip(published,(schema[name] for name in names)))}
        refs_to_show = [WORK,*published]
        if include_temporary:
            refs_to_show.extend(ref for key,ref in refs.items() if key not in ('base','raw'))
        result = {}
        for ref in refs_to_show:
            obj = show(ref.replace('.',':',1))
            check(obj['location']==REGION and all(obj.get(k)==v for k,v in expected.get(ref,{}).items()),
                  f'Cloud input changed: {ref}')
            result[ref] = {k:obj[k] for k in ('etag','schema','lastModifiedTime','view','expirationTime','numRows') if k in obj}
        return result

    ROOT.mkdir(mode=0o700,parents=True,exist_ok=True)
    (ROOT/'results').mkdir(exist_ok=True)
    (ROOT/'sql').mkdir(exist_ok=True)
    ledger = ROOT/'cost-ledger.csv'
    if not ledger.exists():
        ledger.write_text(HEADER+'\n')
    prior = read(followup/'summary.json')['cost']['cumulative_usd']
    predecessor_path = historical/'work-archive-predecessor.json'
    predecessor = read(predecessor_path) if reuse_archive and predecessor_path.exists() else None
    if predecessor:
        receipt_data = read(Path(predecessor['receipt']))
        previous = show(receipt_data['table'])
        check(Path(predecessor['archive']).stat().st_size==receipt_data['bytes']
              and previous['location']==REGION and int(previous['numRows'])==receipt_data['rows']
              and int(previous['numBytes'])==receipt_data['logical_bytes']
              and int(previous['expirationTime'])==receipt_data['expiration_ms'],'Prior exact archive changed')
    before = pins(not (ROOT/'results/11contests_temp.json').exists())
    if (ROOT/'inputs-before.json').exists():
        check(all(read(ROOT/'inputs-before.json')[ref]==data for ref,data in before.items()),
              'Frozen input changed')
    else:
        save(ROOT/'inputs-before.json',before)
        save(ROOT/'starting-cost.json',dict(cumulative_estimated_usd=prior))
        save(ROOT/'baseline-release.json',read(release/'release.json'))
    stages_to_reuse = ('12contests_audit','13profiles_temp','14profiles_audit','16work_keys_temp','17keys_audit',
             '19headers_temp','20primary_temp','21ranked_temp','22affiliations_temp','26history_temp',
             '27works_audit','29profile_export_temp','30contest_export_temp','31archive_audit',
             '32compact_work_export_temp','33compact_audit')
    stages = {'10start':'SELECT 1 AS session_ready\n'}
    stages.update({name:(SQL/f'{name}.sql').read_text() for name in stages_to_reuse})
    stages.update({p.stem:p.read_text() for p in SUBSETS.glob('*.sql')})
    if predecessor:
        save(ROOT/'work-archive-predecessor.json',predecessor)
        refs['old_compact_works'] = predecessor['table']
        stages.update({name:(SQL/f'{name}.sql').read_text() for name in
                       ('34compact_changes_temp','35compact_changes_audit')})
    else:
        check(not (ROOT/'work-archive-predecessor.json').exists(),'A resumed run must keep its archived predecessor')
    for stage, sql in sorted(stages.items()):
        for name, value in refs.items():
            sql = sql.replace(f'__{name.upper()}__',value)
        if stage == '33compact_audit':
            sql = sql.replace('broader_work_export','broader_bylines')
        path = write_sql(ROOT/'sql',stage,sql)
        result = ROOT/'results'/f'{stage}.json'
        if result.exists():
            with ledger.open() as stream:
                check(any(r['purpose']==stage and r['status']=='done' and r['sha256']==digest(path)
                          for r in csv.DictReader(stream)), 'Cached job receipt mismatch')
        else:
            run(ROOT,prior,path,extra_reads=(*refs.values(),*published),analysis_limit=30,cumulative_limit=150)
        if stage.endswith('_audit'):
            row = {k:int(Decimal(v)) for k,v in read(result)[0].items()}
            print(stage,row,flush=True)
            if stage=='17keys_audit':
                check(row['inconsistent_keys']==0 and row['expected_memberships']==row['observed_memberships'],
                      'Current candidate memberships did not reconcile')
            if stage=='27works_audit':
                check(row.pop('wrong_versions')==row.pop('offset_mismatches')==0 and len(set(row.values()))==1,
                      'Work versions or authorship offsets did not reconcile')
            if stage=='31archive_audit':
                check(row.pop('joined_targets')==int(read(ROOT/'results/12contests_audit.json')[0]['contests'])
                      and not any(row.values()),'The candidate history or incoming hold audit failed')
            if stage=='33compact_audit':
                check(len(set(row.values()))==1,'Incomplete compact archive')
            if stage=='35compact_changes_audit':
                check(row['expected']==row['reused']+row['reloaded'] and row['mismatches']==0,
                      'Changed work archive failed payload parity')
    after = pins(False)
    check(all(before[ref]==data for ref,data in after.items()),'Source or published release changed')
    save(ROOT/'inputs-after.json',after)
    competing_profile_scale.ROOT = ROOT
    competing_profile_scale.cost(cumulative_limit=150)


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--release',type=Path,default=RELEASE)
    parser.add_argument('--followup',type=Path,default=FOLLOWUP)
    parser.add_argument('--historical',type=Path,default=ROUND)
    parser.add_argument('--no-archive-reuse',action='store_true')
    args = parser.parse_args()
    extract(args.release,args.followup,args.historical,reuse_archive=not args.no_archive_reuse)
