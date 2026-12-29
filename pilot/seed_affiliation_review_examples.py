"""Enrich 100 stratified second-pass examples with pinned work and profile metadata."""
from collections import defaultdict
import hashlib
import json
import os
from pathlib import Path
import re
from concurrent.futures import ThreadPoolExecutor

from .extract import PROJECT, RATE, REGION, TIB, check
from .institution_extract import WORK
from .publish_2026 import digest, query, read, show
from .publish_missing_orcid import DEST
from .publish_profiles import entries
from .publish_replay import write_sql
from .scope_reconciliation import save
from .seed_affiliation import ROOT as REVIEW

ROOT = REVIEW/'100-examples'
BASE = f'{PROJECT}.{DEST}'


def select_examples(source):
    strata = defaultdict(list)
    seen = set()
    for row in source:
        if row['profile_ref'] in seen:
            continue
        seen.add(row['profile_ref'])
        strata[row['publication_year'],row['name_operation']].append(row)
    retained = [row for rows in strata.values() for row in rows[:2]]
    extras = [row for rows in strata.values() for row in rows[2:]]
    extras.sort(key=lambda r: hashlib.sha256(f"{r['work_id']}:{r['author_offset']}".encode()).hexdigest())
    retained = retained[:100]+extras[:max(0,100-len(retained))]
    check(len(retained)==len({r['profile_ref'] for r in retained}),'Unexpected review selection')
    return sorted(retained,key=lambda r:(-int(r['publication_year']),r['name_operation'],r['work_id']))


def snapshot(run=REVIEW):
    expected = read(run/'inputs-after.json')
    raw = expected['published_inputs']['review']['pinned_inputs'][WORK]
    release = expected['missing_orcid_release']
    targets = {WORK.replace('.',':',1):raw,
               **{f'{PROJECT}:{DEST}.{name}':release[name] for name in ('group_profiles','authorship_assignments')}}
    with ThreadPoolExecutor(max_workers=3) as pool:
        result = {ref:{key:obj.get(key) for key in fields} for (ref,fields),obj in
                  zip(targets.items(),pool.map(show,targets),strict=True)}
    check(result==targets,'Published profile or raw metadata differs from the tested baseline')
    return result


def work_key(work_id,timestamp,offset):
    check(re.fullmatch(r'https://openalex.org/W[0-9]+',work_id) is not None,'Unexpected archived work ID')
    check(re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\.[0-9]{6}Z',timestamp)
          is not None,'Unexpected archived timestamp')
    offset = int(offset)
    check(offset>=0,'Invalid zero-based author offset')
    return f"'{work_id}' AS work_id,TIMESTAMP('{timestamp}') AS source_updated_at,{offset} AS author_offset"


def requested_sql(examples):
    values = []
    for r in examples:
        p = r['profile_ref']
        check(re.fullmatch(r'[0-9a-fA-F]{64}',p) is not None,'Unexpected archived profile reference')
        target = work_key(r['work_id'],r['source_updated_at'],r['author_offset'])
        peer = work_key(r['peer_work_id'],r['peer_source_updated_at'],r['peer_author_offset'])
        values.append(f"STRUCT('{p}' AS profile_ref,STRUCT({target}) AS incoming,STRUCT({peer}) AS peer)")
    return 'WITH requested AS (SELECT * FROM UNNEST([\n'+',\n'.join(values)+'\n]))\n'


def profiles_sql(requested):
    return requested + f"""
SELECT p.profile_ref,p.canonical_name,p.orcid,p.works,p.authorships,p.first_year,p.last_year,p.aliases_json,
       incoming.profile_state AS incoming_state,peer.profile_ref AS supporting_profile_ref,
       peer.profile_state AS supporting_state
FROM requested q JOIN `{BASE}.group_profiles` p USING(profile_ref)
JOIN `{BASE}.authorship_assignments` incoming
  ON incoming.work_id=q.incoming.work_id AND incoming.source_updated_at=q.incoming.source_updated_at
 AND incoming.author_offset=q.incoming.author_offset
JOIN `{BASE}.authorship_assignments` peer
  ON peer.work_id=q.peer.work_id AND peer.source_updated_at=q.peer.source_updated_at AND peer.author_offset=q.peer.author_offset
ORDER BY profile_ref
"""


