"""Render both private review reports for the competing-profile pilot."""
import argparse
from collections import defaultdict
import json
import os
from pathlib import Path

from .competing_profile_evidence import ROOT
from .competing_profile_merge import validation_panel
from .extract import check
from .publish_2026 import read
from .scope_reconciliation import save
from .seed_affiliation_review_html import e,external,item_list,paper_line,write_report

REASONS = {
    'protected_membership_or_repeated_name':'Protected historical attribution or a repeated compatible byline name',
    'conflicting_valid_orcids':'Different valid ORCIDs',
    'work_or_doi_overlap':'Two distinct bylines on the same work or records of the same DOI',
    'incompatible_observed_name_forms':'Conflicting fuller names already assigned to these profiles',
    'no_exact_specific_topic_on_corroborating_works':'No qualifying topic overlap on the works that corroborated name and affiliation',
    'no_compatible_name_and_exact_raw_affiliation':'No pair of works supported both name and raw affiliation',
    'compatible_name_affiliation_and_exact_topic':'Compatible names, matching raw affiliation and shared specific topic',
    'compatible_name_affiliation_and_broader_topic':'Compatible names, matching raw affiliation and related research topics',
}


def profile_panel(profile, rows, survivor):
    rows = sorted(rows,key=lambda r: (r['publication_date'] or '',r['work_id']),reverse=True)
    papers = ''.join(f'<li>{paper_line(r)}</li>' for r in rows[:5])
    observed_affiliations = defaultdict(list)
    for row in rows[:5]:
        for affiliation in row['affiliations']:
            observed_affiliations[affiliation].append(row)
    affiliations = ''.join(
        f'<li>{e(value)}<br><span class="muted">Observed on</span> '+
        ' · '.join(external(row['work_id'],row.get('title') or row['work_id']) for row in observed)+
        '</li>' for value,observed in observed_affiliations.items())
    affiliation_list = f'<ul>{affiliations}</ul>' if affiliations else item_list([])
    ref=profile['profile_ref']
    account=profile.get('orcid')
    display=external('https://orcid.org/'+account,account) if account else 'No ORCID recorded'
    kind='Surviving profile' if ref==survivor else 'Existing candidate'
    aliases = [a['name'] for a in json.loads(profile.get('aliases_json') or '[]') if a.get('name')
               and a['name']!=profile['canonical_name']]
    alias_line=f'<p class="muted">Other recorded names · {e(", ".join(aliases[:5]))}</p>' if aliases else ''
    return f"""
<section class="candidate">
  <h2>{kind} · {e(profile['canonical_name'])}</h2>
  <p>{display} · {int(profile['works']):,} works · {e(profile['first_year'])}–{e(profile['last_year'])}</p>
  {alias_line}
  <p class="ref"><span>Existing reference</span><code>{e(ref)}</code></p>
  <h3>Raw affiliations on recent works</h3>{affiliation_list}
  <h3>Up to five recent works</h3><ol>{papers}</ol>
</section>
"""


def candidate_evidence(pair):
    reasons=', '.join(REASONS[r] for r in pair['reasons'])
    evidence=pair.get('evidence')
    details=''
    if evidence:
        left,right=evidence['left'],evidence['right']
        topic=evidence['topic']
        shared=f'<p>Research topic · {e(topic)}</p>' if topic else ''
        details=f"""
          {shared}
          <dl><dt>First work</dt><dd>{external(left['work_id'],left.get('title') or left['work_id'])}</dd>
          <dt>Its raw byline</dt><dd>{e(left['raw_name'])} · {e(evidence['left_affiliation'])}</dd>
          <dt>Second work</dt><dd>{external(right['work_id'],right.get('title') or right['work_id'])}</dd>
          <dt>Its raw byline</dt><dd>{e(right['raw_name'])} · {e(evidence['right_affiliation'])}</dd></dl>
        """
        basis=evidence.get('topic_basis',{})
        if basis.get('theme'):
            citations=' · '.join(external(url,f'Subject reference {i}') for i,url in enumerate(basis['sources'],1))
            details+=f'<p>Research theme · {e(basis["theme"])}. Matched terms · {e(basis["left_term"])} and {e(basis["right_term"])}.</p><p>{citations}</p>'
        elif basis.get('subfield_id'):
            details+=f'<p>Shared {external(basis["subfield_id"],"OpenAlex research subfield")} · {e(basis["left_topic"])} and {e(basis["right_topic"])}.</p>'
        elif basis.get('topic_id') and evidence.get('topic_operation')=='shared_ranked_topic':
            details+=f'<p>Shared {external(basis["topic_id"],"ranked OpenAlex topic")}.</p>'
    if pair.get('protected_memberships'):
        protected=[external(w['work_id'],w.get('title') or w['work_id']) for w in pair['protected_memberships']]
        details+='<p>Works triggering a safeguard · '+', '.join(protected)+'</p>'
    return f'<div><p>{e(reasons)}</p>{details}</div>'


