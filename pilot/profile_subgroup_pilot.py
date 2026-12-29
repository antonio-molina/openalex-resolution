"""Pilot exact-name context subgroups and corroborated cross-ID attachment."""
from collections import defaultdict
import importlib.util
from base64 import b64encode
from hashlib import sha256
import json
from pathlib import Path

from .evidence import norm
from .extract import check
from .missing_orcid_history import Paper
from .orcid_review import doi
from .publish_2026 import read
from .scope_reconciliation import save
from .seed_affiliation_review_html import e, item_list, paper_line, write_report

ROOT = Path('reports/shamshirband-subgroups-01')
INPUT = Path('reports/shamshirband-fragmentation')
PROFILE_CAP = 64
POSITION_CAP = 256


def publication(row):
    return 'doi:'+d if (d:=doi(row['doi'])) else 'work:'+row['work_id']


def byline_keys(row):
    paper = Paper.from_row(row)
    if not paper.name_pairs:
        return set()
    return {('affiliation',v) for v in paper.institutions} | {('coauthor',v) for v in paper.coauthors}


def safe_history(rows, disputed):
    return (len({norm(r['raw_name']) for r in rows})==1
            and not any(r['guarded'] or r['effective_orcid'] in disputed for r in rows)
            and len({r['effective_orcid'] for r in rows if r['effective_orcid']})<=1
            and len({r['work_id'] for r in rows})==len(rows))


def buckets(profiles, disputed):
    postings=defaultdict(set)
    for ref,rows in profiles.items():
        if not safe_history(rows,disputed):
            continue
        for row in rows:
            if row['seed']:
                for kind,feature in byline_keys(row):
                    postings[norm(row['raw_name']),row['seed'],kind,feature].add(ref)
    choices=defaultdict(list)
    for key,refs in postings.items():
        if 2<=len(refs)<=PROFILE_CAP and sum(len(profiles[ref]) for ref in refs)<=POSITION_CAP:
            for ref in refs:
                choices[ref].append((len(refs),key))
    selected=defaultdict(list)
    for ref,options in choices.items():
        # Prefer an exact shared affiliation to the coauthor route at equal coverage.
        def preference(item):
            count,(name,seed,kind,signal)=item
            encoded=b64encode(sha256(signal.encode()).digest()[:16]).decode() if kind=='affiliation' else signal
            return -count,name,seed,kind,encoded

        _,winner=min(options,key=preference)
        selected[winner].append(ref)
    return postings,selected


def witness_map(rows):
    grouped=defaultdict(dict)
    for row in rows:
        for kind,feature in byline_keys(row):
            grouped[(norm(row['raw_name']),kind,feature)].setdefault(publication(row),row)
    return {k:v for k,v in grouped.items() if len(v)>=2}


def group_members(profiles, disputed):
    _,selected=buckets(profiles,disputed)
    groups=[]
    for signature,refs in sorted(selected.items()):
        members=[r for ref in sorted(refs) for r in profiles[ref]]
        if len(refs)<2 or not safe_history(members,disputed):
            continue
        # A duplicate DOI contributes one witness. A repeated work on two author
        # positions blocks a move because the positions still need disambiguation.
        _, seed, kind, feature=signature
        witnesses=[r for r in members if r['seed']==seed and (kind,feature) in byline_keys(r)]
        if len({publication(r) for r in witnesses})<2:
            continue
        group=dict(signature=list(signature), members=sorted(refs),
                   survivor=min(refs,key=lambda ref:(-len(profiles[ref]),ref)), bylines=members)
        groups.append(group)
    return groups


def attach(groups, established, disputed):
    candidates={ref:(rows,witness_map(rows)) for ref,rows in established.items() if safe_history(rows,disputed)}
    matches=[]
    for group in groups:
        source=group['bylines']
        name,seed,kind,signal=group['signature']
        label=(name,kind,signal)
        incoming=witness_map([r for r in source if r['seed']==seed])
        by_ref={}
        for ref,(rows,history) in candidates.items():
            if not safe_history(rows+source,disputed):
                continue
            source_keys={publication(r) for r in source}
            anchor_keys={publication(r) for r in rows}
            if source_keys & anchor_keys:
                continue
            if label in incoming and label in history:
                by_ref[ref]=dict(signal=list(label),incoming=list(incoming[label].values())[:2],
                                 anchor=list(history[label].values())[:2])
        group['competing_anchors']=sorted(by_ref)
        group['proofs']=by_ref
        group['target']=next(iter(by_ref)) if len(by_ref)==1 else None
        if group['target']:
            matches.append(group)
    by_target=defaultdict(list)
    for group in matches:
        by_target[group['target']].append(group)
    for target,offers in by_target.items():
        incoming=[paper for group in offers for paper in group['bylines']]
        if len(offers)>=64 or not safe_history(established[target]+incoming,disputed) or len({publication(r) for r in incoming})!=len(incoming):
            for group in offers:
                group['target']=None
                group['target_decision']='batch_conflict'
    return groups


