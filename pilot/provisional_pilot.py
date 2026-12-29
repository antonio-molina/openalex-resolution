"""Run the new policy on frozen competing-profile evidence, or replay a supplied batch."""
import argparse
from collections import Counter, defaultdict
import json
import os
import re
from pathlib import Path
import sqlite3

from . import competing_profile_scale_score as frozen
from .competing_profile_reports import item_list, paper_line
from .evidence import require, yes
from .publish_2026 import read
from .provisional_cloud import ROOT
from .provisional_resolution import choose_version, established_conflicts, key, resolve
from .scope_reconciliation import save
from .seed_affiliation_review_html import e, write_report

ARCHIVE = Path('reports/seed-affiliation-iteration-01/round-03/competing')


def sample(archive):
    frozen.ROOT = archive
    rows, catalog = [], {}
    with sqlite3.connect((archive/'draft.sqlite3').resolve().as_uri()+'?mode=ro',uri=True) as db:
        frozen.attach_archives(db)
        evidence=frozen.Evidence(db)
        reasons=[r[0] for r in db.execute('SELECT DISTINCT reason FROM candidate_results ORDER BY reason')]
        for reason in reasons:
            for w,k,seed,old,candidates in db.execute('''
                SELECT c.w,c.k,c.seed,c.original_ref,c.candidates
                FROM candidate_results d JOIN contest_data.contests c USING(w,k)
                LEFT JOIN assignment_overlay a USING(w,k)
                WHERE d.reason=? AND a.w IS NULL ORDER BY d.w,d.k LIMIT 30''',(reason,)):
                options=json.loads(candidates)
                row=frozen.position(w,k,old,'unresolved','context_competing_profiles',evidence.work(w))
                row.update(seed=seed,candidate_refs=[c['profile_ref'] for c in options],pilot_stratum=reason)
                rows.append(row)
                for c in options:
                    ref=c['profile_ref']
                    if ref not in catalog:
                        meta, members, _, _=evidence.profile(ref)
                        catalog[ref]=[clean_member(m,meta) for m in members]
                    peer=c['witness']
                    for member in catalog[ref]:
                        if (int(member['work_id'].rsplit('/W',1)[1]),member['author_offset'])==(peer['w'],peer['k']):
                            require(member.get('seed',seed)==seed,'A witness has two source seeds')
                            member['seed']=seed
    return dict(rows=rows,established=catalog,catalog_complete=False,
                source='Round 3 unchanged competing bylines and complete histories of their archived candidates')


def clean_member(row, meta):
    reason=row['reason_code']
    identity_hold=(row['profile_state']=='grouped_on_hold' or reason.startswith('hold_')
                   or reason=='context_protected_attribution' and not any(yes(row.get(flag)) for flag in
                                                         ('sensitive','historical_sensitive','version_guard')))
    return dict(row,identity_hold=identity_hold,canonical_name=meta['canonical_name'],profile_orcid=meta['orcid'])


def selected_rows(batch):
    if 'versions' not in batch:
        return batch['rows'],[]
    decisions={work:choose_version(versions) for work,versions in batch['versions'].items()}
    selected=[]
    for row in batch['rows']:
        version=decisions[row['work_id']]
        if version and version['source_updated_at']==row['source_updated_at'] and version['in_scope']:
            selected.append(row)
    return selected,[work for work,version in decisions.items() if version is None]


def _redact(values):
    return [re.sub(r'[\w.+-]+@[\w.-]+','[email redacted]',v) for v in values if v]


def _paper(row):
    return paper_line(dict(row,publication_date=row.get('publication_date')))


