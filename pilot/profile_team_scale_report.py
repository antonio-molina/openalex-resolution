"""Write the reviewed corpus shadow and archive its exact, reversible changes."""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
import os

from .extract import check
from .likely_match_scale_archive import archive
from .likely_match_scale_report import paper
from .profile_team_scale import ROOT
from .profile_two_arm import PUBLISHED, ROOT as PILOT
from .publish_2026 import digest, read
from .scope_reconciliation import save
from .seed_affiliation_review_html import e, item_list, write_report


def linkset(urls):
    return ' '.join(f'<a href="{e(u)}">Public record {i}</a>'
                    for i,u in enumerate(dict.fromkeys(urls),1) if u.startswith('https://'))


def byline(row):
    title=paper(row)
    name=row['raw_name'] or row['block'] or 'Unknown author'
    return (f'{title}<p>{e(name)} · author position {int(row["k"])+1} · version {e(row["ts"])}</p>'
            f'<p>Raw ORCID · {e(row["raw_orcid"] or "None")}</p>{item_list(row["affiliations"])}')


def card(case,info,proof):
    left=info[case['source']]
    right=info[case['target']]
    name=left[0]['raw_name'] or left[0]['block'] or 'Unknown author'
    title=left[0]['title'] or 'Work W'+str(left[0]['w'])
    label='Proposed move or merge' if case['outcome']=='proposed' else 'Retained'
    affiliates=sorted({a for row in right for a in row['affiliations']})
    recent=''.join(f'<li>{paper(row)}</li>' for row in right[:5])
    def work_link(w):
        return f'<a href="https://openalex.org/W{int(w)}">W{int(w)}</a>'
    comparisons=[]
    for witness in (proof.get('witnesses') or [])[:2]:
        comparisons.append(f'{work_link(witness["w"])} and {work_link(witness["qw"])} share {len(witness["common"])} corroborating collaborators.')
    for pair in (proof.get('rival_merges') or [])[:2]:
        for witness in pair['positions'][:1]:
            comparisons.append(f'Independent rival-profile comparison between {work_link(witness["aw"])} and {work_link(witness["bw"])}.')
    witness_block=('<h3>Supporting comparisons</h3><ul>'+''.join(f'<li>{item}</li>' for item in comparisons)+'</ul>') if comparisons else ''
    return (f'<details class="case" data-search="{e((title+" "+name+" "+case["rule"]).casefold())}">'
      f'<summary><div><strong>{e(title)}</strong><span>{e(name)}</span></div><div>{label}</div></summary>'
      f'<div class="card-content"><section><h2>Representative source byline</h2>{byline(left[0])}'
      f'<p><code>{e(case["source"])}</code></p></section><section><h2>Candidate profile</h2>'
      f'<p>{e(" / ".join(case["target_names"]))} · {e(case["target_state"])} · {e(case["target_n"])} bylines</p>'
      f'<p>Effective ORCID · {e(case["target_account"] or "None")}<br><code>{e(case["target"])}</code></p>'
      f'<h3>Affiliations on displayed works</h3>{item_list(affiliates)}'
      f'<h3>Up to five recent works</h3><ol>{recent}</ol></section><section class="evidence">'
      f'<h2>Final draft decision</h2><p>{e(case["explanation"])}</p><p>Top candidate profiles · {e(case["top_candidates"])}</p>{witness_block}'
      '</section></div></details>')


def public_card(record):
    state=record['outcome'].replace('_',' ').capitalize()
    return (f'<details class="case" data-search="{e(state.casefold())}"><summary>'
            f'<div><strong>Conflicting ORCID review</strong><span>{e(state)}</span></div></summary>'
            f'<div class="card-content"><section><h2>Compared bylines</h2>'
            f'<p>W{e(record["w"])} · author position {int(record["k"])+1} · {e(record["ts"])}<br>'
            f'W{e(record["qw"])} · author position {int(record["qk"])+1} · {e(record["qts"])}</p>'
            f'<p>Effective ORCIDs · {e(record["a_account"])} and {e(record["b_account"])}</p>'
            f'<p>Shared collaborators · {e(record["peers"])}. Shared research subfield · {e(record["subfield"])}.</p>'
            f'{item_list(record["institutions"])}</section><section class="evidence"><h2>Public record outcome</h2>'
            f'<p>{e(record["explanation"])}</p><p>{linkset(record["sources"])}</p></section></div></details>')


def correction_card(r):
    version=(datetime(1970,1,1,tzinfo=timezone.utc)+timedelta(microseconds=int(r['source_updated_at_us']))).isoformat()
    article=f'<a href="https://doi.org/{e(r["doi"])}">{e(r["doi"])}</a>' if r.get('doi') else f'W{e(r["w"])}'
    return (f'<details class="case" data-search="{e(r["raw_name"].casefold())}"><summary>'
            f'<div><strong>{e(r["raw_name"])}</strong><span>Verified ORCID misassignment</span></div></summary>'
            f'<div class="card-content"><section><h2>Original byline</h2><p>{article} · author position {r["k"]+1}'
            f' · {e(version)}</p><p>Reported ORCID · {e(r["raw_orcid"])}</p></section>'
            f'<section class="evidence"><h2>Effective correction</h2><p>{e(r["explanation"])}</p>'
            f'<p>{linkset(r["sources"])}</p></section></div></details>')


