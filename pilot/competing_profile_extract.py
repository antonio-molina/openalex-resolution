"""Extract a bounded set of exact-key profile histories for merge validation."""
import argparse
from collections import Counter
import json
import os

from .competing_profile_evidence import REJECTED, ROOT, inputs
from .extract import PROJECT, RATE, TIB, check
from .full_export import temporary_table
from .institution_extract import WORK
from .publish_2026 import digest, query, read
from .publish_missing_orcid import DEST
from .publish_profiles import entries
from .publish_replay import write_sql
from .scope_reconciliation import save
from .seed_affiliation import ROOT as REVIEW
from .seed_affiliation_review_examples import BASE, affiliations_sql, snapshot, work_key

CONTROL_DOIS = ('10.3748/wjg.v28.i3.365','10.1002/advs.77677')
MAX_CASES = 8


def selection():
    screen = [row for row in read(ROOT/'truth-screen.json') if row['all_profiles_verified']]
    check(0<len(screen)<=MAX_CASES,'Unexpected independently witnessed case count')
    ids = {x['case_id'] for x in screen}
    panel = [x for x in inputs() if x['case']['case_id'] in ids]
    check({x['case']['case_id'] for x in panel}==ids,'Independent screen differs from the frozen sample')
    return panel


def membership_sql(panel,temporary,*,include_controls=True):
    candidate, incoming = [], []
    for item in panel:
        case=item['case']
        case_id=case['case_id']
        check(case_id.replace(':','').isdigit(),'Unexpected frozen case key')
        incoming.append(f"STRUCT('{case_id}' AS case_id,{work_key(case['work_id'],case['source_updated_at'],case['author_offset'])})")
        for group in item['profiles']:
            profile=group['profile']['profile_ref']
            check(len(profile)==64 and all(c in '0123456789ABCDEFabcdef' for c in profile),'Malformed current profile reference')
            candidate.append(f"STRUCT('{case_id}' AS case_id,'{profile}' AS profile_ref)")
    doi_list=','.join(f"'{doi}'" for doi in CONTROL_DOIS)
    control_query = rf"""
 UNION ALL
 SELECT 'same_name_collision','control',a.work_id,a.source_updated_at,a.author_offset,a.profile_ref,a.profile_state,a.reason_code
 FROM `{temporary['work_scope']}` s JOIN `{temporary['raw_core']}` r USING(w)
 JOIN `{BASE}.authorship_assignments` a ON a.work_id=CONCAT('https://openalex.org/W',CAST(s.w AS STRING))
   AND a.source_updated_at=s.ts
 WHERE REGEXP_REPLACE(LOWER(s.doi),r'^https?://(dx\.)?doi\.org/','') IN ({doi_list})
   AND TRIM(REGEXP_REPLACE(NORMALIZE_AND_CASEFOLD(r.authors[OFFSET(a.author_offset)].name,NFKC),
                           r'\s+',' '))='jing zhang'
""" if include_controls else ''
    return rf"""WITH candidates AS (SELECT * FROM UNNEST([{','.join(candidate)}])),
incoming AS (SELECT * FROM UNNEST([{','.join(incoming)}])),
selected AS (
 SELECT c.case_id,'member' AS role,a.work_id,a.source_updated_at,a.author_offset,a.profile_ref,a.profile_state,a.reason_code
 FROM candidates c JOIN `{BASE}.authorship_assignments` a USING(profile_ref)
 UNION ALL
 SELECT i.case_id,'incoming',a.work_id,a.source_updated_at,a.author_offset,a.profile_ref,a.profile_state,a.reason_code
 FROM incoming i JOIN `{BASE}.authorship_assignments` a USING(work_id,source_updated_at,author_offset)
 {control_query}
)
SELECT a.case_id,a.role,a.work_id,
       FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ',a.source_updated_at,'UTC') AS source_updated_at,
       a.author_offset,a.profile_ref,a.profile_state,a.reason_code,s.doi,s.y AS publication_year,s.sensitive,
       r.authors[OFFSET(a.author_offset)].name AS raw_name,r.authors[OFFSET(a.author_offset)].account AS raw_orcid,
       ARRAY(SELECT COALESCE(x.name,'') FROM UNNEST(r.authors) x WITH OFFSET k ORDER BY k) AS full_raw_names
FROM selected a JOIN `{temporary['work_scope']}` s
 ON a.work_id=CONCAT('https://openalex.org/W',CAST(s.w AS STRING)) AND a.source_updated_at=s.ts
JOIN `{temporary['raw_core']}` r USING(w)
ORDER BY case_id,role,profile_ref,work_id,author_offset
"""


