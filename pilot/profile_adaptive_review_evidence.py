"""Enrich both local review reports with exact raw bylines and candidate history."""
from pathlib import Path
import json
import os

from .extract import check
from .institution_extract import WORK
from .profile_adaptive import ROOT, execute
from .profile_adaptive_reports import render
from .publish_2026 import read


def literal(value):
    return json.dumps(value,ensure_ascii=True)


def distinct_keys(rows):
    keys=set()
    for c in rows:
        b=c['best']
        keys.add((b['aw'],b['ak'],b['ats']))
        keys.add((b['bw'],b['bk'],b['bts']))
    return keys


def main():
    os.umask(0o077)
    pins=read(ROOT/'inputs-before.json')
    rounds=[]
    for n in range(1,11):
        number=f'{n:02d}'
        receipt_path=ROOT/f'round-{number}.json'
        if not receipt_path.exists():
            break
        cases=read(ROOT/'results'/f'{19+n:02d}_i_review.json')
        rounds.append((number,read(receipt_path),cases,[json.loads(c['payload']) for c in cases]))
    check(rounds,'No audited rounds to review')
    targets=sorted({(int(number),c['b']) for number,_,_,cases in rounds for c in cases})
    values=','.join(f'STRUCT({n} AS round_id,{literal(ref)} AS ref)' for n,ref in targets)
    execute('92report_targets_temp',f'CREATE TEMP TABLE ar_review_targets AS\nSELECT * FROM UNNEST([{values}])',pins)
    mapped=' UNION ALL '.join(
        f'SELECT t.round_id,t.ref,m.source FROM ar_review_targets t JOIN ar_m{n-1:02d} m ON t.ref=m.target WHERE t.round_id={n}'
        for n in range(1,len(rounds)+1))
    works=next(ref for ref in pins if ref.endswith('_lm_works'))
    history=f"""CREATE TEMP TABLE ar_review_history AS
WITH refs AS (
 SELECT round_id,ref,ref AS source FROM ar_review_targets UNION ALL {mapped}
)
SELECT t.round_id,t.ref,b.w,b.k,b.ts
FROM refs t JOIN ar_base b ON b.ref=t.source JOIN `{works}` work_context USING(w,ts)
QUALIFY ROW_NUMBER() OVER(PARTITION BY t.round_id,t.ref ORDER BY work_context.published DESC,b.w DESC,b.k)<=5"""
    execute('93report_history_temp',history,pins)
    keys=sorted(set().union(*(distinct_keys(cases) for _,_,_,cases in rounds)))
    rows=','.join(f'STRUCT({w} AS w,{k} AS k,TIMESTAMP({literal(ts)}) AS ts)' for w,k,ts in keys)
    execute('94report_exact_temp',f'''CREATE TEMP TABLE ar_review_exact AS
SELECT DISTINCT * FROM (SELECT * FROM UNNEST([{rows}]) UNION ALL SELECT w,k,ts FROM ar_review_history)''',pins)
    raw_link=f"FROM ar_review_exact p JOIN `{WORK}` r ON r.id=CONCAT('https://openalex.org/W',p.w) AND r.updated_date=p.ts"
    execute('95report_titles_temp',f'''CREATE TEMP TABLE ar_review_titles AS
SELECT p.w,p.k,p.ts,r.title,r.doi,r.publication_date AS published
{raw_link}''',pins)
    execute('95a_report_names_temp',f'''CREATE TEMP TABLE ar_review_names AS
SELECT p.w,p.k,p.ts,
 r.authorships.list[SAFE_OFFSET(p.k)].element.raw_author_name AS raw_name,
 r.authorships.list[SAFE_OFFSET(p.k)].element.raw_orcid AS raw_orcid
{raw_link}''',pins)
    execute('96report_affiliations_temp',f'''CREATE TEMP TABLE ar_review_affiliations AS
SELECT p.w,p.k,p.ts,
 ARRAY(SELECT REGEXP_REPLACE(x.element,r'[\\w.+-]+@[\\w.-]+','[email redacted]')
 FROM UNNEST(r.authorships.list[SAFE_OFFSET(p.k)].element.raw_affiliation_strings.list) x WHERE x.element IS NOT NULL) AS affiliations
{raw_link}''',pins)
    evidence=execute('97report_details','''SELECT TO_JSON_STRING((SELECT AS STRUCT h.*,n.raw_name,n.raw_orcid,a.affiliations)) AS payload
FROM ar_review_titles h JOIN ar_review_names n USING(w,k,ts)
JOIN ar_review_affiliations a USING(w,k,ts)''',pins)
    history=execute('98report_histories','SELECT TO_JSON_STRING(h) AS payload FROM ar_review_history h',pins)
    lookup={}
    for item in evidence:
        d=json.loads(item['payload'])
        lookup[d['w'],d['k'],d['ts']]=d
    recent={}
    for item in history:
        d=json.loads(item['payload'])
        key=d['w'],d['k'],d['ts']
        if key in lookup:
            recent.setdefault((d['round_id'],d['ref']),[]).append(lookup[key])
    for number,receipt,cases,_ in rounds:
        render(ROOT,number,receipt,cases,evidence=lookup,histories=recent)
    return len(lookup)


if __name__=='__main__':
    main()