def main():
    os.umask(0o077)
    audit=read(ROOT/'results/67_final_audit.json')[0]
    n=lambda key:int(audit[key] or 0)
    check(n('net_profiles_retired')==n('unique_sources')==n('explained_routes')==n('route_explanations') and
          n('moved_bylines')==n('observed_moves') and n('corrected_positions')==n('expected_corrections') and
          all(n(key)==0 for key in ('held_profiles_moved','route_chains','unknown_refs','missing_explanations',
                                    'duplicate_positions')), 'The final route or exact-position audit failed')
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs=[pool.submit(archive,stage,name,n(count),root=ROOT) for stage,name,count in
              [('75_route_transport_temp','profile-route-draft','net_profiles_retired'),
               ('76_assignment_transport_temp','assignment-correction-draft','updated_positions')]]
        for job in jobs:
            job.result()
    public=read(ROOT/'orcid-reviewed-overlay.json')
    costs=read(ROOT/'cost-summary.json')
    cases=read(ROOT/'results/74_review_cases.json')
    info=defaultdict(list)
    for row in read(ROOT/'results/73_review_details.json'):
        info[row['profile_ref']].append(row)
    covered=[c for c in cases if info[c['source']] and info[c['target']]]
    proofs={(r['outcome'],r['source'],r['target']):r for r in read(ROOT/'results/79_review_witnesses.json')}
    def evidence(c):
        return proofs.get((c['outcome'],c['source'],c['target']), {})
    public_accepted={(r['a'],r['b']) for r in read(ROOT/'results/78_public_final_cases.json')}
    positives=[correction_card(r) for r in public['corrections'][:24]]
    positives.extend([public_card(r) for r in public['results'] if (r['a'],r['b']) in public_accepted][:20])
    positives.extend(card(c,info,evidence(c)) for c in covered if c['outcome']=='proposed')
    negatives=[public_card(r) for r in public['results'] if (r['a'],r['b']) not in public_accepted]
    negatives=negatives[:35]+[card(c,info,evidence(c)) for c in covered if c['outcome']=='retained']
    write_report(ROOT/'profile-additions.html','Proposed additions, profile merges and ORCID corrections',
                 f'{n("net_profiles_retired"):,} proposed retirements, {n("corrected_positions"):,} exact effective ORCID corrections. The examples are stratified by outcome.',positives[:100])
    write_report(ROOT/'retained-or-rejected.html','Retained profiles and unresolved ORCID accounts',
                 f'{n("tied_focals"):,} incoming profiles had tied top candidates. Cases below show blocked comparisons and public-record outcomes.',negatives[:100])
    scopes=read(ROOT/'results/14_entry_census.json')
    edges=read(ROOT/'results/31_edge_census.json')[0]
    conflicts=read(ROOT/'results/53_conflict_counts.json')[0]
    pilot=read(ROOT/'results/77_review_pilot_cases.json')
    baseline=read(PUBLISHED/'release.json')['manifest']
    outcomes=Counter(r['outcome'] for r in public['results'])
    total=baseline['established_profiles']+baseline['provisional_profiles']
    summary=dict(baseline=baseline['release_id'],published=False,audit=audit,
        active_profiles=total-n('net_profiles_retired'),
        established_profiles=baseline['established_profiles']-n('established_refs_retired'),
        bylines=245510500,established_bylines=baseline['established_bylines']+n('newly_established_bylines'),
        provisional_bylines=baseline['provisional_bylines']-n('newly_established_bylines'),
        searchable_provisional_bylines=sum(int(r['provisional_bylines']) for r in scopes),
        edges=edges,conflict_counts=conflicts,public_outcomes=outcomes,
        pilot_cases_rechecked=len(pilot),pilot_cases_with_source_route=sum(bool(x['final_target']) for x in pilot),
        cost=costs,bigquery_ai_calls=0)
    save(ROOT/'draft-summary.json',summary)
    save(ROOT/'replay-contract.json',dict(baseline=baseline['release_id'],draft=True,
         redirect_archive_digest=digest(ROOT/'profile-route-draft.jsonl.gz'),
         assignment_archive_digest=digest(ROOT/'assignment-correction-draft.jsonl.gz'),
         raw_source_immutable=True,updates_apply_on=['w','source_updated_at_us','k'],
         redirects='Add one mapping per retired live reference and preserve the previous redirect registry.',
         final_explanation='Use the archived exact-byline explanation for a position that moved or received an account correction. Preserve the existing explanation for other bylines.',
         orcid='Apply verified corrections only to the effective ORCID of the exact byline. Retain the original raw value and all independently supported multiple accounts.'))
    print(summary,flush=True)


if __name__=='__main__':
    main()
