"""Fresh, bounded comparison of the frozen competing-profile rules."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
import os

from .competing_profile_broader import FAMILIES, RULE, build_topic_support
from .competing_profile_evidence import REJECTED
from .competing_profile_extract import history_sql, membership_sql, metadata_sql
from .competing_profile_merge import (decide, enriched_members, guarded, key, pair_decision, same_name_occurrences,
                                      work_pointer)
from .competing_profile_reports import render
from .competing_topic_evidence import ROOT as DEVELOPMENT, history_sql as raw_history_sql, topics_sql
from .evidence import orcid, yes
from .extract import RATE, TIB, check
from .full_export import temporary_table
from .institution_extract import WORK
from .orcid_review import doi
from .publish_2026 import digest, query, read
from .publish_missing_orcid import DEST
from .publish_profiles import entries
from .publish_replay import write_sql
from .representative_history_truth import owner_works
from .scope_reconciliation import save
from .seed_affiliation import ROOT as SEED
from .seed_affiliation_rejected_examples import (SQL, metadata_sql as requests, profiles_sql,
                                               show_temp)
from .seed_affiliation_review_examples import BASE, affiliations_sql, snapshot

ROOT = Path('reports/competing-profile-broader-holdout-01')
PRIOR = read(DEVELOPMENT/'cost-summary.json')['cumulative_estimated_usd']


def selection_sql(refs):
    old = ','.join(f"'{c['case_id']}'" for c in read(REJECTED/'selection.json'))
    sql = SQL.read_text().replace(
        "WHERE d.w IS NULL AND (c.candidate_count>1 OR g.w IS NOT NULL)",
        f"WHERE d.w IS NULL AND c.candidate_count BETWEEN 2 AND 3\n"
        f"   AND FORMAT('%d:%d',c.w,c.k) NOT IN ({old})").replace(
        "SHA256(TO_JSON_STRING(STRUCT(c.w,c.ts,c.k)))",
        "SHA256(TO_JSON_STRING(STRUCT('broader_holdout_01',c.w,c.ts,c.k)))").replace(
        "<=IF(reason_code='competing_profiles',70,30)", "<=156")
    for name,value in refs.items():
        sql = sql.replace(f'__{name.upper()}__',value)
    return sql


def choose(cases, profiles):
    old_panel = read(DEVELOPMENT.parent/'competing-profile-validation-01/selected-cases.json')
    old_panel += read(DEVELOPMENT.parent/'competing-profile-validation-01/name-variant/selected-cases.json')
    refs_used = {p['profile']['profile_ref'] for case in old_panel for p in case['profiles']}
    accounts_used = {c['account'] for c in old_panel}
    profile_data = {p['profile_ref']:p for p in profiles}
    strata = Counter()
    panel = []
    total = 0
    for case in sorted(cases, key=lambda x: (int(x['publication_year']), x['case_id'])):
        refs = {p['profile_ref'] for p in case['candidates']}
        ps = [profile_data[p['profile_ref']] for p in case['candidates']]
        accounts = {a for p in ps if (a:=orcid(p['orcid']))}
        size = sum(int(p['authorships']) for p in ps) + 1
        limit = (12, 49, 12)[min(2, len(accounts))]
        if (len(refs)!=int(case['candidate_count']) or refs&refs_used or accounts&accounts_used
                or size>85 or total+size>1850 or strata[min(2,len(accounts))]>=limit):
            continue
        total += size
        strata[min(2,len(accounts))] += 1
        refs_used.update(refs)
        accounts_used.update(accounts)
        panel.append(dict(case=case,profiles=[dict(profile=p,candidate=c) for p,c in
                                              zip(ps,case['candidates'],strict=True)]))
    return panel


def compact_keys(statement, members, *, positions=False):
    """Keep the CLI argument below the OS limit without changing any exact keys."""
    keys=sorted({key(m) if positions else (*key(m)[:2],0) for m in members})
    for work,ts,offset in keys:
        check(work.startswith('https://openalex.org/W') and work[22:].isdigit()
              and datetime.strptime(ts,'%Y-%m-%dT%H:%M:%S.%fZ') and offset>=0,'Malformed work key')
    packed=','.join(f'{work[22:]}|{ts}|{offset}' for work,ts,offset in keys)
    split=f"""SELECT CONCAT('https://openalex.org/W',parts[OFFSET(0)]) AS work_id,
 TIMESTAMP(parts[OFFSET(1)]) AS source_updated_at,CAST(parts[OFFSET(2)] AS INT64) AS author_offset
 FROM (SELECT SPLIT(item,'|') AS parts FROM UNNEST(SPLIT('{packed}',',')) item)"""
    end=statement.index(']))')
    return statement[:statement.index('SELECT * FROM UNNEST([')]+split+')'+statement[end+3:]


def version_affiliations_sql(ids):
    keys=','.join(f"'https://openalex.org/W{n}'" for n in ids)
    return f"""SELECT id AS work_id,COUNT(DISTINCT TO_JSON_STRING(ARRAY(
 SELECT AS STRUCT p.element.raw_affiliation_strings.list AS strings
 FROM UNNEST(w.authorships.list) p WITH OFFSET k ORDER BY k)))>1 AS affiliation_history_changed