def live_card(item,decision,label,rows,history):
    incoming=next(r for r in rows if r['role']=='incoming')
    refs=defaultdict(list)
    for row in rows:
        if row['role']=='member':
            refs[row['profile_ref']].append(row)
    survivor=decision.get('survivor')
    status=('Merged and appended' if decision['incoming_appended'] else
            'Merged, incoming kept separate' if survivor else 'Kept separate')
    title=incoming['title'] or incoming['work_id']
    panels=''.join(profile_panel(p['profile'],refs[p['profile']['profile_ref']],survivor) for p in item['profiles'])
    pairs=''.join(candidate_evidence(pair) for pair in decision['profile_pairs'])
    redirect=''.join(f'<li><code>{e(x["old_ref"])}</code> → <code>{e(x["new_ref"])}</code></li>'
                     for x in decision['redirects'])
    redirect_section=f'<h3>Draft reference redirects</h3><ul>{redirect}</ul>' if redirect else ''
    institution=bool(label['bibliography'])
    truth = (external(label['source'],'Institutional author profile' if institution else 'Owner-attributed ORCID works')
             if label['source'] else 'No independent ORCID work record available')
    if institution:
        truth += ' · ' + ' · '.join(external(url,doi) for doi,url in label['bibliography'].items())
    profile_count=sum(bool(v) for v in label['profile_bindings'].values())
    target_status=('The independent record includes the incoming work and its byline aligned uniquely'
                   if label['verified_incoming_match'] else 'Incoming identity remained unverified by the public ORCID work list')
    identity_section = (f'<p>{e(label["assessment"])}</p>' if label.get('assessment') else
                        f'<p>{truth}. Profiles with a uniquely aligned identity witness · {profile_count} of {len(refs)}.</p>'
                        f'<p>{e(target_status)}</p>')
    proof = decision.get('incoming_evidence')
    seed=item.get('case',{}).get('openalex_author_number')
    raw_orcid=incoming.get('raw_orcid')
    raw_details=f'<p>Raw ORCID · {e(raw_orcid or "Missing")}</p>'
    if seed is not None:
        raw_details+=f'<p>Raw OpenAlex author ID · {e(seed)}</p>'
    attachment = (f'<p>Attachment witness · {external(proof["right"]["work_id"],proof["right"]["title"] or proof["right"]["work_id"])}</p>'
                  if proof else '')
    checked={r['work_id'] for r in rows}
    clearances=[r for r in history if r['cleared'] and r['work']['work_id'] in checked]
    history_note=(f'<p>Earlier versions were checked for {len(clearances)} flagged works. The focal byline, '
                  'ORCID evidence and affiliations agreed across versions.</p>' if clearances else '')
    return f"""
<details class="case" data-search="{e((title+' '+incoming['raw_name']+' '+status).lower())}">
  <summary>
    <div><strong>{e(title)}</strong><span>{e(incoming['raw_name'])} · {e(incoming['publication_year'])}</span></div>
    <div class="summary-profile"><span>Pilot decision</span><strong>{e(status)}</strong></div>
  </summary>
  <div class="card-content">
    <section>
      <h2>Incoming work</h2>{paper_line(incoming)}
      <p>Raw author · {e(incoming['raw_name'])}</p>{raw_details}{item_list(incoming['affiliations'])}
    </section>
    <section>
      <h2>Final draft explanation</h2><p>{e(decision['explanation'])}</p>{attachment}
      <p class="ref"><span>Incoming authorship reference after the draft</span><code>{e(decision['incoming_final_ref'])}</code></p>
      {redirect_section}
    </section>
    {panels}
    <section class="evidence">
      <h2>Profile comparison</h2>{pairs}{history_note}
    </section>
    <section class="evidence">
      <h2>Independent identity evidence</h2>
      {identity_section}
    </section>
  </div>
</details>
"""