def card(row, decision, candidates):
    label='Attach to existing profile' if decision['profile_state']=='grouped' else 'Provisional profile'
    if decision['reason']=='candidate_assignment_unconfirmed':
        label='Candidate assignment declined · provisional profile'
    search=' '.join(str(v or '') for v in (row['raw_name'],row.get('title'),decision['profile_ref'],label,
                                            *_redact(row['affiliations'])))
    sections=[]
    for ref,history in candidates:
        if not history:
            continue
        recent=sorted(history,key=lambda m:(m.get('publication_date') or '',key(m)),reverse=True)[:5]
        aff=sorted({a for m in history for a in _redact(m['affiliations'])})
        name=history[0].get('canonical_name') or history[0]['raw_name']
        sections.append(f'<section><h2>{e(name)}</h2><p>{e(ref)} · {len(history):,} bylines · {e(history[0].get("profile_orcid"))}</p>'
                        +'<h3>Recent works</h3>'+''.join(_paper(m) for m in recent)
                        +'<h3>Observed affiliations</h3>'+item_list(aff)+'</section>')
    witnesses=''.join(_paper(d) for d in (decision['evidence'].get('left'),decision['evidence'].get('right')) if d)
    return (f'<details class="case" data-search="{e(search.casefold())}"><summary>{e(label)} · {e(row["raw_name"])}</summary>'
            f'<div class="card-content"><section>{_paper(row)}<p>{e(row["raw_name"])} · {e(row["raw_orcid"])} '
            f'· source {e(row["source_updated_at"])} · byline {row["author_offset"]+1}</p>{item_list(_redact(row["affiliations"]))}</section>'
            f'<section><h2>Final decision</h2><p>{e(decision["explanation"])}</p><p>{e(decision["profile_ref"])}</p>'
            f'<p>{decision["evaluation"]["candidate_count"]} candidates</p>{witnesses}</section>'
            +''.join(sections)+'</div></details>')


def reports(root, rows, results, catalog):
    exact={key(row):row for row in rows}
    strata=defaultdict(list)
    for d in results:
        row=exact[tuple(d['occurrence'])]
        strata[d['profile_state'],d['reason'],row.get('publication_year')].append(d)
    index={}
    for category, title, filename, predicate in (
        ('profile_additions','Additions to existing profiles','profile-additions.html',lambda s:s=='grouped'),
        ('new_profiles_and_rejections','Provisional profiles and declined assignments','new-profiles-and-rejections.html',lambda s:s!='grouped'),
    ):
        chosen=sorted(((i,tuple(d['occurrence']),d) for (state,*_),group in strata.items() if predicate(state)
                       for i,d in enumerate(group)),key=lambda x:x[:2])[:100]
        cards=[]
        outcomes=[d for d in results if predicate(d['profile_state'])]
        for _,occurrence,d in chosen:
            candidates=[(ref,catalog.get(ref,[])) for ref in d['evaluation']['candidates'][:5]]
            cards.append(card(exact[occurrence],d,candidates))
        write_report(root/filename,title,f'{len(outcomes):,} byline decisions. Up to five candidates per example.',cards)
        index[category]=dict(path=filename,examples=len(cards),outcomes=len(outcomes),
                            unique_profiles=len({d['profile_ref'] for d in outcomes}))
    save(root/'review-reports.json',index)


def main():
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--batch',type=Path)
    parser.add_argument('--previous',type=Path)
    parser.add_argument('--out',type=Path,default=ROOT/'pilot')
    args=parser.parse_args()
    root=args.out
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    batch=read(args.batch) if args.batch else sample(ARCHIVE)
    rows,review_keys=selected_rows(batch)
    prior={tuple(row['occurrence']):row['profile_ref'] for row in read(args.previous)} if args.previous else None
    results,lineage,state=resolve(rows,batch['established'],catalog_complete=batch['catalog_complete'],previous=prior)
    replay,stable,next_state=resolve(list(reversed(rows)),batch['established'],catalog_complete=batch['catalog_complete'],previous=state)
    require(replay==results and stable==[] and state==next_state,'Provisional replay did not reach a fixed point')
    save(root/'assignments.json',results)
    save(root/'lineage.json',lineage)
    existing_flags=established_conflicts(batch['established'])
    save(root/'established-split-evidence.json',existing_flags)
    reports(root,rows,results,batch['established'])
    summary=dict(source=batch.get('source'),cases=len(results),states=dict(Counter(d['profile_state'] for d in results)),
                 provisional_profiles=len({d['profile_ref'] for d in results if d['profile_state']=='provisional'}),
                 cases_with_supported_catalog_candidate=sum(bool(d['evaluation']['supported']) for d in results),
                 reason_counts=dict(Counter(d['reason'] for d in results)),source_keys_needing_review=review_keys,
                 catalog_complete=batch['catalog_complete'],established_split_flags=dict(Counter(f['reason'] for f in existing_flags)),
                 stable_on_replay=True,cloud_cost_usd=0,vertex_ai_calls=0)
    save(root/'summary.json',summary)
    print(json.dumps(summary,indent=2),flush=True)


if __name__=='__main__':
    main()
