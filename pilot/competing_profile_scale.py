"""Private full-corpus run on the frozen seed-affiliation competing decisions."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import os
import time
from pathlib import Path

from .competing_profile_holdout import ROOT as HOLDOUT
from .extract import GIB, HEADER, RATE, REGION, TIB, check, run
from .full_export import temporary_table
from .institution_extract import IMPORTER, WORK
from .publish_2026 import digest, read, show
from .publish_replay import write_sql
from .scope_reconciliation import save
from .seed_affiliation import ROOT as SEED
from .seed_affiliation_rejected_examples import show_temp
from .seed_affiliation_review_examples import BASE, snapshot

ROOT=Path(os.environ.get('OPENALEX_COMPETING_RUN','reports/competing-profile-broader-2014-2026-01'))
SQL=Path(__file__).with_name('competing_scale_sql')


def prepare(seed,baseline):
    (ROOT/'results').mkdir(mode=0o700,parents=True,exist_ok=True)
    (ROOT/'sql').mkdir(exist_ok=True)
    ledger=ROOT/'cost-ledger.csv'
    if not ledger.exists():
        ledger.write_text(HEADER+'\n')
    check(read(HOLDOUT/'summary.json')['scale_gate_passed'],'Fresh validation has not cleared the corpus gate')
    if baseline is None:
        check(digest(IMPORTER)==read(seed/'run-settings.json')['importer_sha256'],
              'The importer eligibility SQL changed since the pinned seed pass')
        prior=read(HOLDOUT/'cost-summary.json')['cumulative_estimated_usd']
        before=snapshot()
        check(before==read(HOLDOUT/'inputs-after.json'),'Baseline changed since holdout')
    else:
        from .repeat_seed_affiliation import pins
        check(digest(IMPORTER)==read(baseline.release/'release.json')['manifest']['importer_sha256'],
              'The importer eligibility SQL changed since the pinned seed pass')
        prior=read(seed/'review-reports.json')['cumulative_estimated_usd']
        before=pins(baseline)
        check(before==read(seed/'inputs-after.json'),'Baseline changed since the seed pass')
        save(ROOT/'baseline-release.json',read(baseline.release/'release.json'))
    save(ROOT/'starting-cost.json',dict(cumulative_estimated_usd=prior))
    save(ROOT/'inputs-before.json',before)
    refs=show_temp(seed)|read(seed/'temporary-inputs.json')
    save(ROOT/'temporary-inputs.json',refs)
    return prior,refs


def compact_predecessor(baseline, before):
    rounds=ROOT.parent.parent/'rounds.json'
    if baseline is None or not rounds.is_file():
        return None
    for wave in reversed(read(rounds)['rounds']):
        if not wave['competing_review']:
            continue
        root=Path(wave['competing_review'])
        archive=root/'works-compact.sqlite3'
        receipt=root/'works-compact-archive-receipt.json'
        if not archive.is_file() or not receipt.is_file():
            continue
        pin=read(receipt)
        if pin['expiration_ms'] <= int(time.time()*1000):
            continue
        check(archive.stat().st_size==pin['bytes'],'Previous compact archive changed')
        check(read(root/'inputs-after.json')[WORK.replace('.',':',1)]==before[WORK.replace('.',':',1)],
              'Raw source changed since the previous compact archive')
        table=show(pin['table'])
        check(table['location']==REGION and int(table['numRows'])==pin['rows']
              and int(table['numBytes'])==pin['logical_bytes']
              and int(table['expirationTime'])==pin['expiration_ms'],'Previous compact export changed')
        return dict(archive=str(archive),receipt=str(receipt),table=pin['table'].replace(':','.',1))
    return None


def extract(end, seed=SEED, baseline=None):
    prior,refs=prepare(seed,baseline)
    base=baseline.release_ref if baseline is not None else BASE
    historical={name:temporary_table(read(seed/'results'/f'{stage}.json')['job']).replace(':','.',1)
                for name,stage in (('history','21history_byline_temp'),('version_guards','21version_guards_temp'))}
    save(ROOT/'historical-inputs.json',historical)
    refs.update(historical)
    predecessor=compact_predecessor(baseline,read(ROOT/'inputs-before.json'))
    if predecessor and end>=33:
        save(ROOT/'work-archive-predecessor.json',predecessor)
        refs['old_compact_works']=predecessor['table']
    statements=[('10start','SELECT 1 AS session_ready\n')]
    statements += [(file.stem,file.read_text()) for file in sorted(SQL.glob('*.sql'))
                   if int(file.stem[:2])<=min(end,33) and (baseline is None or file.stem!='28work_export_temp')]
    if predecessor and end>=33:
        statements.extend((file.stem,file.read_text()) for file in sorted(SQL.glob('3[45]*.sql')))
    for stage,sql in statements:
        if baseline is not None and stage=='33compact_audit':
            sql=sql.replace('broader_work_export','broader_bylines')
        for name,value in (refs|dict(base=base,raw=WORK)).items():
            sql=sql.replace(f'__{name.upper()}__',value)
        source=write_sql(ROOT/'sql',stage,sql)
        result=ROOT/'results'/f'{stage}.json'
        if result.exists():
            with (ROOT/'cost-ledger.csv').open() as stream:
                check(any(r['purpose']==stage and r['status']=='done' and r['sha256']==digest(source)
                          for r in csv.DictReader(stream)),'Saved scale query differs from receipt')
        else:
            allowed=tuple(f'{base}.{t}' for t in ('group_profiles','authorship_assignments','multiple_orcid_holds'))
            run(ROOT,prior,source,extra_reads=(*refs.values(),*allowed))
        if stage.endswith('_audit'):
            print(stage,read(result),flush=True)
        if stage=='12contests_audit':
            check(int(read(result)[0]['contests'])==read(seed/'summary.json')['funnel']['targets_with_competing_profiles'],
                  'Scale stage failed to reproduce the frozen competing cohort')
        if stage=='17keys_audit':
            row=read(result)[0]
            check(int(row['inconsistent_keys'])==0 and row['expected_memberships']==row['observed_memberships'],
                  'Input memberships are incomplete or have competing versions')
        if stage=='27works_audit':
            row={k:int(v) for k,v in read(result)[0].items()}
            check(row.pop('wrong_versions')==row.pop('offset_mismatches')==0 and len(set(row.values()))==1,
                  'The work evidence does not reconcile by version and byline offset')
        if stage=='31archive_audit':
            row={k:int(v) for k,v in read(result)[0].items()}
            check(row.pop('joined_targets')==int(read(ROOT/'results/12contests_audit.json')[0]['contests'])
                  and not any(row.values()),'The candidate history or incoming hold audit failed')
        if stage=='33compact_audit':
            check(len(set(read(result)[0].values()))==1,'Compact work evidence lost source rows')
        if stage=='35compact_changes_audit':
            row={k:int(v) for k,v in read(result)[0].items()}
            expected=int(read(ROOT/'results/33compact_audit.json')[0]['expected'])
            check(expected==row['expected']==row['reused']+row['reloaded'] and row['mismatches']==0,
                  'Compact archive reuse has a missing or changed payload')
    if end>=30:
        after=snapshot() if baseline is None else pins_for(baseline)
        check(after==read(ROOT/'inputs-before.json'),'Source or published release changed during full extraction')
        save(ROOT/'inputs-after.json',after)


def pins_for(baseline):
    from .repeat_seed_affiliation import pins
    return pins(baseline)


def cost(*, cumulative_limit=300):
    with (ROOT/'cost-ledger.csv').open() as stream:
        jobs=list(csv.DictReader(stream))
    completed={row['job'] for row in jobs if row['status'] in {'done','error'}}
    check({row['job'] for row in jobs if row['status']=='submitted'}<=completed,
          'A corpus query is missing its billing receipt')
    billed=sum(int(row['billed'] or 0) for row in jobs if row['status'] in {'done','error'})
    refs=sorted((ROOT/'results').glob('*_temp.json'))

    def receipt(path):
        table=temporary_table(read(path)['job'])
        obj=show(table)
        return dict(stage=path.stem,table=table,rows=int(obj['numRows']),bytes=int(obj['numBytes']),
                    creation_ms=int(obj['creationTime']),expiration_ms=int(obj['expirationTime']))

    with ThreadPoolExecutor(max_workers=5) as pool:
        tables=list(pool.map(receipt,refs))
    storage=sum(t['bytes']/GIB*(t['expiration_ms']-t['creation_ms'])/(1000*86400*30)*0.10 for t in tables)
    analysis=billed*RATE/TIB
    recorded=ROOT/'starting-cost.json'
    prior=read(recorded if recorded.exists() else HOLDOUT/'cost-summary.json')['cumulative_estimated_usd']
    summary=dict(billed_bytes=billed,bigquery_jobs=len(completed),analysis_usd=analysis,
                 temporary_storage_upper_usd=storage,incremental_estimated_usd=analysis+storage,
                 cumulative_estimated_usd=prior+analysis+storage,remaining_usd=cumulative_limit-prior-analysis-storage,
                 vertex_ai_calls=0,publisher_requests=0,external_orcid_requests=0)
    check(summary['remaining_usd']>0,'Cumulative budget exceeded')
    save(ROOT/'temporary-storage.json',tables)
    save(ROOT/'cost-summary.json',summary)
    print(summary,flush=True)


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--end',type=int,default=14)
    parser.add_argument('--cost',action='store_true')
    parser.add_argument('--seed',type=Path)
    parser.add_argument('--baseline',type=Path)
    args=parser.parse_args()
    if args.cost:
        cost()
    elif args.seed or args.baseline:
        from .repeat_seed_affiliation import PassInputs
        check(args.seed and args.baseline,'Pass both an audited seed run and its published baseline')
        base=read(args.baseline/'release.json')['manifest']['release_id']
        extract(args.end,args.seed,PassInputs(args.seed,base,args.baseline))
    else:
        extract(args.end)