def control_card(control):
    rows=control['works']
    title=rows[0].get('title') or rows[0]['work_id']
    prior=''.join(f'<li>Position {int(row["author_offset"])+1} · {e(row["raw_name"])} · {e(row["raw_orcid"])} · '
                  f'{e(row["profile_state"])}<br><code>{e(row["profile_ref"])}</code></li>' for row in rows)
    reasons='. '.join(REASONS[r] for r in control['verdict']['reasons'])
    preserved=control.get('both_baseline_positions_held',True)
    status='Held positions preserved' if preserved else 'Distinct references preserved'
    sources=' · '.join(external(url,f'Public ORCID works {i}') for i,url in enumerate(control.get('sources',[]),1))
    joint=' · '.join(external('https://doi.org/'+d,d) for d in control.get('joint_distinct_dois',[]))
    evidence=f'<p>Independent evidence · {sources}</p><p>Joint DOIs · {joint}</p>' if sources else ''
    return f"""
<details class="case" data-search="{e(('negative control '+rows[0]['raw_name']+' '+status).lower())}">
  <summary><div><strong>{e(title)}</strong><span>Independently corroborated same-name coauthors</span></div>
  <div class="summary-profile"><span>Independent negative control</span><strong>{e(status)}</strong></div></summary>
  <div class="card-content">
    <section><h2>Two existing author positions</h2>{paper_line(rows[0])}<ul>{prior}</ul></section>
    <section><h2>Why they stayed separate</h2><p>{e(reasons)}</p>{evidence}</section>
  </div>
</details>
"""


def render(run=ROOT, *, selected=None, groups=None):
    if selected is None:
        selected,groups=validation_panel()
    panel={p['case']['case_id']:p for p in selected}
    labels={l['case_id']:l for l in read(run/'independent-labels.json')}
    summary=read(run/'summary.json')
    decisions=read(run/'draft-decisions.json')
    controls=read(run/'negative-controls.json')
    historical=run/'historical-guard-review.json'
    history=read(historical) if historical.exists() else []
    positives=[]
    exceptions=[]
    for decision in decisions:
        case=decision['case_id']
        card=live_card(panel[case],decision,labels[case],groups[case],history)
        (positives if decision['incoming_appended'] else exceptions).append(card)
    exceptions+=list(map(control_card,controls))
    check(len(positives)==summary['appended'] and len(positives)+len(exceptions)==len(decisions)+len(controls),
          'The review pair does not cover the validation panel')
    added=write_report(run/'profile-additions.html','Draft merges with incoming attachments',
                       'Private pilot decisions with separate evidence for the profile merge and the incoming attachment.',positives)
    held=write_report(run/'new-profiles-and-rejections.html','New profiles, rejected proposals and hold control',
                      'Private pilot decisions. This pilot created zero new profiles.',exceptions)
    cost=read(run/('name-variant/cost-summary.json' if (run/'name-variant/cost-summary.json').exists()
                   else 'cost-summary.json'))
    save(run/'review-reports.json',dict(state=summary['state'],
         profile_additions=dict(path=added.name,examples=len(positives),outcomes=summary['appended']),
         new_profiles_and_rejections=dict(path=held.name,examples=len(exceptions),new_profiles=0,
                                          unresolved_live_cases=len(decisions)-len(positives),hold_controls=len(controls)),
         cumulative_estimated_usd=cost['cumulative_estimated_usd'],remaining_usd=cost['remaining_usd']))
    return read(run/'review-reports.json')


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',type=Path,default=ROOT)
    args=parser.parse_args()
    print(json.dumps(render(args.run),indent=2))
