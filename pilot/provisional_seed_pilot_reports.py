"""Generate the private positive and rejection reports for the provisional-ID pilot."""
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import json
import os

from .competing_profile_reports import profile_panel
from .established_subset_reports import card
from .extract import RATE, TIB, check
from .provisional_seed_pilot import prepare
from .provisional_seed_pilot_extract import BASELINE, ROOT
from .publish_2026 import read
from .scope_reconciliation import save
from .seed_affiliation_review_html import e,external,write_report

REASONS = {
    'membership_extends_outside_sampled_seed':'The provisional profile also has works outside this sampled OpenAlex ID',
    'held_or_repeated_byline':'A held or repeated author position blocks the group',
    'conflicting_valid_orcids':'The profiles contain distinct valid raw ORCIDs',
    'same_work_or_doi':'The profiles contain two positions on the same work or the same DOI',
    'incompatible_full_names':'The profiles contain incompatible fuller names',
    'name_alignment_insufficient':'The observed names did not align as compatible full names',
    'no_shared_affiliation_or_distinctive_coauthor':'The selected works supplied neither shared affiliation nor a distinctive shared coauthor',
    'component_search_limit':'The candidate component exceeded the bounded group search',
    'tied_or_competing_supported_subsets':'Competing groups had overlapping or equally supported memberships',
}


def papers(profiles,refs,survivor=None):
    panels = []
    for ref in dict.fromkeys(refs):
        rows = profiles[ref]
        most_recent = max(rows,key=lambda r:(r.get('publication_date') or '',r['work_id']))
        aliases = sorted({r['raw_name'] for r in rows if r['raw_name'] and r['raw_name']!=most_recent['raw_name']})
        profile = dict(profile_ref=ref,canonical_name=most_recent['raw_name'] or 'Unknown author',
                       orcid=None,works=most_recent['profile_size'],first_year=min(r['publication_year'] for r in rows),
                       last_year=max(r['publication_year'] for r in rows),
                       aliases_json=json.dumps([dict(name=a) for a in aliases]))
        panel=profile_panel(profile,rows,survivor)
        if profile['works']!=len(rows):
            panel=panel.replace('</section>',f'<p class="muted">{len(rows)} works in the sampled OpenAlex ID. Dates and affiliations summarize those works.</p></section>')
        panels.append(panel)
    return ''.join(panels)


def evidence(proof):
    if not proof:
        return '<p>See the relevant group safeguard and the observed profile histories.</p>'
    chunks = [f'<p>Name comparison · {e(proof["name_operation"].replace("_"," "))}</p>']
    for side in ('left','right'):
        r=proof[side]
        chunks.append(f'<p>{external(r["work_id"],r["title"] or r["work_id"])} · {e(r["raw_name"])} · '
                      f'{e(r["source_updated_at"])} · byline offset {r["author_offset"]}</p>')
    aff=proof['affiliation']
    if aff:
        chunks.append(f'<p>Raw affiliations on the two supporting bylines</p><ul><li>{e(aff["left"])}</li>'
                      f'<li>{e(aff["right"])}</li></ul>')
        if aff.get('phrase'):
            chunks.append(f'<p>Matching institutional phrase · {e(aff["phrase"])}</p>')
    colleague=proof['collaborator']
    if colleague:
        suffix=f' · {colleague["frequency"]} occurrences in the eligible corpus' if 'frequency' in colleague else ''
        chunks.append(f'<p>Shared distinctive coauthor · {e(colleague["left"])} / {e(colleague["right"])}'
                      f'{e(suffix)}</p>')
    return ''.join(chunks)


def sample(items,category,key):
    strata=defaultdict(list)
    for item in items:
        strata[category(item)].append(item)
    ordered=[sorted(rows,key=lambda row:sha256(key(row).encode()).hexdigest()) for _,rows in sorted(strata.items())]
    examples=[]
    for rank in range(100):
        for rows in ordered:
            if rank<len(rows) and len(examples)<100:
                examples.append(rows[rank])
        if len(examples)>=100 or rank>=max((len(rows)-1 for rows in ordered),default=0):
            break
    return examples


