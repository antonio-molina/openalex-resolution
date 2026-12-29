"""Measure the pilot sampling frame and record design-weighted proposal coverage."""
from collections import Counter

from .extract import RATE,TIB,check,run
from .likely_match_extract import ROOT
from .profile_equilibrium import ledger
from .publish_2026 import digest,read
from .publish_replay import write_sql
from .scope_reconciliation import save


def main():
    name='25sampling_frame'
    sample=(ROOT/'sql/11sample_temp.sql').read_text()
    frame=sample[sample.index('WITH frame'):sample.index("SELECT CONCAT('case-'")]
    path=write_sql(ROOT/'sql',name,frame+'SELECT stratum,COUNT(*) AS profiles FROM labeled GROUP BY stratum\n')
    receipt=ROOT/'results'/f'{name}.json'
    budget=read(ROOT/'budget-plan.json')
    if not receipt.exists():
        run(ROOT,budget['prior_estimated_usd'],path,extra_reads=read(ROOT/'inputs-after.json'),
            analysis_limit=budget['pilot_analysis_cap_usd'],cumulative_limit=budget['cumulative_cap_usd'],
            storage_reserve=budget['temporary_storage_reserve_usd'])
    check(any(r['purpose']==name and r['status']=='done' and r['sha256']==digest(path) for r in ledger(ROOT)),
          'Sampling frame lacks a matching SQL receipt')
    population={r['stratum']:int(r['profiles']) for r in read(receipt)}
    published=read(ROOT.parent/'publish-profile-equilibrium-2014-2026-v1/release.json')['manifest']
    check(sum(population.values())==published['provisional_profiles']+published['held_profiles'],
          'Sampling frame differs from the publication census')
    decisions=[r for r in read(ROOT/'decisions.json') if r['stratum']!='masked_control']
    totals=Counter(d['stratum'] for d in decisions)
    accepted=Counter(d['stratum'] for d in decisions if d['outcome']=='proposed')
    cells={name:dict(population=n,sampled=totals[name],accepted=accepted[name])
           for name,n in population.items()}
    weighted=sum(c['population']*c['accepted']/c['sampled'] for c in cells.values())/sum(population.values())
    save(ROOT/'sampling-frame.json',dict(strata=cells,weighted_focal_proposal_coverage=weighted))
    before=read(ROOT/'audited-cost-summary.json')
    charged=sum(int(r['billed'] or 0) for r in ledger(ROOT))
    analysis=charged*RATE/TIB
    incremental=analysis+before['one_day_storage_estimated_usd']
    cumulative=budget['prior_estimated_usd']+incremental
    save(ROOT/'final-cost-summary.json',dict(before,billed_bytes=charged,sql_estimated_usd=analysis,
        incremental_estimated_usd=incremental,cumulative_estimated_usd=cumulative,
        remaining_usd=budget['cumulative_cap_usd']-cumulative))
    print(cells,weighted,flush=True)


if __name__=='__main__':
    main()