FROM `{WORK}` w WHERE id IN ({keys}) GROUP BY id ORDER BY id"""


def gather():
    before = snapshot()
    if (ROOT/'inputs-before.json').exists():
        check(read(ROOT/'inputs-before.json')==before,'Baseline changed after the first extraction')
    save(ROOT/'inputs-before.json',before)
    refs = show_temp(SEED)
    current = read(SEED/'temporary-inputs.json')
    history = {name:temporary_table(read(SEED/'results'/f'{stage}.json')['job']).replace(':','.',1)
               for name,stage in (('historical_byline','21history_byline_temp'),('historical_guards','21version_guards_temp'))}
    allowed=(*refs.values(),*current.values(),*history.values())
    old = entries(ROOT)

    def get(stage, statement):
        path = write_sql(ROOT,stage,statement)
        result = ROOT/'results'/f'{stage}.json'
        if result.exists():
            check(any(x['event']=='query_plan' and x['stage']==stage and x['query_hash']==digest(path) for x in old)
                  and any(x['event']=='query_actual' and x['stage']==stage and not x.get('error') for x in old),
                  'Saved extraction differs from the original job receipt')
            return read(result)
        return query(ROOT,stage,path,destination=DEST,prior=PRIOR,extra_reads=allowed)

    cases = get('selection',selection_sql(refs))
    profiles = get('profiles',profiles_sql(requests(cases)))
    panel = choose(cases,profiles)
    check(panel,'Frozen selection yielded no complete candidates')
    save(ROOT/'selected-cases.json',panel)
    members=get('membership',membership_sql(panel,current,include_controls=False))
    expected={(c['case']['case_id'],p['profile']['profile_ref']):int(p['profile']['authorships'])
              for c in panel for p in c['profiles']}
    counts=Counter((r['case_id'],r['profile_ref']) for r in members if r['role']=='member')
    check(counts==expected and sum(r['role']=='incoming' for r in members)==len(panel),
          'Panel has incomplete profile or incoming memberships')
    topic_groups={'sample':members}
    work_keys={(x['work_id'],x['source_updated_at']) for x in members}
    paper_keys={key(x) for x in members}
    for stage, sql in (
        ('specific_topics',metadata_sql(members,
          'w.primary_topic.id AS topic,w.primary_topic.display_name AS topic_name,w.primary_topic.subfield.id AS subfield')),
        ('paper_headers',metadata_sql(members,'w.display_name AS title,w.publication_date,w.primary_location.source.display_name AS venue')),
        ('ranked_topic_ids',topics_sql(topic_groups)),
    ):
        result=get(stage,compact_keys(sql,members))
        check(len(result)==len(work_keys) and {(x['work_id'],x['source_updated_at']) for x in result}==work_keys,
              f'Inexact work coverage in {stage}')
    result=get('raw_affiliations',compact_keys(affiliations_sql(members),members,positions=True))
    check(len(result)==len(paper_keys) and {key(x) for x in result}==paper_keys,'Incomplete affiliation evidence')
    status=get('historical_checks',history_sql(members,history))
    check({x['work_id'] for x in status} <= {w for w,_ in work_keys},'Historical evidence escaped selection')
    uncovered=sorted(int(w.rsplit('/W',1)[-1]) for w in {w for w,_ in work_keys}-{x['work_id'] for x in status})
    if uncovered:
        result=get('uncovered_history',raw_history_sql(uncovered))
        get('uncovered_history_affiliations',version_affiliations_sql(uncovered))
        check({x['work_id'] for x in result}=={f'https://openalex.org/W{n}' for n in uncovered},
              'Complete history is absent for some candidate works')
    check(snapshot()==before,'Baseline source changed')
    save(ROOT/'inputs-after.json',before)


def evaluate():
    support=build_topic_support(read(FAMILIES)['families'])
    check(read(FAMILIES)==read(DEVELOPMENT/'topic-policy.json'),'The development topic policy changed')
    save(ROOT/'evaluation-policy.json',dict(rule=RULE,topic_policy_sha256=digest(FAMILIES),
         baseline_exact_same_guards=True,historical_guard='keep when flagged',
         scale_gate=dict(minimum_verified_broader_increment=1,minimum_verified_broad_attachments=1,
                         minimum_fresh_verified_negative=1,confirmed_false_assignments=0,
                         integrity_failures=0)))
    selected=read(ROOT/'selected-cases.json')
    groups=enriched_members(ROOT)
    if (ROOT/'results/uncovered_history.json').exists():
        versions=defaultdict(list)
        for row in read(ROOT/'results/uncovered_history.json'):
            versions[row['work_id']].append(row)
        aff={r['work_id']:yes(r['affiliation_history_changed']) for r in
             read(ROOT/'results/uncovered_history_affiliations.json')}
        for row in (r for rows in groups.values() for r in rows if r['work_id'] in versions):
            history=versions[row['work_id']]
            check(row['source_updated_at'] in {v['source_updated_at'] for v in history}
                  and row['work_id'] in aff,'Latest version or historical affiliation evidence missing')
            row['historical_sensitive']=any(yes(v['is_retracted']) or v['type']=='retraction' for v in history)
            row['version_guard']=(aff[row['work_id']] or row['historical_sensitive'] or
                  len({str((v['doi'],v['type'],v['publication_date'],v['byline'])) for v in history})>1)
    topics={(r['work_id'],r['source_updated_at']):r['alternate_topics']
            for r in read(ROOT/'results/ranked_topic_ids.json')}
    comparisons=[]
    decisions=[]
    source_rows={}
    accounts={}
    for item in selected:
        case=item['case']['case_id']
        members=defaultdict(list)
        incoming=[]
        for row in groups[case]:
            row['alternate_topics']=topics[row['work_id'],row['source_updated_at']]
            source_rows[key(row)]=row
            (members[row['profile_ref']] if row['role']=='member' else incoming).append(row)
        check(len(incoming)==1 and incoming[0]['profile_state']=='unresolved','Unexpected incoming state')
        first=decide(item,members,incoming[0])
        broad=decide(item,members,incoming[0],topic_support=support,rule=RULE)
        check(broad==decide(item,members,incoming[0],topic_support=support,rule=RULE),'Replay changed')
        check(first['state']!='merged' or broad['state']=='merged','Broader rule regressed')
        decisions.append(broad)
        comparisons.append(first)
        accounts[case]={a:p['profile']['canonical_name'] for p in item['profiles']
                        if (a:=orcid(p['profile']['orcid']))}
    save(ROOT/'draft-decisions.json',decisions)
    save(ROOT/'strict-decisions.json',comparisons)
    redirects=[r for d in decisions for r in d['redirects']]
    check(len({r['old_ref'] for r in redirects})==len(redirects)
          and not {r['old_ref'] for r in redirects}&{r['new_ref'] for r in redirects},'Overlapping or cyclic redirects')
    moved=[r for d in decisions for r in d['affected_positions']]
    appended=[dict(**d['incoming'],previous_profile_ref=d['previous_incoming_ref'],profile_ref=d['incoming_final_ref'],
                   reason_code='attach_after_profile_merge',support=d['incoming_evidence'],
                   merge_support=[p['evidence'] for p in d['profile_pairs']],explanation=d['explanation'])
              for d in decisions if d['incoming_appended']]
    overlay=moved+appended
    check(len({key(row) for row in overlay})==len(overlay)
          and all(source_rows[key(row)]['profile_ref']==row['previous_profile_ref'] and not guarded(source_rows[key(row)])
                  for row in overlay),'Draft changed a held, duplicate or unrecognized position')
    save(ROOT/'draft-assignment-overlay.json',overlay)
    save(ROOT/'draft-reference-redirects.json',redirects)
    return selected,groups,accounts,decisions,comparisons


def bound(row, identity, claims, account):
    return bool(doi(row['doi']) in claims and orcid(row['raw_orcid']) in (None,account)
                and same_name_occurrences(row,identity)==[int(row['author_offset'])])


def control_sql(refs):
    return rf"""WITH repeated AS (
 SELECT r.w,TRIM(REGEXP_REPLACE(NORMALIZE_AND_CASEFOLD(a.name,NFKC),r'\s+',' ')) AS normalized_name,
        ARRAY_AGG(STRUCT(k AS author_offset,a.name AS raw_name,a.account AS raw_orcid,
          REGEXP_REPLACE(UPPER(REGEXP_EXTRACT(TRIM(a.account),r'([0-9Xx-]+)$')),r'-','') AS account)
          ORDER BY k) AS positions
 FROM `{refs['raw_core']}` r,UNNEST(r.authors) a WITH OFFSET k
 WHERE a.name IS NOT NULL AND REGEXP_CONTAINS(TRIM(a.account),r'[0-9]{{4}}-[0-9]{{4}}-[0-9]{{4}}-[0-9]{{3}}[0-9Xx]$')
 GROUP BY r.w,normalized_name
 HAVING COUNT(*)=2
), candidates AS (
 SELECT r.*,s.ts,s.y,s.doi,s.sensitive,
        LEAST(r.positions[OFFSET(0)].account,r.positions[OFFSET(1)].account) AS a0,
        GREATEST(r.positions[OFFSET(0)].account,r.positions[OFFSET(1)].account) AS a1
 FROM repeated r JOIN `{refs['work_scope']}` s USING(w)
 WHERE r.positions[OFFSET(0)].account!=r.positions[OFFSET(1)].account AND s.doi IS NOT NULL
   AND ARRAY_LENGTH(REGEXP_EXTRACT_ALL(r.normalized_name,r'[\p{{L}}]{{2,}}'))>=2
   AND r.normalized_name!='jing zhang'
), pairs AS (
 SELECT a0,a1,COUNT(DISTINCT REGEXP_REPLACE(LOWER(doi),r'^https?://(dx\.)?doi\.org/','')) AS papers
 FROM candidates GROUP BY a0,a1 HAVING papers>=2
 ORDER BY papers DESC,a0,a1 LIMIT 24
), selected AS (
 SELECT c.* FROM candidates c JOIN pairs USING(a0,a1)
 QUALIFY ROW_NUMBER() OVER (PARTITION BY a0,a1 ORDER BY y DESC,w)<=5
)
SELECT CONCAT(s.a0,':',s.a1) AS family,a.work_id,
       FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ',a.source_updated_at,'UTC') AS source_updated_at,
       a.author_offset,a.profile_ref,a.profile_state,a.reason_code,s.doi,s.y AS publication_year,s.sensitive,
       p.raw_name,p.raw_orcid,ARRAY(SELECT COALESCE(x.name,'') FROM UNNEST(r.authors) x WITH OFFSET off ORDER BY off)
           AS full_raw_names