def papers_sql(requested):
    return requested.rstrip()+f""", paper_keys AS (
 SELECT q.profile_ref,'recent' AS role,a.work_id,a.source_updated_at,a.author_offset
 FROM requested q JOIN `{BASE}.authorship_assignments` a USING(profile_ref)
 WHERE a.profile_state='grouped'
 UNION ALL
 SELECT profile_ref,'incoming',incoming.* FROM requested
 UNION ALL
 SELECT profile_ref,'supporting',peer.* FROM requested
)
SELECT k.profile_ref,k.role,k.work_id,FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ',k.source_updated_at,'UTC') AS source_updated_at,
       k.author_offset,w.display_name AS title,w.doi,w.publication_date,w.primary_location.source.display_name AS venue
FROM paper_keys k JOIN `{WORK}` w ON w.id=k.work_id AND w.updated_date=k.source_updated_at
QUALIFY ROW_NUMBER() OVER (PARTITION BY k.profile_ref,k.role ORDER BY
   w.publication_date DESC,k.work_id,k.author_offset)<=IF(k.role='recent',5,1)
ORDER BY k.profile_ref,k.role,w.publication_date DESC,k.work_id,k.author_offset
"""


def affiliations_sql(papers):
    keys = sorted({(p['work_id'],p['source_updated_at'],p['author_offset']) for p in papers})
    values = ',\n'.join('STRUCT('+work_key(*key)+')' for key in keys)
    return rf"""WITH requested AS (SELECT * FROM UNNEST([
{values}
]))
SELECT k.work_id,FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ',k.source_updated_at,'UTC') AS source_updated_at,
       k.author_offset,ARRAY(
         SELECT REGEXP_REPLACE(x.element,r'[\w.+-]+@[\w.-]+','[email redacted]')
         FROM UNNEST(w.authorships.list[SAFE_OFFSET(k.author_offset)].element.raw_affiliation_strings.list)
              x WITH OFFSET ordinal
         WHERE x.element IS NOT NULL AND TRIM(x.element)!='' ORDER BY ordinal
       ) AS affiliations
FROM requested k JOIN `{WORK}` w ON w.id=k.work_id AND w.updated_date=k.source_updated_at
ORDER BY k.work_id,k.source_updated_at,k.author_offset
"""


def extract(run=REVIEW, *, destination=DEST, snapshot_fn=snapshot):
    root = run/'100-examples'
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    (root/'results').mkdir(exist_ok=True)
    (root/'publication-ledger.jsonl').touch(exist_ok=True)
    summary = read(run/'summary.json')
    cost_file = run/'cost-summary.json'
    prior = (read(cost_file) if cost_file.exists() else summary)['cumulative_estimated_usd']
    source = run/'results/55review_sample.json'
    examples = select_examples(read(source))
    save(root/'selection.json',dict(sample_sha256=digest(source),examples=examples))
    if not examples:
        check(summary['audit']['proposed']==0,'Accepted evidence is missing from this run')
        for stage in ('profiles','papers','affiliations'):
            save(root/'results'/f'{stage}.json',[])
        save(root/'cost-summary.json',dict(billed_bytes=0,analysis_usd=0,cumulative_estimated_usd=prior,
                                          remaining_usd=300-prior,vertex_ai_calls=0,publisher_requests=0))
        return dict(examples=0,profiles=0,papers=0,estimated_usd=0)
    before = snapshot_fn(run)
    save(root/'inputs-before.json',before)
    old = entries(root)

    def report_query(stage,statement):
        statement=statement.replace(BASE,f'{PROJECT}.{destination}')
        path = write_sql(root,stage,statement)
        result = root/'results'/f'{stage}.json'
        if result.exists():
            check(any(x['event']=='query_actual' and x['stage']==stage and not x.get('error') for x in old)
                  and any(x['event']=='query_plan' and x['stage']==stage and x['query_hash']==digest(path)
                          for x in old),'Saved review query differs from its receipt')
            return read(result)
        return query(root,stage,path,destination=destination,prior=prior)

    requested = requested_sql(examples)
    profiles = report_query('profiles',profiles_sql(requested))
    check(len(profiles)==len({r['profile_ref'] for r in profiles})==len(examples)
          and all(r['incoming_state']=='unresolved' and r['supporting_profile_ref']==r['profile_ref']
                  and r['supporting_state']=='grouped' for r in profiles),
          'The review cards do not reconcile to the proposed profile assignments')
    papers = report_query('papers',papers_sql(requested))
    for role in ('incoming','supporting'):
        check(len({r['profile_ref'] for r in papers if r['role']==role})==len(examples),'Work metadata is missing')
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
    return dict(examples=len(examples),profiles=len(profiles),papers=len(papers),estimated_usd=cost)


if __name__=='__main__':
    os.umask(0o077)
    print(json.dumps(extract(),indent=2))
