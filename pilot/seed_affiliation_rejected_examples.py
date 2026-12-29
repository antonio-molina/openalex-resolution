"""Enrich 100 declined candidate attachments from an audited seed-affiliation pass."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re

from .extract import PROJECT, RATE, REGION, TIB, check
from .full_export import temporary_table
from .institution_extract import WORK
from .publish_2026 import digest, query, read, show
from .publish_missing_orcid import DEST
from .publish_profiles import entries
from .publish_replay import write_sql
from .scope_reconciliation import save
from .seed_affiliation import ROOT as REVIEW
from .seed_affiliation_review_examples import BASE, affiliations_sql, snapshot, work_key

TEMP_STAGES = {'hits':'46hits_temp','guards':'48duplicate_guards_temp','accepted':'49delta_temp'}
SQL = Path(__file__).with_name('seed_affiliation_rejected_sample.sql')


def show_temp(run):
    sizes = read(run/'results/temp_sizes.json')
    result = {}
    for kind,stage in TEMP_STAGES.items():
        ref = temporary_table(read(run/'results'/f'{stage}.json')['job'])
        obj = show(ref)
        check(obj['location']==REGION and all(obj.get(k)==v for k,v in sizes[stage].items()),
              f'Audited proposal evidence changed: {stage}')
        result[kind] = ref.replace(':','.',1)
    first_pass = run/'temporary-inputs.json'
    result['raw_core'] = (read(first_pass)['raw_core'] if first_pass.exists() else
        temporary_table(read(run/'results/13raw_core_temp.json')['job']).replace(':','.',1))
    return result


def metadata_sql(cases):
    requested = []
    incoming = []
    for case in cases:
        tag = case['case_id']
        check(re.fullmatch(r'[0-9]+:[0-9]+',tag) is not None,'Unexpected review case key')
        incoming_key = work_key(case['work_id'],case['source_updated_at'],case['author_offset'])
        incoming.append(f"STRUCT('{tag}' AS case_id,{incoming_key})")
        for candidate in case['candidates']:
            p = candidate['profile_ref']
            check(re.fullmatch(r'[A-Fa-f0-9]{64}',p) is not None,'Unexpected candidate profile reference')
            peer = work_key(candidate['peer_work_id'],candidate['peer_source_updated_at'],candidate['peer_author_offset'])
            requested.append(f"STRUCT('{tag}' AS case_id,'{p}' AS profile_ref,STRUCT({peer}) AS peer)")
    return (
        'WITH requested AS (SELECT * FROM UNNEST([\n'+',\n'.join(requested)+'\n])),'+
        '\nincoming AS (SELECT * FROM UNNEST([\n'+',\n'.join(incoming)+'\n]))\n'
    )


def profiles_sql(requested):
    return requested + f"""
SELECT g.profile_ref,g.canonical_name,g.orcid,g.works,g.authorships,g.first_year,g.last_year,g.aliases_json
FROM (SELECT DISTINCT profile_ref FROM requested) r JOIN `{BASE}.group_profiles` g USING(profile_ref)
ORDER BY profile_ref
"""


def papers_sql(requested):
    return requested.rstrip()+f""", recent_keys AS (
 SELECT a.profile_ref,a.work_id,a.source_updated_at,a.author_offset
 FROM (SELECT DISTINCT profile_ref FROM requested) r JOIN `{BASE}.authorship_assignments` a USING(profile_ref)
 WHERE a.profile_state='grouped'
), keys AS (
 SELECT '' AS case_id,profile_ref,'recent' AS role,work_id,source_updated_at,author_offset FROM recent_keys
 UNION ALL
 SELECT case_id,profile_ref,'supporting',peer.* FROM requested
 UNION ALL
 SELECT case_id,'' AS profile_ref,'incoming',work_id,source_updated_at,author_offset FROM incoming
)
SELECT k.case_id,k.profile_ref,k.role,k.work_id,
       FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ',k.source_updated_at,'UTC') AS source_updated_at,
       k.author_offset,w.display_name AS title,w.doi,w.publication_date,w.primary_location.source.display_name AS venue
FROM keys k JOIN `{WORK}` w ON w.id=k.work_id AND w.updated_date=k.source_updated_at
QUALIFY ROW_NUMBER() OVER (PARTITION BY k.case_id,k.profile_ref,k.role ORDER BY
   w.publication_date DESC,k.work_id,k.author_offset)<=IF(k.role='recent',5,1)
