"""Extract alternate topic assignments and exact byline history for the frozen pilot."""
import json
import os
from pathlib import Path

from .competing_profile_evidence import ROOT as PILOT
from .competing_profile_merge import validation_panel
from .extract import PROJECT, RATE, TIB, check
from .full_export import temporary_table
from .institution_extract import WORK
from .publish_2026 import digest, query, read, show
from .publish_missing_orcid import DEST
from .publish_profiles import entries
from .publish_replay import write_sql
from .scope_reconciliation import save
from .seed_affiliation import ROOT as SEED_REVIEW
from .seed_affiliation_review_examples import snapshot, work_key

ROOT = Path('reports/competing-profile-broader-topics-01')


def selected_sql(groups):
    keys = sorted({(x['work_id'],x['source_updated_at']) for rows in groups.values() for x in rows})
    return 'WITH selected AS (SELECT * FROM UNNEST([\n'+',\n'.join(
        'STRUCT('+work_key(w,ts,0)+')' for w,ts in keys)+'\n]))\n'


def topics_sql(groups):
    return selected_sql(groups)+f"""
SELECT s.work_id,FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ',s.source_updated_at,'UTC') AS source_updated_at,
       ARRAY(SELECT AS STRUCT item.element.id AS id,item.element.score AS score,rank
             FROM UNNEST(r.topics.list) item WITH OFFSET rank ORDER BY rank LIMIT 3) AS alternate_topics
FROM selected s JOIN `{WORK}` r ON r.id=s.work_id AND r.updated_date=s.source_updated_at
ORDER BY s.work_id,s.source_updated_at
"""


def fields_sql(groups):
    return selected_sql(groups)+f"""
SELECT s.work_id,FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ',s.source_updated_at,'UTC') AS source_updated_at,
       r.primary_topic.field.id AS primary_field,r.primary_topic.field.display_name AS primary_field_name
FROM selected s JOIN `{WORK}` r ON r.id=s.work_id AND r.updated_date=s.source_updated_at
ORDER BY s.work_id,s.source_updated_at
"""


def history_sql(ids):
    literals=','.join(f"'https://openalex.org/W{n}'" for n in ids)
    return f"""
SELECT r.id AS work_id,FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ',r.updated_date,'UTC') AS source_updated_at,
       r.doi,r.publication_date,r.type,r.is_retracted,
       ARRAY(SELECT AS STRUCT a.element.raw_author_name AS name,a.element.raw_orcid AS account
             FROM UNNEST(r.authorships.list) a WITH OFFSET k ORDER BY k) AS byline
FROM `{WORK}` r WHERE r.id IN ({literals}) ORDER BY work_id,source_updated_at
""".strip()+'\n'


def affiliations_sql(ids,ref):
    literals=','.join(map(str,ids))
    return f"""
SELECT p.w,FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ',p.ts,'UTC') AS source_updated_at,
       ARRAY(SELECT AS STRUCT ARRAY(SELECT AS STRUCT a.ordinal,
                    REGEXP_REPLACE(a.raw,r'[\\w.+-]+@[\\w.-]+','[email redacted]') AS raw
                  FROM UNNEST(b.affiliations) a ORDER BY a.ordinal) AS affiliations
             FROM UNNEST(p.authors) b WITH OFFSET k ORDER BY k) AS authors
FROM `{ref}` p WHERE p.w IN ({literals}) ORDER BY w,source_updated_at
""".strip()+'\n'


def main():
    os.umask(0o077)
    (ROOT/'results').mkdir(mode=0o700,parents=True,exist_ok=True)
    (ROOT/'publication-ledger.jsonl').touch(exist_ok=True)
    prior=read(PILOT/'name-variant/cost-summary.json')['cumulative_estimated_usd']
    _,groups=validation_panel()
    flagged=sorted({int(x['work_id'].rsplit('/W',1)[-1]) for rows in groups.values() for x in rows
                    if x.get('version_guard')=='true' or x.get('version_guard') is True})
    check(len(flagged)==3,'Historical review scope differs from the frozen pilot')
    before=snapshot()
    save(ROOT/'inputs-before.json',before)
    aff_ref=temporary_table(read(SEED_REVIEW/'results/20raw_aff_temp.json')['job'])
    save(ROOT/'historical-affiliation-source.json',dict(table=aff_ref,rows=show(aff_ref)['numRows']))
    ref=aff_ref.replace(':','.',1)
    old=entries(ROOT)

    def report_query(stage,sql):
        path=write_sql(ROOT,stage,sql)
        result=ROOT/'results'/f'{stage}.json'
        if result.exists():
            check(any(x['event']=='query_actual' and x['stage']==stage and not x.get('error') for x in old)
                  and any(x['event']=='query_plan' and x['stage']==stage and x['query_hash']==digest(path)
                          for x in old),'Saved topic evidence differs from its receipt')
            return read(result)
        return query(ROOT,stage,path,destination=DEST,prior=prior,extra_reads=(ref,))

    topics=report_query('ranked_topic_ids',topics_sql(groups))
    fields=report_query('primary_fields',fields_sql(groups))
    versions=report_query('historical_bylines',history_sql(flagged))
    aff=report_query('historical_affiliations',affiliations_sql(flagged,ref))
    expected={(x['work_id'],x['source_updated_at']) for rows in groups.values() for x in rows}
    check(all({(t['work_id'],t['source_updated_at']) for t in rows}==expected for rows in (topics,fields)),
          'Topic evidence key mismatch')
    check({(v['work_id'],v['source_updated_at']) for v in versions}==
          {(f"https://openalex.org/W{a['w']}",a['source_updated_at']) for a in aff},
          'Historical affiliation evidence does not cover every raw version')
    check(snapshot()==before,'Previously validated release changed during evidence lookup')
    save(ROOT/'inputs-after.json',before)
    billed=sum(e['billed_bytes'] for e in entries(ROOT) if e['event']=='query_actual')
    cost=billed*RATE/TIB
    save(ROOT/'cost-summary.json',dict(billed_bytes=billed,analysis_usd=cost,cumulative_estimated_usd=prior+cost,
                                     remaining_usd=300-prior-cost,vertex_ai_calls=0,publisher_requests=0))
    print(json.dumps(dict(topic_works=len(topics),historical_works=len(flagged),raw_versions=len(versions),cost_usd=cost),
                     indent=2))


if __name__=='__main__':
    main()
