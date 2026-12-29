"""Compile the accepted round 0–29 archives into a flat publication payload."""
import gzip
import json
from pathlib import Path

from .extract import check
from .profile_equilibrium import APPROVED, ROOT as REVIEW, round_path
from .publish_2026 import digest, read
from .scope_reconciliation import save

ROOT = Path('reports/publish-profile-equilibrium-2014-2026-v1')
ROUTE_SCHEMA = [('previous_ref','STRING'), ('profile_ref','STRING'), ('decision_id','INTEGER'),
                ('retired_round','INTEGER')]
DECISION_SCHEMA = [('decision_id','INTEGER'), ('round_number','INTEGER'), ('method','STRING'),
                   ('explanation','STRING'), ('evidence_json','STRING')]


def evidence_rows(number, snapshot):
    root = round_path(number)
    receipt = read((root if number else APPROVED)/'draft-archive.json')
    if not receipt['rows']:
        check(snapshot['removed_profiles']==0, 'Missing approved routes')
        return
    archive = root/'draft.jsonl.gz' if number else APPROVED/'subgroup-draft.jsonl.gz'
    check(digest(archive)==receipt['sha256'], f'Round {number} archive differs from review')
    with gzip.open(archive, 'rt', encoding='utf-8') as stream:
        for record_number, line in enumerate(stream, 1):
            record = json.loads(line)
            method = snapshot.get('method','confirmed_draft')
            if method in ('confirmed_draft','subgroup','cross_provisional'):
                target = record['established_ref'] or record['provisional_survivor']
                previous = record.pop('previous_refs')
            elif method=='orcid' or record['accepted'] in (True,'true'):
                target = record['target']
                previous = [record['previous_ref']]
            else:
                continue
            check(target and record['explanation'].strip(), 'Accepted route lacks a target or explanation')
            yield number*10_000_000+record_number, previous, target, record
    check(record_number==receipt['rows'], f'Round {number} archive row count changed')


def encode(stream, record):
    stream.write(json.dumps(record, ensure_ascii=False, separators=(',',':'))+'\n')


def prepare():
    ROOT.mkdir(mode=0o700,parents=True,exist_ok=True)
    ready = ROOT/'payload-manifest.json'
    summary = read(REVIEW/'summary.json')
    latest = summary['latest']
    check(latest['round']==29 and latest['profiles']==107554876
          and latest['pending']==101143924 and latest['active_holds']==1018688
          and latest['bylines']==245510500 and not latest['published'], 'Unexpected reviewed snapshot')
    lineage = read(REVIEW/'lineage-audit.json')
    check(lineage['latest_round']==29 and not lineage['backward_or_same_round_edges'],
          'Lineage archive is incomplete')
    approval = digest(REVIEW/'summary.json')
    if ready.exists():
        manifest = read(ready)
        check(manifest['approved_summary_sha256']==approval, 'Approval fingerprint changed')
        for name, receipt in manifest['tables'].items():
            check(digest(ROOT/f'{name}.ndjson.gz')==receipt['sha256'], 'Publication bundle was modified')
        return manifest

    snapshots = {i:read(round_path(i)/'snapshot.json') for i in range(30)}
    future = {}
    counts = dict(profile_route_delta=0, route_decisions=0)
    with gzip.open(ROOT/'profile_route_delta.ndjson.gz.part','wt', encoding='utf-8', compresslevel=3) as routes, \
         gzip.open(ROOT/'route_decisions.ndjson.gz.part','wt', encoding='utf-8', compresslevel=3) as decisions:
        for number in range(29,-1,-1):
            snapshot = snapshots[number]
            added = 0
            for decision, previous, target, record in evidence_rows(number, snapshot):
                sources = [ref for ref in previous if ref!=target]
                if not sources:
                    continue
                final, final_decision, final_round = future.get(target,(target,decision,number))
                check(final_decision==decision or final_round>number, 'Archive route has an intermediate same-round target')
                encode(decisions,dict(decision_id=decision,round_number=number,method=snapshot.get('method','confirmed_draft'),
                    explanation=record['explanation'],evidence_json=json.dumps(record,ensure_ascii=False,separators=(',',':'))))
                counts['route_decisions']+=1
                for source in sources:
                    check(source not in future and source!=final, 'Archive repeats a retired source or contains a cycle')
                    encode(routes,dict(previous_ref=source,profile_ref=final,decision_id=final_decision,retired_round=number))
                    if number:
                        future[source]=(final,final_decision,final_round)
                    added+=1
            check(added==snapshot['removed_profiles'], f'Round {number} route count differs from audit')
            counts['profile_route_delta']+=added
            print(f'Archived round {number}: {added:,} routes', flush=True)
    check(counts['profile_route_delta']==lineage['retired_profile_references'], 'Flat route count differs from lineage')
    tables={}
    for name,count in counts.items():
        path=ROOT/f'{name}.ndjson.gz'
        path.with_suffix('.gz.part').replace(path)
        tables[name]=dict(rows=count,compressed_bytes=path.stat().st_size,sha256=digest(path))
    manifest=dict(approved_summary_sha256=approval, tables=tables, active_profiles=latest['profiles'],
                  proof_rule='Last accepted decision in each route chain', archived_rounds=30)
    save(ready,manifest)
    return manifest


if __name__=='__main__':
    prepare()