def local_input():
    spec=importlib.util.spec_from_file_location('shamshirband_archived_review',INPUT/'review.py')
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    profiles=module.prepare()
    accounts=[json.loads(r['payload']) for r in read(INPUT/'results/account_trace.json')]
    disputed={r['account'] for r in accounts if len(r['name_blocks'])>1}
    established={ref:rows for ref,rows in profiles.items() if rows[0]['profile_state']=='grouped'}
    return {ref:rows for ref,rows in profiles.items() if ref not in established},established,disputed


def render(root,title,description,groups):
    cards=[]
    for group in groups[:100]:
        samples=group.get('bylines',[])[:5]
        if not samples:
            continue
        proof=group.get('proofs',{}).get(group.get('target'),{})
        evidence=''.join(paper_line(r)+item_list(r['affiliations']) for r in proof.get('anchor',[]))
        source_evidence=''.join(paper_line(r)+item_list(r['affiliations']) for r in proof.get('incoming',[]))
        works=''.join(paper_line(r)+f'<p>{e(r["raw_name"])} · {e(r["profile_ref"])}</p>'+item_list(r['affiliations']) for r in samples)
        search=' '.join((group.get('reason',''),str(group.get('target')),*(r['title'] for r in samples)))
        cards.append(f'''<details class="case" data-search="{e(search.casefold())}"><summary>
<div><strong>{e(samples[0]['title'])}</strong><span>{e(group.get('reason') or ('Established attachment' if group.get('target') else 'Provisional consolidation'))}</span></div></summary>
<div class="card-content"><section><p>{e(group.get('target') or group.get('survivor'))}</p>{works}</section>
<section><h2>Independent established and incoming witnesses</h2>{evidence}{source_evidence}</section></div></details>''')
    return write_report(root,title,description,cards)


def main():
    ROOT.mkdir(mode=0o700,parents=True,exist_ok=True)
    profiles,established,disputed=local_input()
    groups=attach(group_members(profiles,disputed),established,disputed)
    updates={ref:group for group in groups for ref in group['members']}
    check(sum(len(g['members']) for g in groups)==len(updates),'Overlapping subgroups')
    accepted=[g for g in groups if g['target']]
    remaining=[]
    for ref,rows in sorted(profiles.items()):
        if ref not in updates:
            remaining.append(dict(bylines=rows,survivor=ref,reason='ORCID conflict preserved' if any(r['effective_orcid'] in disputed for r in rows)
                                  else 'No admissible common context subgroup'))
    anchor=[row for rows in established.values() for row in rows]
    outcomes=dict(initial_profiles=len(profiles),initial_bylines=sum(map(len,profiles.values())),
        subgroup_count=len(groups),coalesced_profiles=len(updates),grouped_bylines=sum(len(g['bylines']) for g in groups),
        merged_into_established_count=len(accepted),established_attachments=sum(len(g['bylines']) for g in accepted),
        remaining_separate_profiles=len(remaining),anchor_independent_papers=len({publication(r) for r in anchor}),
        disputed_accounts=sorted(disputed),billed_usd=0,ai_usd=0,published=False)
    save(ROOT/'summary.json',outcomes)
    save(ROOT/'verdicts.json',dict(groups=groups,remaining=remaining,anchor=anchor))
    render(ROOT/'profile-additions.html','Proposed additions to established profiles',
           f'{len(accepted)} subgroups with a unique established candidate in the focused pilot.',accepted)
    retention=[dict(g,reason='Provisional profiles consolidated') for g in groups if not g['target']]+remaining
    render(ROOT/'retained-or-rejected.html','Provisional consolidations and retained profiles',
           f'{len(retention)} consolidation or retention outcomes. The JSON contains all exact positions.',retention)
    print(json.dumps(outcomes,indent=2))


if __name__=='__main__':
    main()
