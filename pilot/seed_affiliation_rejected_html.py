"""Render declined profile attachments with their actual candidate evidence."""
from collections import defaultdict
import json

from .extract import check
from .publish_2026 import read
from .seed_affiliation import ROOT as REVIEW
from .seed_affiliation_review_html import NAME_OPERATIONS, e, external, item_list, key, paper_line, write_report

GUARDS = {
    'work_already_in_profile':'The candidate profile already has an authorship on this work.',
    'doi_already_in_profile':'The candidate profile already has an authorship on this DOI.',
    'multiple_proposed_positions_per_work_or_doi':
        'More than one proposed author position on this work or DOI would attach to the same profile.',
}


def candidate_section(candidate,profile,recent,peer,affiliations,operation):
    orcid = profile.get('orcid')
    orcid_display = external('https://orcid.org/'+orcid,orcid) if orcid else 'No ORCID recorded'
    years = '–'.join(dict.fromkeys(str(y) for y in (profile.get('first_year'),profile.get('last_year')) if y))
    aliases = [a['name'] for a in json.loads(profile.get('aliases_json') or '[]') if a.get('name')
               and a['name']!=profile['canonical_name']]
    aliases = list(dict.fromkeys(aliases))[:5]
    observed = list(dict.fromkeys(aff for paper in (peer,*recent) for aff in affiliations[key(paper)]))
    latest=''.join(f'<li>{paper_line(paper)}</li>' for paper in recent)
    variants=f'<p class="muted">Other recorded names · {e(", ".join(aliases))}</p>' if aliases else ''
    return f"""
<section class="candidate">
  <h2>{e(profile['canonical_name'])}</h2>
  <p>{orcid_display} · {int(profile['works']):,} works · {e(years)}</p>
  {variants}
  <p class="ref"><span>Candidate profile reference</span><code>{e(candidate['profile_ref'])}</code></p>
  <h3>Supporting paper already on the profile</h3>
  {paper_line(peer)}
  <p class="muted compact">{e(operation)} · {e(candidate['peer_name'])}</p>
  <h3>Raw affiliations on the supporting byline</h3>
  {item_list(affiliations[key(peer)])}
  <h3>Observed affiliations on the supporting and recent bylines</h3>
  {item_list(observed)}
  <h3>Up to five most recent works on this profile</h3>
  <ol>{latest}</ol>
</section>
"""


def card(case,incoming,candidates,affiliations):
    total = int(case['candidate_count'])
    count = len(candidates)
    if case['reason_code']=='competing_profiles':
        label = 'Competing profiles'
        explanation = (f'{total} existing profiles passed the name and raw affiliation checks for this OpenAlex author ID. '
                       'The authorship kept its standalone profile because the rule required a unique candidate.')
    else:
        label = 'Work or DOI guard'
        check(case['guards'] and all(guard in GUARDS for guard in case['guards']),
              'The rejection record is missing its work or DOI guard')
        explanation = ' '.join(GUARDS[guard] for guard in case['guards'])
    entry = ' · '.join((case['raw_name'],str(case['publication_year'])))
    identifier = f'A{case["openalex_author_number"]}'
    title = incoming.get('title') or incoming['work_id'].rsplit('/',1)[-1]
    incoming_aff = affiliations[key(incoming)]
    search = ' '.join((title, entry, label, identifier, *incoming_aff,
                       *(p['canonical_name'] for _,p,_,_ in candidates))).lower()
    rendered = ''.join(candidate_section(c,p,recent,peer,affiliations,NAME_OPERATIONS[c['name_operation']])
                       for c,p,recent,peer in candidates)
    return f"""
<details class="case" data-search="{e(search)}">
  <summary>
    <div><strong>{e(title)}</strong><span>{e(entry)}</span></div>
    <div class="summary-profile"><span>Attachment declined</span><strong>{e(label)}</strong></div>
  </summary>
  <div class="card-content">
    <section>
      <h2>Incoming work</h2>
      {paper_line(incoming)}
      <dl>
        <dt>Raw author</dt><dd>{e(case['raw_name'])}</dd>
        <dt>Byline position</dt><dd>{int(case['author_offset'])+1}</dd>
        <dt>OpenAlex author ID</dt><dd>{external('https://openalex.org/'+identifier,identifier)}</dd>
      </dl>
      <h3>Raw affiliations on this byline</h3>
      {item_list(incoming_aff)}
    </section>
    <section>
      <h2>Why the attachment was declined</h2>
      <p>{e(explanation)}</p>
      <p class="ref"><span>Retained standalone profile reference</span><code>{e(case['retained_profile_ref'])}</code></p>
      <p class="muted">Showing {count} of {total} qualifying candidate profiles.</p>
    </section>
    {rendered}
  </div>
</details>
"""


def render(run=REVIEW):
    root = run/'100-rejected'
    cases = read(root/'results/selection.json')
    profiles = {r['profile_ref']:r for r in read(root/'results/profiles.json')}
    incoming, supporting, recent = {}, {}, defaultdict(list)
    for paper in read(root/'results/papers.json'):
        if paper['role']=='incoming':
            incoming[paper['case_id']] = paper
        elif paper['role']=='supporting':
            supporting[paper['case_id'],paper['profile_ref']] = paper
        else:
            recent[paper['profile_ref']].append(paper)
    affiliations = {key(r):r['affiliations'] for r in read(root/'results/affiliations.json')}
    cards = []
    for case in cases:
        candidates = []
        for candidate in case['candidates']:
            ref = candidate['profile_ref']
            peer = supporting[case['case_id'],ref]
            check(key(peer)==(candidate['peer_work_id'],candidate['peer_source_updated_at'],
                             int(candidate['peer_author_offset'])), 'Candidate support differs from tested work')
            candidates.append((candidate,profiles[ref],recent[ref],peer))
        paper = incoming[case['case_id']]
        check(key(paper)==key(case),'Incoming paper differs from the declined occurrence')
        cards.append(card(case,paper,candidates,affiliations))
    description = ('The unpublished pass tested attachments to existing profiles. These examples show actual '
                   'declined attachments and the candidate evidence available at the time. This run created '
                   'zero new profiles. Contact email strings in raw affiliations are redacted.')
    return write_report(root/'review-rejected-100.html',
                        f'{len(cards)} declined profile attachments' if cards else 'Declined profile attachments',
                        description if cards else 'This run produced no rejected attachments or new profile creations.',
                        cards)


if __name__=='__main__':
    print(render())
