"""Evaluate established-profile competition before resolving outward attachments."""
import argparse
import os
from pathlib import Path

from .extract import HEADER, RATE, TIB, check, run
from .likely_match_convergence import ROOT as CONVERGENCE
from .likely_match_scale import ROOT as SCALE
from .profile_equilibrium import ledger, ref_of
from .profile_outward import ROOT as OUTWARD
from .publish_2026 import digest, read
from .publish_replay import write_sql
from .publish_seed_promotions import metadata
from .representative_history_extract import storage_receipt
from .scope_reconciliation import save

ROOT = Path('reports/profile-outward-merge-evaluation-01')
RESET = Path('reports/budget-resets/outward-profile-merges-200.json')
SQL = Path(__file__).with_name('profile_outward_merge_sql')
CAP = 12
RESERVE = 1


def full_queries():
    for path in sorted(SQL.glob('*.sql')):
        number=int(path.stem[:2])
        query=path.read_text()
        if number<=32:
            yield path.stem,query
            continue
        name=f'{number+20:02d}'+path.stem[2:]
        query=query.replace('LIMIT 25','LIMIT 129').replace('target_count>24','target_count>128').replace(
            'target_count<=24','target_count<=128')
        for table in ('cohorts','pairs','positions','history','separations','guards','support'):
            query=query.replace(f'po_merge_{table}',f'po_merge_complete_{table}')
        if number==44:
            for shard in range(4):
                partitioned=query.replace('ORDER BY ref,w,k',
                    f'WHERE MOD(ABS(MOD(FARM_FINGERPRINT(ref),4)),4)={shard} ORDER BY ref,w,k')
                yield f'64{shard}_members',partitioned
        else:
            yield name,query


def main(end=99):
    os.umask(0o077)
    (ROOT/'sql').mkdir(parents=True,exist_ok=True)
    (ROOT/'results').mkdir(exist_ok=True)
    (ROOT/'.session').write_text((OUTWARD/'.session').read_text())
    receipt=ROOT/'cost-ledger.csv'
    if not receipt.exists():
        receipt.write_text(HEADER+'\n')
    budget=read(RESET)
    prior=budget['spent_at_reset_usd']
    limit=budget['cumulative_limit_usd']
    check(prior+CAP<=limit,'Insufficient budget for the merge recheck')
    saved=read(OUTWARD/'inputs-after.json')
    expected={ref:{k:v for k,v in obj.items() if k in ('etag','schema','numRows','expirationTime')}
              for ref,obj in saved.items()}
    fields={'draft':(CONVERGENCE,'45final_temp'),'manual':(CONVERGENCE,'17manual_temp'),
            'routes':(CONVERGENCE,'44routes_temp'),'features':(SCALE,'16positions_temp'),
            'works':(SCALE,'11work_context_temp')}
    refs={k:ref_of(*v) for k,v in fields.items()}
    check(set(refs.values())<=expected.keys(),'Unexpected unpinned evidence table')
    before=metadata(expected)
    save(ROOT/'inputs-before.json',before)
    save(ROOT/'budget-plan.json',dict(budget_id=budget['budget_id'],prior_usd=prior,cumulative_limit_usd=limit,
         run_cap_usd=CAP,storage_reserve_usd=RESERVE,ai_calls=0))
    for name,sql in full_queries():
        if int(name[:2])>end:
            continue
        for key,ref in refs.items():
            sql=sql.replace(f'__{key.upper()}__',ref)
        path=write_sql(ROOT/'sql',name,sql)
        if (ROOT/'results'/f'{name}.json').exists():
            check(any(x['purpose']==name and x['status']=='done' and x['sha256']==digest(path) for x in ledger(ROOT)),
                  'Result has no matching query receipt')
        else:
            run(ROOT,prior,path,extra_reads=expected,analysis_limit=CAP-RESERVE,cumulative_limit=limit,storage_reserve=RESERVE)
    if end<90:
        return
    after=metadata(expected)
    check(after==before,'Pinned input changed')
    save(ROOT/'inputs-after.json',after)
    storage_receipt(ROOT)
    billed=sum(int(x['billed'] or 0) for x in ledger(ROOT))
    storage=read(ROOT/'temporary-storage.json')['estimated_usd_through_expiry']
    analysis=billed*RATE/TIB
    total=analysis+storage
    check(total<=CAP,'Run budget exceeded')
    save(ROOT/'cost-summary.json',dict(budget_id=budget['budget_id'], billed_bytes=billed,bigquery_analysis_usd=analysis,
         temporary_storage_usd=storage,incremental_estimated_usd=total,cumulative_estimated_usd=prior+total,
         remaining_usd=limit-prior-total,limit_usd=limit,ai_calls=0))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--end',type=int,default=99)
    main(parser.parse_args().end)
