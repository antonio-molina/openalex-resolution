"""Recheck the three historical-marker abstentions on the frozen sample."""
import os

from .established_retrieval import ROOT as PILOT
from .extract import HEADER, RATE, TIB, check, run
from .profile_equilibrium import ledger
from .publish_2026 import digest, read
from .publish_replay import write_sql
from .publish_seed_promotions import metadata
from .representative_history_extract import storage_receipt
from .scope_reconciliation import save

ROOT = PILOT/'publisher-validation'
RUN_CAP = 1
RESERVE = .1


def main():
    os.umask(0o077)
    (ROOT/'sql').mkdir(parents=True,exist_ok=True)
    (ROOT/'results').mkdir(exist_ok=True)
    if not (ROOT/'cost-ledger.csv').exists():
        (ROOT/'cost-ledger.csv').write_text(HEADER+'\n')
    (ROOT/'.session').write_text((PILOT/'.session').read_text())
    pins = read(PILOT/'inputs-after.json')
    # Metadata from the completed pilot includes additional audit fields. Pin
    # stable fingerprints, since last-read details may differ between requests.
    pins = {ref:{k:v for k,v in obj.items() if k in ('etag','numRows','schema','expirationTime')}
            for ref,obj in pins.items()}
    before = metadata(pins)
    save(ROOT/'inputs-before.json',before)
    prior = read(PILOT/'cost-summary.json')['cumulative_estimated_usd']
    check(prior + RUN_CAP <= 150, 'Follow-up cannot fit in the remaining cumulative budget')
    def sql(name):
        return (PILOT/'sql'/f'{name}.sql').read_text()
    old_condition = "WHEN a.held OR b.held THEN 'held_profile'"
    original = sql('21checked_temp')
    check(original.count(old_condition)==1,'Historical marker clause changed')
    no_legacy = original.replace('ef_checked AS','ef_followup_checked AS').replace(old_condition,
        "WHEN (a.held OR b.held) AND old.w IS NULL THEN 'held_profile'").replace(
        'JOIN ef_history a',"""LEFT JOIN ef_joint old ON old.w=r.w AND old.k=r.k AND old.ts=r.ts AND old.result='held_profile'
JOIN ef_history a""")
    stages = {
        '31checked_temp': no_legacy,
        '32choices_temp': sql('23choices_temp').replace('ef_choices AS','ef_followup_choices AS')
                             .replace('FROM ef_checked ','FROM ef_followup_checked '),
        '33joint_temp': sql('24joint_temp').replace('ef_joint AS','ef_followup_joint AS')
                           .replace('FROM ef_choices','FROM ef_followup_choices'),
        '34cases': sql('27summary_cases').replace('FROM ef_joint j','FROM ef_followup_joint j')
                        .replace('ORDER BY j.year DESC',"""WHERE EXISTS (
 SELECT 1 FROM ef_joint old WHERE old.w=j.w AND old.k=j.k AND old.ts=j.ts AND old.result='held_profile')
ORDER BY j.year DESC"""),
        '35audit': """SELECT COUNT(*) AS positions, COUNTIF(o.result='held_profile') AS rechecked,
 COUNTIF(o.result!='held_profile' AND (n.result!=o.result OR IFNULL(n.best.target,'')!=IFNULL(o.best.target,''))) AS other_changes,
 COUNTIF(o.result='held_profile' AND n.result='newly_established') AS cleared
 FROM ef_joint o JOIN ef_followup_joint n USING(w,k,ts)""",
        '36block_evidence': """WITH paired AS (
 SELECT j.w,j.k,j.ts,j.control_ref AS source,j.best.target AS target
 FROM ef_followup_joint j JOIN ef_joint o USING(w,k,ts) WHERE o.result='held_profile'
), overlap AS (
 SELECT p.w,p.k,p.ts,ARRAY_AGG(STRUCT(a.w AS incoming_work,a.k AS incoming_offset,a.ts AS incoming_version,
 b.w AS target_work,b.k AS target_offset,b.ts AS target_version,a.paper)
 ORDER BY a.w,a.k,b.w,b.k LIMIT 20) AS overlaps
 FROM paired p JOIN ef_positions a ON a.ref=p.source
 JOIN ef_positions b ON b.ref=p.target AND (a.w=b.w OR a.paper=b.paper)
 GROUP BY p.w,p.k,p.ts
)
SELECT TO_JSON_STRING(STRUCT(p.w,p.k,p.ts,p.source,p.target,a.account AS source_account,b.account AS target_account,
 a.n AS source_bylines,b.n AS target_bylines,a.works AS source_distinct_works,b.works AS target_distinct_works,
 o.overlaps)) AS payload
FROM paired p JOIN ef_history a ON a.ref=p.source JOIN ef_history b ON b.ref=p.target
LEFT JOIN overlap o USING(w,k,ts)""",

    }
    for name,query in stages.items():
        path = write_sql(ROOT/'sql',name,query)
        if not (ROOT/'results'/f'{name}.json').exists():
            run(ROOT,prior,path,extra_reads=pins,analysis_limit=RUN_CAP-RESERVE,cumulative_limit=150,
                storage_reserve=RESERVE)
        else:
            check(any(x['purpose']==name and x['status']=='done' and x['sha256']==digest(path) for x in ledger(ROOT)),
                  'Follow-up result lacks a matching receipt')
    audit = {k:int(v) for k,v in read(ROOT/'results/35audit.json')[0].items()}
    check(audit['positions']==1000 and audit['rechecked']==3,'Unexpected follow-up frame')
    after = metadata(pins)
    check(after==before,'Pinned input changed')
    save(ROOT/'inputs-after.json',after)
    storage_receipt(ROOT)
    billed = sum(int(x['billed'] or 0) for x in ledger(ROOT))
    temporary = read(ROOT/'temporary-storage.json')['estimated_usd_through_expiry']
    amount = billed*RATE/TIB+temporary
    check(amount<=RUN_CAP,'Follow-up budget exceeded')
    save(ROOT/'cost-summary.json',dict(billed_bytes=billed,bigquery_analysis_usd=billed*RATE/TIB,
         temporary_storage_usd=temporary,incremental_estimated_usd=amount,prior_estimated_usd=prior,
         cumulative_estimated_usd=prior+amount,remaining_usd=150-prior-amount,public_metadata_fee_usd=0,ai_calls=0))


if __name__ == '__main__':
    main()
