"""Generate both private decision reports from the frozen redirect recheck."""
from collections import defaultdict
import os

from .extract import RATE, TIB, check
from .publish_2026 import digest, query, read
from .publish_competing_profiles import DEST
from .publish_profiles import entries
from .publish_replay import write_sql
from .recheck_seed_affiliation import ROOT, RELEASE_REF, pins
from .scope_reconciliation import save
from .seed_affiliation_rejected_examples import BASE, metadata_sql, papers_sql, profiles_sql
from .seed_affiliation_rejected_html import candidate_section
from .seed_affiliation_review_examples import affiliations_sql
from .seed_affiliation_review_html import NAME_OPERATIONS, e, external, item_list, key, paper_line, write_report

OUT=ROOT/'review'
OUTCOMES={
    'approved_draft':'The proposal still qualifies for the surviving profile.',
    'already_assigned_to_survivor':'The published release already shows this byline on the surviving profile.',
    'published_source_hold':'The published incoming authorship is on hold.',
    'published_assignment_changed':'The published incoming assignment differs from the original standalone reference.',
    'protected_work_version':'The incoming or supporting work has a protected historical version.',
    'witness_reference_changed':'The supporting byline does not belong to the surviving profile in the current release.',
    'published_witness_hold':'The supporting authorship could not serve as an unheld grouped witness.',
    'published_profile_hold':'The surviving profile is on hold.',
    'survivor_membership_hold':'A current membership of the surviving profile is protected.',
    'work_already_in_survivor':'The surviving profile already has an authorship on this work.',
    'doi_already_in_survivor':'The surviving profile already has an authorship on this DOI.',
    'competing_incoming_positions_on_work':'More than one proposed byline on this work would attach to the same survivor.',
    'competing_incoming_positions_on_doi':'More than one proposed byline for this DOI would attach to the same survivor.',
}


def raw_names_sql(requested,raw_core):
    return requested.rstrip()+f""", focal AS (
 SELECT case_id,'incoming' AS role,work_id,author_offset FROM incoming
 UNION ALL SELECT case_id,'supporting',peer.work_id,peer.author_offset FROM requested
)
SELECT f.case_id,f.role,r.authors[OFFSET(f.author_offset)].name AS raw_name,
       r.authors[OFFSET(f.author_offset)].account AS raw_orcid
FROM focal f JOIN `{raw_core}` r ON f.work_id=CONCAT('https://openalex.org/W',CAST(r.w AS STRING))
ORDER BY f.case_id,f.role
"""


def existing_positions_sql(requested,raw_core):
    return requested.rstrip()+f""", relevant AS (
 SELECT i.case_id,i.work_id,i.source_updated_at,i.author_offset,r.profile_ref
 FROM incoming i JOIN requested r USING(case_id)
)
SELECT i.case_id,a.author_offset,a.reason_code,
       r.authors[OFFSET(a.author_offset)].name AS raw_name
FROM relevant i JOIN `{BASE}.authorship_assignments` a USING(work_id,source_updated_at,profile_ref)
JOIN `{raw_core}` r ON i.work_id=CONCAT('https://openalex.org/W',CAST(r.w AS STRING))
WHERE a.author_offset!=i.author_offset
ORDER BY i.case_id,a.author_offset
"""


def render_case(case,profile,raw,incoming,peer,recent,affiliations,existing_positions):
    accepted=case['accepted'] is True or case['accepted']=='true'
    raw_author=raw['incoming']['raw_name']
    raw_orcid=raw['incoming']['raw_orcid']
    label='Proposed attachment' if accepted else ('Already assigned' if case['decision']=='already_assigned_to_survivor'
                                                   else 'Kept current assignment')
    reason=e(OUTCOMES[case['decision']])
    if accepted:
        reason+=' '+e(case['support_explanation'])
    redirected=(f'<p class="ref"><span>Original candidate reference</span><code>{e(case["original_candidate_ref"])}</code></p>'
                if case['original_candidate_ref']!=case['final_ref'] else '')
    positions=''.join(f'<li>Position {int(p["author_offset"])+1} · {e(p["raw_name"])} · {e(p["reason_code"])}</li>'
                      for p in existing_positions)
    collision=(f'<h3>Published positions on this paper already in the profile</h3><ul>{positions}</ul>'
               if positions else '')
    candidate=dict(profile_ref=case['final_ref'],peer_name=raw['supporting']['raw_name'])
    panel=candidate_section(candidate,profile,recent,peer,affiliations,NAME_OPERATIONS[case['name_operation']])
    title=incoming.get('title') or incoming['work_id']
    search=' '.join((title,raw_author or '',profile['canonical_name'] or '',label,OUTCOMES[case['decision']],
                     *affiliations[key(incoming)])).casefold()
    identifier=f'A{case["openalex_author_number"]}'
    return f"""
<details class="case" data-search="{e(search)}">
  <summary><div><strong>{e(title)}</strong><span>{e(raw_author)} · {e(case['publication_year'])}</span></div>
    <div class="summary-profile"><span>{e(label)}</span><strong>{e(profile['canonical_name'])}</strong></div></summary>
  <div class="card-content">
    <section><h2>Incoming work</h2>{paper_line(incoming)}
      <p>Raw author · {e(raw_author)} · Byline position {int(case['author_offset'])+1}</p>
      <p>Raw ORCID · {e(raw_orcid or 'Missing')}</p>
      <p>OpenAlex author ID · {external('https://openalex.org/'+identifier,identifier)}</p>
      <h3>Raw affiliations on this byline</h3>{item_list(affiliations[key(incoming)])}
    </section>
    <section><h2>Recheck decision</h2><p>{reason}</p>{redirected}{collision}
      <p class="ref"><span>Published incoming reference</span><code>{e(case['published_source_ref'])}</code></p>
      <p class="ref"><span>{'Proposed profile reference' if accepted else 'Reference kept after this recheck'}</span>
        <code>{e(case['final_ref'] if accepted else case['published_source_ref'])}</code></p>
    </section>
    {panel}
  </div>
</details>
"""