FROM selected s JOIN `{refs['raw_core']}` r USING(w)
CROSS JOIN UNNEST(s.positions) p
JOIN `{BASE}.authorship_assignments` a ON a.work_id=CONCAT('https://openalex.org/W',CAST(s.w AS STRING))
  AND a.source_updated_at=s.ts AND a.author_offset=p.author_offset
ORDER BY family,work_id,author_offset"""


def controls():
    root=ROOT/'controls'
    (root/'results').mkdir(mode=0o700,parents=True,exist_ok=True)
    (root/'publication-ledger.jsonl').touch(exist_ok=True)
    before=snapshot()
    check(before==read(ROOT/'inputs-before.json'),'Control source changed relative to the holdout')
    refs=read(SEED/'temporary-inputs.json')
    sample=root/'results/sample.json'
    path=write_sql(root,'sample',control_sql(refs))
    rows=read(sample) if sample.exists() else query(root,'sample',path,destination=DEST,prior=PRIOR,
                                                   extra_reads=tuple(refs.values()))
    groups=defaultdict(list)
    for row in rows:
        groups[row['family']].append(row)
    receipt=root/'public-orcid-works.json'
    needed=sorted({a for r in rows if (a:=orcid(r['raw_orcid']))})
    check(len(needed)<=48,'Control ORCID request ceiling exceeded')
    if receipt.exists():
        public=read(receipt)
        check(set(public)==set(needed),'Saved control ORCIDs differ from selection')
    else:
        with ThreadPoolExecutor(max_workers=6) as pool:
            public=dict(pool.map(owner_works,needed))
        save(receipt,public)
    verified=[]
    support=build_topic_support(read(FAMILIES)['families'])
    for family, members in groups.items():
        accounts=set(family.split(':'))
        if not accounts<=public.keys():
            continue
        eligible=defaultdict(list)
        claims=set.intersection(*(set(public[a]['works']) for a in accounts))
        for r in members:
            eligible[r['work_id']].append(r)
        joint=[]
        for positions in eligible.values():
            if (len(positions)==2 and len({r['profile_ref'] for r in positions})==2
                    and {orcid(r['raw_orcid']) for r in positions}==accounts):
                joint.append(positions)
        joint_dois={doi(p[0]['doi']) for p in joint}
        if len(joint_dois- {''})<2 or not (joint_dois&claims):
            continue
        positions=next(p for p in joint if doi(p[0]['doi']) in claims)
        outcome=pair_decision(positions[:1],positions[1:],accounts,topic_support=support)
        check(outcome['state']=='held','A fresh independently corroborated collision lost its hold')
        verified.append(dict(case_id='control:'+family,family=family,works=positions,verdict=outcome,
             truth='different_people',joint_distinct_dois=sorted(joint_dois),
             sources=[public[a]['source'] for a in sorted(accounts)],
             both_baseline_positions_held=all(r['profile_state'] in {'held','grouped_on_hold'}
                                              for r in positions)))
    check(snapshot()==before,'Pinned inputs changed after the control lookup')
    save(root/'verified-controls.json',verified)
    save(root/'summary.json',dict(sampled_families=len(groups),verified_families=len(verified),
         owner_works_requests=len(needed),retrieved=sum(r['status']=='ok' for r in public.values())))
    print(read(root/'summary.json'),flush=True)


def truth(groups, accounts):
    unique=sorted({a for record in accounts.values() for a in record})
    check(len(unique)<=80,'ORCID request ceiling exceeded')
    receipt=ROOT/'public-orcid-works.json'
    if receipt.exists():
        public=read(receipt)
        check(set(public)==set(unique),'ORCID receipt differs from the frozen sample')
    else:
        with ThreadPoolExecutor(max_workers=6) as pool:
            public=dict(pool.map(owner_works,unique))
        save(receipt,public)
    labels={}
    for cid,rows in groups.items():
        refs={r['profile_ref'] for r in rows if r['role']=='member'}
        bindings={}
        appended={}
        sources={}
        for account,identity in accounts[cid].items():
            claims=set(public[account]['works'])
            witnesses=[r for r in rows if bound(r,identity,claims,account)]
            bindings[account]={ref:[work_pointer(r) for r in witnesses
                                   if r['role']=='member' and r['profile_ref']==ref] for ref in sorted(refs)}
            appended[account]=any(r['role']=='incoming' for r in witnesses)
            sources[account]=public[account]['source']
        passing=[a for a in bindings if all(bindings[a].values())]
        winner=passing[0] if len(passing)==1 else next(iter(bindings),None)
        labels[cid]=dict(case_id=cid,account=winner,profile_bindings=bindings.get(winner,{}),
                         all_account_bindings=bindings,verified_profile_match=len(passing)==1,
                         verified_incoming_match=len(passing)==1 and appended[winner],
                         incoming_claims=appended,source=sources.get(winner),bibliography={},
                         verified_different_people=False)
    return labels,public


def finish():
    selected,groups,accounts,decisions,comparisons=evaluate()
    labels,public=truth(groups,accounts)
    save(ROOT/'independent-labels.json',list(labels.values()))
    control_file=ROOT/'controls/verified-controls.json'
    controls=read(control_file) if control_file.exists() else []
    save(ROOT/'negative-controls.json',controls)
    rows=list(zip(decisions,comparisons,strict=True))
    broad_only=[d for d,s in rows if d['state']=='merged' and s['state']!='merged']
    verified_increment=sum(labels[d['case_id']]['verified_profile_match'] for d in broad_only)
    verified_append_increment=sum(d['incoming_appended'] and labels[d['case_id']]['verified_incoming_match']
                                  for d in broad_only)
    negatives=len(controls)+sum(l['verified_different_people'] for l in labels.values())
    false_merges=sum(d['state']=='merged' and labels[d['case_id']]['verified_different_people'] for d in decisions)
    accepted=[d for d in decisions if d['state']=='merged']
    confirmed=sum(labels[d['case_id']]['verified_profile_match'] for d in accepted)
    result=dict(state='validated_unpublished',rule=RULE,screened_cases=len(read(ROOT/'results/selection.json')),
        live_cases=len(decisions),independent_cases=sum(l['verified_profile_match'] for l in labels.values()),
        independent_incoming_cases=sum(l['verified_incoming_match'] for l in labels.values()),
        merged=len(accepted),strict_merged=sum(s['state']=='merged' for s in comparisons),
        merged_verified=confirmed,merged_unscored=len(accepted)-confirmed-false_merges,confirmed_false_merges=false_merges,
        appended=sum(d['incoming_appended'] for d in decisions),
        appended_verified=sum(d['incoming_appended'] and labels[d['case_id']]['verified_incoming_match'] for d in decisions),
        broader_only_merges=len(broad_only),broader_only_verified=verified_increment,
        broader_only_verified_appended=verified_append_increment,fresh_verified_negatives=negatives,
        scale_gate_passed=bool(verified_increment and verified_append_increment and negatives and not false_merges),
        public_orcid_requests=len(public),public_orcid_retrieved=sum(r['status']=='ok' for r in public.values()),
        relocated_existing_positions=sum(len(d['affected_positions']) for d in decisions),
        redirects=sum(len(d['redirects']) for d in decisions),released_holds=0,vertex_ai_calls=0)
    save(ROOT/'summary.json',result)
    billed=sum(e['billed_bytes'] for directory in (ROOT,ROOT/'controls')
               if (directory/'publication-ledger.jsonl').exists()
               for e in entries(directory) if e['event']=='query_actual')
    cost=billed*RATE/TIB
    save(ROOT/'cost-summary.json',dict(billed_bytes=billed,analysis_usd=cost,cumulative_estimated_usd=PRIOR+cost,
                                      remaining_usd=300-PRIOR-cost,vertex_ai_calls=0,publisher_requests=0))
    render(ROOT,selected=selected,groups=groups)
    print(result,flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=('extract','controls','evaluate'))
    args=parser.parse_args()
    os.umask(0o077)
    (ROOT/'results').mkdir(mode=0o700,parents=True,exist_ok=True)
    (ROOT/'publication-ledger.jsonl').touch(exist_ok=True)
    {'extract':gather,'controls':controls,'evaluate':finish}[args.stage]()


if __name__=='__main__':
    main()