ORDER BY k.role,k.case_id,k.profile_ref,w.publication_date DESC,k.work_id,k.author_offset
"""


def extract(run, prior=None, *, destination=DEST, snapshot_fn=snapshot):
    root = run/'100-rejected'
    (root/'results').mkdir(mode=0o700,parents=True,exist_ok=True)
    (root/'publication-ledger.jsonl').touch(exist_ok=True)
    summary = read(run/'summary.json')
    if prior is None:
        accepted_cost = run/'100-examples/cost-summary.json'
        run_cost = run/'cost-summary.json'
        prior = (read(accepted_cost) if accepted_cost.exists() else
                 read(run_cost) if run_cost.exists() else summary)['cumulative_estimated_usd']
    check(summary['baseline_release']==destination,'Unexpected tested baseline')
    expected_counts = dict(competing_profiles=min(70,summary['funnel']['targets_with_competing_profiles']),
                           work_or_doi_guard=min(30,summary['funnel']['targets_blocked_by_duplicate_work_or_doi']))
    if not any(expected_counts.values()):
        for stage in ('selection','profiles','papers','affiliations'):
            save(root/'results'/f'{stage}.json',[])
        save(root/'cost-summary.json',dict(billed_bytes=0,analysis_usd=0,cumulative_estimated_usd=prior,
                                          remaining_usd=300-prior,vertex_ai_calls=0,publisher_requests=0))
        return dict(cases=0,candidate_profiles=0,papers=0,estimated_usd=0)
    before = snapshot_fn(run)
    save(root/'inputs-before.json',before)
    old = entries(root)
    sample_result = root/'results/selection.json'
    if sample_result.exists():
        refs = read(root/'temporary-inputs.json')
    else:
        refs = show_temp(run)
        save(root/'temporary-inputs.json',refs)

    def report_query(stage,statement):
        statement=statement.replace(BASE,f'{PROJECT}.{destination}')
        path = write_sql(root,stage,statement)
        result = root/'results'/f'{stage}.json'
        if result.exists():
            check(any(x['event']=='query_actual' and x['stage']==stage and not x.get('error') for x in old)
                  and any(x['event']=='query_plan' and x['stage']==stage and x['query_hash']==digest(path)
                          for x in old),'Saved review query differs from its receipt')
            return read(result)
        return query(root,stage,path,destination=destination,prior=prior,extra_reads=tuple(refs.values()))

    sql = SQL.read_text()
    for name,value in refs.items():
        sql = sql.replace(f'__{name.upper()}__',value)
    cases = report_query('selection',sql)
    counts = Counter(r['reason_code'] for r in cases)
    check(len(cases)==len({r['case_id'] for r in cases})==sum(expected_counts.values())
          and all(counts[reason]==n for reason,n in expected_counts.items()),
          'Unexpected rejected review sample composition')
    check(all(0<len(r['candidates'])<=3 and len(r['candidates'])<=int(r['candidate_count'])
              for r in cases),'A review example lacks its recorded candidate evidence')
    requested = metadata_sql(cases)
    profiles = report_query('profiles',profiles_sql(requested))
    expected = {p['profile_ref'] for case in cases for p in case['candidates']}
    check({r['profile_ref'] for r in profiles}==expected and len(profiles)==len(expected),
          'Candidate profile metadata differs from the review sample')
    papers = report_query('papers',papers_sql(requested))
    target_keys = {r['case_id'] for r in cases}
    pair_keys = {(case['case_id'],p['profile_ref']) for case in cases for p in case['candidates']}
    check({r['case_id'] for r in papers if r['role']=='incoming'}==target_keys
          and {(r['case_id'],r['profile_ref']) for r in papers if r['role']=='supporting'}==pair_keys
          and {r['profile_ref'] for r in papers if r['role']=='recent'}==expected,'Some paper details are missing')
    affiliations = report_query('affiliations',affiliations_sql(papers))
    key = lambda p: (p['work_id'],p['source_updated_at'],int(p['author_offset']))
    check(len(affiliations)==len({key(r) for r in affiliations})
          and {key(r) for r in affiliations}=={key(r) for r in papers},'Affiliation keys differ from exact byline positions')
    check(snapshot_fn(run)==before,'Review inputs changed during lookup')
    save(root/'inputs-after.json',before)
    billed = sum(e['billed_bytes'] for e in entries(root) if e['event']=='query_actual')
    cost = billed*RATE/TIB
    save(root/'cost-summary.json',dict(billed_bytes=billed,analysis_usd=cost,cumulative_estimated_usd=prior+cost,
                                      remaining_usd=300-prior-cost,vertex_ai_calls=0,publisher_requests=0))
    return dict(cases=len(cases),candidate_profiles=len(profiles),papers=len(papers),estimated_usd=cost)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',type=Path,default=REVIEW)
    args = parser.parse_args()
    os.umask(0o077)
    print(json.dumps(extract(args.run),indent=2))


if __name__=='__main__':
    main()