def reports():
    (OUT/'results').mkdir(mode=0o700,parents=True,exist_ok=True)
    (OUT/'publication-ledger.jsonl').touch(exist_ok=True)
    summary=read(ROOT/'summary.json')
    accrued=read(ROOT/'cost-summary.json')
    before=pins()
    check(before==read(ROOT/'inputs-after.json'),'Published source changed after the recheck')
    saved=entries(OUT)
    raw_core=read(ROOT/'temporary-inputs.json')['raw_core']
    cases=read(ROOT/'results/21review_sample.json')
    for case in cases:
        case['candidates']=[dict(profile_ref=case['final_ref'],**{
            k:case[k] for k in ('peer_work_id','peer_source_updated_at','peer_author_offset')})]
    requested=metadata_sql(cases)
    extra=(raw_core,)

    def fetch(stage,sql):
        path=write_sql(OUT,stage,sql.replace(BASE,RELEASE_REF))
        output=OUT/'results'/f'{stage}.json'
        if output.exists():
            check(any(x['event']=='query_actual' and x['stage']==stage and not x.get('error') for x in saved)
                  and any(x['event']=='query_plan' and x['stage']==stage and x['query_hash']==digest(path)
                          for x in saved),'Saved review query differs from its receipt')
            return read(output)
        return query(OUT,stage,path,destination=DEST,prior=accrued['cumulative_estimated_usd'],extra_reads=extra)

    profiles={p['profile_ref']:p for p in fetch('profiles',profiles_sql(requested))}
    papers=fetch('papers',papers_sql(requested))
    affiliations={key(r):r['affiliations'] for r in fetch('affiliations',affiliations_sql(papers))}
    raw=defaultdict(dict)
    for record in fetch('raw_byline',raw_names_sql(requested,raw_core)):
        raw[record['case_id']][record['role']]=record
    work_collisions=[c for c in cases if c['decision']=='work_already_in_survivor']
    existing=defaultdict(list)
    if work_collisions:
        for record in fetch('existing_work_positions',existing_positions_sql(metadata_sql(work_collisions),raw_core)):
            existing[record['case_id']].append(record)
        check(set(existing)=={c['case_id'] for c in work_collisions},'A known work collision has no published position')
    per_case=defaultdict(dict)
    recent=defaultdict(list)
    for p in papers:
        if p['role']=='recent':
            recent[p['profile_ref']].append(p)
        else:
            per_case[p['case_id']][p['role']]=p
    check(set(profiles)=={c['final_ref'] for c in cases} and set(affiliations)=={key(p) for p in papers},
          'Sample profile or affiliation keys do not reconcile')
    adds,rejects=[],[]
    for case in cases:
        cid=case['case_id']
        papers_for_case=per_case[cid]
        check(set(raw[cid])==set(papers_for_case)=={'incoming','supporting'}
              and key(papers_for_case['incoming'])==key(case)
              and key(papers_for_case['supporting'])==(case['peer_work_id'],case['peer_source_updated_at'],
                                                       int(case['peer_author_offset'])),
              'Report paper or raw byline differs from its exact sampled occurrence')
        rendered=render_case(case,profiles[case['final_ref']],raw[cid],papers_for_case['incoming'],
                             papers_for_case['supporting'],recent[case['final_ref']],affiliations,existing[cid])
        (adds if case['accepted'] in (True,'true') else rejects).append(rendered)
    approved=summary['draft']['proposed']
    withheld=summary['evaluated']-approved
    check(len(adds)==min(100,approved) and len(rejects)==min(100,withheld),'Unexpected report example count')
    a=write_report(ROOT/'profile-additions.html','Attachments passing the redirect recheck',
                   f'{approved:,} proposed attachments. Examples are stratified by year and redirect use.',adds)
    b=write_report(ROOT/'new-profiles-and-rejections.html','New profiles and declined attachments',
                   f'{withheld:,} original proposals stayed on their current assignments. This draft creates zero new profiles. '
                   'Examples cover decision reasons, publication years and redirect use.',rejects)
    check(pins()==before,'Review metadata changed during report lookups')
    billed=sum(x['billed_bytes'] for x in entries(OUT) if x['event']=='query_actual')
    cost=billed*RATE/TIB
    cumulative=accrued['cumulative_estimated_usd']+cost
    save(OUT/'cost-summary.json',dict(billed_bytes=billed,analysis_usd=cost,cumulative_estimated_usd=cumulative,
                                    remaining_usd=300-cumulative,vertex_ai_calls=0))
    save(ROOT/'review-reports.json',dict(
        profile_additions=dict(path=a.name,examples=len(adds),outcomes=approved),
        new_profiles_and_rejections=dict(path=b.name,examples=len(rejects),outcomes=withheld,new_profiles=0),
        cumulative_estimated_usd=cumulative,remaining_usd=300-cumulative))
    print(read(ROOT/'review-reports.json'),flush=True)


if __name__=='__main__':
    os.umask(0o077)
    reports()