def metadata_sql(members,fields):
    keys = sorted({(m['work_id'],m['source_updated_at']) for m in members})
    literals = []
    for work,ts in keys:
        literals.append('STRUCT('+work_key(work,ts,0)+')')
    return f"""WITH selected AS (SELECT * FROM UNNEST([{','.join(literals)}]))
SELECT s.work_id,FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ',s.source_updated_at,'UTC') AS source_updated_at,
       {fields}
FROM selected s JOIN `{WORK}` w ON w.id=s.work_id AND w.updated_date=s.source_updated_at
ORDER BY s.work_id,s.source_updated_at
"""


def history_sql(members,temporary):
    keys = sorted({int(m['work_id'].rsplit('W',1)[-1]) for m in members})
    return f"""SELECT CONCAT('https://openalex.org/W',CAST(h.w AS STRING)) AS work_id,
       h.sensitive AS historical_sensitive,g.w IS NOT NULL AS version_guard
FROM `{temporary['historical_byline']}` h
LEFT JOIN `{temporary['historical_guards']}` g USING(w)
WHERE h.w IN ({','.join(map(str,keys))})
ORDER BY work_id
"""


def variant_selection():
    label=read(ROOT/'variant-independent-source.json')
    case=next(x for x in read(REJECTED/'selection.json') if x['case_id']==label['case_id'])
    profiles={x['profile_ref']:x for x in read(REJECTED/'profiles.json')}
    return [dict(case=case,profiles=[dict(profile=profiles[x['profile_ref']],candidate=x) for x in case['candidates']],
                 account=label['account'])]


def extract(root,panel,prior,*,include_controls=True):
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    (root/'results').mkdir(exist_ok=True)
    (root/'publication-ledger.jsonl').touch(exist_ok=True)
    save(root/'selected-cases.json',panel)
    before = snapshot()
    save(root/'inputs-before.json',before)
    temporary = read(REVIEW/'temporary-inputs.json')
    save(root/'temporary-inputs.json',temporary)
    history = {name:temporary_table(read(REVIEW/'results'/f'{stage}.json')['job']).replace(':','.',1)
               for name,stage in (('historical_byline','21history_byline_temp'),('historical_guards','21version_guards_temp'))}
    save(root/'historical-inputs.json',history)
    old = entries(root)

    def report_query(stage,sql):
        path = write_sql(root,stage,sql)
        result = root/'results'/f'{stage}.json'
        if result.exists():
            check(any(x['event']=='query_actual' and x['stage']==stage and not x.get('error') for x in old)
                  and any(x['event']=='query_plan' and x['stage']==stage and x['query_hash']==digest(path)
                          for x in old),'Saved extraction query differs from its receipt')
            return read(result)
        return query(root,stage,path,destination=DEST,prior=prior,extra_reads=(*temporary.values(),*history.values()))

    members=report_query('membership',membership_sql(panel,temporary,include_controls=include_controls))
    expected={(x['case']['case_id'],p['profile']['profile_ref']):int(p['profile']['authorships'])
              for x in panel for p in x['profiles']}
    counts=Counter((x['case_id'],x['profile_ref']) for x in members if x['role']=='member')
    check(counts==expected and sum(x['role']=='incoming' for x in members)==len(panel),
          'The validation extraction did not retrieve full profile memberships')
    topics=report_query('specific_topics',metadata_sql(members,
      'w.primary_topic.id AS topic,w.primary_topic.display_name AS topic_name,w.primary_topic.subfield.id AS subfield'))
    papers=report_query('paper_headers',metadata_sql(members,'w.display_name AS title,w.publication_date'))
    affiliations=report_query('raw_affiliations',affiliations_sql(members))
    report_query('historical_checks',history_sql(members,history))
    def key(row):
        return row['work_id'],row['source_updated_at'],int(row['author_offset'])
    expected_works={(x['work_id'],x['source_updated_at']) for x in members}
    check({key(x) for x in affiliations}=={key(x) for x in members}
          and all({(x['work_id'],x['source_updated_at']) for x in rows}==expected_works for rows in (topics,papers)),
          'Review feature keys differ from pinned bylines')
    check(snapshot()==before,'Review inputs changed during pilot')
    save(root/'inputs-after.json',before)
    billed=sum(e['billed_bytes'] for e in entries(root) if e['event']=='query_actual')
    cost=billed*RATE/TIB
    save(root/'cost-summary.json',dict(billed_bytes=billed,analysis_usd=cost,cumulative_estimated_usd=prior+cost,
                                      remaining_usd=300-prior-cost,vertex_ai_calls=0,publisher_requests=0))
    print(json.dumps(dict(profile_groups=len(panel),membership_positions=counts.total(),
                          control_positions=sum(x['role']=='control' for x in members),analysis_usd=cost),indent=2))


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--variant',action='store_true')
    args=parser.parse_args()
    if args.variant:
        extract(ROOT/'name-variant',variant_selection(),read(ROOT/'cost-summary.json')['cumulative_estimated_usd'],
                include_controls=False)
    else:
        extract(ROOT,selection(),read(REVIEW/'100-rejected/cost-summary.json')['cumulative_estimated_usd'])
