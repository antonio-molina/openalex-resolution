"""Measure whether the exact raw record can recover names omitted from matching."""
from pathlib import Path
import os

from .extract import HEADER, RATE, TIB, REGION, check, run
from .institution_extract import WORK
from .profile_broader_scale import ROOT as REVIEW
from .profile_equilibrium import ledger, ref_of
from .publish_2026 import digest, read, show
from .publish_broader_prepare import PREP, ROOT as PUBLICATION
from .publish_replay import write_sql
from .scope_reconciliation import save

ROOT=PUBLICATION/'next-study'

QUERIES={
'10start':'SELECT 1 AS session_ready',
'12panel_temp':"""
CREATE TEMP TABLE ns_panel AS
WITH focal AS (
 SELECT p.w,p.k,p.ts,p.profile_ref,p.block,h.year,
 CASE WHEN s.account THEN 'effective_orcid'
  WHEN s.affiliation OR s.collaborator THEN 'affiliation_or_coauthor' ELSE 'no_account_or_context' END AS context,
 CASE WHEN NULLIF(TRIM(p.block),'') IS NULL THEN 'missing_block' ELSE 'abbreviated_block' END AS name_class
 FROM `__FINAL__` p JOIN `__STUDY__` s USING(profile_ref)
 JOIN `__WORKS__` h USING(w,ts)
 WHERE NOT s.two_name_tokens
 QUALIFY ROW_NUMBER() OVER(PARTITION BY p.profile_ref ORDER BY p.w,p.k)=1
), era_groups AS (
 SELECT *, CASE WHEN year<=2019 THEN '2014-2019' WHEN year<=2023 THEN '2020-2023' ELSE '2024-2026' END AS era
 FROM focal
)
SELECT *,COUNT(*) OVER(PARTITION BY context,name_class,era) AS frame_profiles
FROM era_groups
QUALIFY ROW_NUMBER() OVER(PARTITION BY context,name_class,era ORDER BY
 FARM_FINGERPRINT(CONCAT('round10-name-audit:',profile_ref)),profile_ref)<=60
""",
'13_raw_names_temp':"""
CREATE TEMP TABLE ns_raw_names AS
SELECT p.w,p.k,p.ts,p.profile_ref,p.context,p.name_class,p.era,p.frame_profiles,
 r.authorships.list[SAFE_OFFSET(p.k)].element.raw_author_name AS raw_name,
 r.authorships.list[SAFE_OFFSET(p.k)].element.author.display_name AS embedded_name,
 r.authorships.list[SAFE_OFFSET(p.k)].element.author.id AS embedded_id
FROM ns_panel p LEFT JOIN `__RAW__` r ON r.id=CONCAT('https://openalex.org/W',p.w) AND r.updated_date=p.ts
""",
'14_study':r"""
WITH names AS (
 SELECT *,ARRAY_LENGTH(REGEXP_EXTRACT_ALL(NULLIF(TRIM(raw_name),''),r'[\p{L}]{2,}'))>=2 AS raw_full,
 ARRAY_LENGTH(REGEXP_EXTRACT_ALL(NULLIF(TRIM(embedded_name),''),r'[\p{L}]{2,}'))>=2 AS embedded_full
 FROM ns_raw_names
)
SELECT context,name_class,era,ANY_VALUE(frame_profiles) AS population,COUNT(*) AS sample_size,
 COUNTIF(raw_full) AS full_raw_names,COUNTIF(embedded_full AND NOT IFNULL(raw_full,FALSE)) AS embedded_name_only,
 COUNTIF(NOT IFNULL(raw_full,FALSE) AND NOT IFNULL(embedded_full,FALSE)) AS neither_full,
 COUNTIF(raw_full AND embedded_full AND NORMALIZE_AND_CASEFOLD(TRIM(raw_name),NFKC)
       !=NORMALIZE_AND_CASEFOLD(TRIM(embedded_name),NFKC)) AS both_full_different,
 COUNTIF(NULLIF(TRIM(raw_name),'') IS NULL) AS raw_blank,
 COUNTIF(embedded_id IS NULL) AS missing_source_id
FROM names GROUP BY context,name_class,era ORDER BY context,name_class,era
""",
}


def main():
    os.umask(0o077)
    (ROOT/'sql').mkdir(parents=True,exist_ok=True)
    (ROOT/'results').mkdir(exist_ok=True)
    if not (ROOT/'cost-ledger.csv').exists():
        (ROOT/'cost-ledger.csv').write_text(HEADER+'\n')
    prep=read(PREP/'source-refs.json')
    refs={'final':prep['final10'],'study':ref_of(PREP,'28_study_profile_signals_temp'),'raw':WORK,
          'works':next(k for k in read(REVIEW/'inputs-before.json') if k.endswith('_lm_works'))}
    pins={}
    for ref in refs.values():
        obj=show(ref.replace('.',':',1))
        check(obj['location']==REGION,'Study input region changed')
        pins[ref]={k:obj[k] for k in ('etag','schema','numRows','expirationTime') if k in obj}
    save(ROOT/'inputs.json',pins)
    publication_plan=read(PUBLICATION/'budget-plan.json')
    prep_spend=sum(int(e['billed'] or 0) for e in ledger(PREP))*RATE/TIB
    prior=publication_plan['prior_estimated_usd']+prep_spend+publication_plan['publication_analysis_cap_usd']+publication_plan['first_month_storage_reserve_usd']
    check(prior+6<200,'Insufficient independent budget for the name study')
    for stage,sql in QUERIES.items():
        for key_name,v in refs.items():
            sql=sql.replace(f'__{key_name.upper()}__',v)
        path=write_sql(ROOT/'sql',stage,sql.strip())
        if not (ROOT/'results'/f'{stage}.json').exists():
            run(ROOT,prior,path,extra_reads=pins,analysis_limit=5,cumulative_limit=200,storage_reserve=1)
        else:
            check(any(x['purpose']==stage and x['status']=='done' and x['sha256']==digest(path) for x in ledger(ROOT)),
                  'The name study receipt changed')
    count=sum(int(x['billed'] or 0) for x in ledger(ROOT))
    save(ROOT/'cost-summary.json',dict(billed_bytes=count,estimated_analysis_usd=count*RATE/TIB,
         temporary_storage_estimated_usd=0.01,ai_calls=0))


if __name__=='__main__':
    main()