def render():
    score=read(ROOT/'score.json')
    decisions=read(ROOT/'decisions.json')
    precision=read(ROOT/'precision-summary-expanded.json')
    labels={r['previous_ref']:r for r in read(ROOT/'precision-cases-expanded.json')}
    profiles=defaultdict(list)
    indices={}
    for raw in read(ROOT/'results/23export.json'):
        r=prepare(raw)
        profiles[r['profile_ref']].append(r)
        indices[r['work_id'],r['source_updated_at'],r['author_offset']]=r
    moves=[(d,m) for d in decisions for m in d['moves']]
    changes={m['previous_ref']:m['profile_ref'] for _,m in moves}
    declined=[(d,p) for d in decisions for p in d['pair_results']
              if changes.get(p['left'],p['left'])!=changes.get(p['right'],p['right'])]
    pos=[]
    confirmed=[item for item in moves if labels.get(item[1]['previous_ref'],{}).get('witness_confirmed')]
    featured={item[1]['previous_ref'] for item in confirmed}
    pool=[item for item in moves if item[1]['previous_ref'] not in featured]
    positive=(confirmed+sample(pool,lambda item:(item[0]['size_band'],item[0]['has_account']),
                               lambda item:item[1]['previous_ref']))[:100]
    for d,move in positive:
        ref,target=move['previous_ref'],move['profile_ref']
        witness=next(r for r in profiles[ref] if any(r['work_id']==move['proof'][s]['work_id']
                      and r['author_offset']==move['proof'][s]['author_offset'] for s in ('left','right')))
        details=(f'<p>OpenAlex author ID A{d["seed"]} · {len(move["positions"])} bylines proposed for transfer.</p>'
                 f'<p class="ref"><span>Retired provisional reference</span><code>{e(ref)}</code></p>'
                 f'<p class="ref"><span>Surviving provisional reference</span><code>{e(target)}</code></p>')
        label=labels.get(ref)
        if label:
            wording=('Owner-attributed DOI evidence covers all works in both profiles.'
                     if label['whole_profile_confirmed'] else
                     'Owner-attributed DOI evidence confirms the two supporting works.'
                     if label['witness_confirmed'] else
                     'This independent ORCID check left the proposal unverified.')
            links=' · '.join(external(source,'ORCID evidence') for source in label['proof_sources'])
            details+=f'<p>{e(wording)} {links}</p>'
        pos.append(card(witness,'Provisional profile merge proposed',move['explanation'],
                        papers(profiles,(target,ref),target),evidence(move['proof']),details))
    reasons=Counter()
    for _,pair in declined:
        reason=pair['decline_reason']
        pair['report_reason']=reason
        reasons[reason]+=1
    recorded=Counter()
    for block in decisions:
        recorded.update(block['declined_pairs'])
    check(reasons==recorded,'Rendered rejection reasons disagree with scored outcomes')
    neg=[]
    negative=sample(declined,lambda item:item[1]['report_reason'],lambda item:item[1]['left']+'|'+item[1]['right'])
    for d,pair in negative:
        a,b=pair['left'],pair['right']
        row=max(profiles[a],key=lambda r:(r.get('publication_date') or '',r['work_id']))
        details=(f'<p>OpenAlex author ID A{d["seed"]} · {d["profiles"]} candidate profiles in this block.</p>'
                 f'<p class="ref"><span>Final draft reference for this byline</span>'
                 f'<code>{e(changes.get(a,a))}</code></p>'
                 f'<p class="ref"><span>Final draft reference for the compared profile</span>'
                 f'<code>{e(changes.get(b,b))}</code></p>')
        neg.append(card(row,'Candidate pair kept separate',REASONS[pair['report_reason']],
                        papers(profiles,(a,b)),evidence(pair['proof']),details))
    write_report(ROOT/'profile-additions.html','Proposed provisional profile additions',
                 f'{score["groups"]:,} provisional merge groups, {score["retired_profiles"]:,} proposed redirects, '
                 f'{score["moved_bylines"]:,} bylines proposed to move. Examples are sampled across OpenAlex '
                 'ID block size and presence of a raw account, with independently corroborated examples first.',pos)
    write_report(ROOT/'new-profiles-and-rejections.html','New profiles and declined provisional merges',
                 f'Zero new profiles. {len(declined):,} candidate profile-pair comparisons stayed separate in '
                 'the draft. Examples are sampled across rejection reasons. Other proposals in the same block '
                 'may form supported subsets.',neg)
    bylines=[indices[p['work_id'],p['source_updated_at'],p['author_offset']]
             for _,move in moves for p in move['positions']]
    prior=read(BASELINE/'cost-summary.json')['cumulative_estimated_usd']
    storage=read(ROOT/'temporary-storage.json')['estimated_usd_through_expiry']
    with (ROOT/'cost-ledger.csv').open() as stream:
        completed=[row for row in csv.DictReader(stream) if row['status'] in {'done','error'}]
    billed=sum(int(row['billed'] or 0) for row in completed)
    analysis=billed*RATE/TIB
    cost=dict(billed_bytes=billed,bigquery_jobs=len(completed),query_errors=sum(r['status']=='error' for r in completed),
              analysis_usd=analysis,temporary_storage_upper_usd=storage,incremental_estimated_usd=analysis+storage,
              cumulative_estimated_usd=prior+analysis+storage,remaining_usd=150-prior-analysis-storage,
              vertex_ai_calls=0)
    check(cost['remaining_usd']>0,'Budget exceeded')
    result=dict(state='pilot_audited_unpublished',**score,precision=precision,cost=cost,rejected_pair_reasons=dict(reasons),
                moved_blank_raw_orcid_bylines=sum(not row['raw_orcid'] for row in bylines),
                reports=[dict(path='profile-additions.html',examples=len(pos)),
                         dict(path='new-profiles-and-rejections.html',examples=len(neg))])
    save(ROOT/'cost-summary.json',cost)
    save(ROOT/'review-reports.json',result)
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    os.umask(0o077)
    render()
