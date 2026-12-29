"""Render the verified review lookups as an offline, searchable HTML report."""
from collections import defaultdict
from html import escape
import json
from pathlib import Path
from urllib.parse import quote

from .extract import check
from .publish_2026 import read
from .seed_affiliation_review_examples import REVIEW

NAME_OPERATIONS = {
    'normalized_full_name': 'Exact normalized full name',
    'equivalent_name_tokens': 'Equivalent name tokens',
    'initials_or_omitted_tokens': 'Compatible initials or omitted name parts',
}


def e(value):
    return escape(str(value if value is not None else ''))


def external(url,label):
    return f'<a href="{e(url)}" target="_blank" rel="noopener noreferrer">{e(label)}</a>'


def key(row):
    return row['work_id'],row['source_updated_at'],int(row['author_offset'])


def item_list(values):
    return '<ul>'+''.join(f'<li>{e(value)}</li>' for value in values)+'</ul>' if values else '<p class="muted">No raw affiliation recorded.</p>'


def paper_line(paper):
    title=paper.get('title') or paper['work_id'].rsplit('/',1)[-1]
    metadata=' · '.join(v for v in (paper.get('publication_date'),paper.get('venue')) if v)
    doi=paper.get('doi')
    doi_link = ''
    if doi:
        identifier=doi.removeprefix('https://doi.org/').removeprefix('http://doi.org/')
        if identifier.startswith('10.'):
            doi_link=' · '+external('https://doi.org/'+quote(identifier,safe='/'),identifier)
    return (f'<p class="paper">{external(paper["work_id"],title)}</p>'
            f'<p class="muted compact">{e(metadata)}{doi_link}</p>')


def card(example,profile,papers,affiliations):
    incoming = papers['incoming'][0]
    peer = papers['supporting'][0]
    recent = papers['recent']
    incoming_aff = affiliations[key(incoming)]
    orcid = profile.get('orcid')
    orcid_display = external('https://orcid.org/'+quote(orcid),orcid) if orcid else 'No ORCID recorded'
    aliases = [alias['name'] for alias in json.loads(profile.get('aliases_json') or '[]') if alias.get('name')]
    aliases = [name for name in dict.fromkeys(aliases) if name!=profile['canonical_name']]
    profile_affiliations = list(dict.fromkeys(
        aff for paper in (peer,*recent) for aff in affiliations[key(paper)]
    ))
    title = incoming.get('title') or incoming['work_id'].rsplit('/',1)[-1]
    search_text = ' '.join((title,example['raw_name'],profile['canonical_name'] or '',
                            str(example['publication_year']),example['profile_ref'],str(example['openalex_author_number']),
                            NAME_OPERATIONS[example['name_operation']],*(profile_affiliations+incoming_aff)))
    recent_lines = ''.join(f'<li>{paper_line(paper)}</li>' for paper in recent)
    alias_display=f'<p class="muted">Other recorded names · {e(", ".join(aliases[:5]))}</p>' if aliases else ''
    date_range = '–'.join(dict.fromkeys(str(y) for y in (profile.get('first_year'),profile.get('last_year')) if y))
    author_id = f'A{example["openalex_author_number"]}'
    return f"""
<details class="case" data-search="{e(search_text.casefold())}">
  <summary>
    <div><strong>{e(title)}</strong><span>{e(example['raw_name'])} · {e(example['publication_year'])}</span></div>
    <div class="summary-profile"><span>Proposed profile</span><strong>{e(profile['canonical_name'])}</strong></div>
  </summary>
  <div class="card-content">
    <section>
      <h2>Incoming work</h2>
      {paper_line(incoming)}
      <dl>
        <dt>Raw author</dt><dd>{e(example['raw_name'])}</dd>
        <dt>Byline position</dt><dd>{int(example['author_offset'])+1}</dd>
        <dt>OpenAlex author ID</dt><dd>{external('https://openalex.org/'+author_id,author_id)}</dd>
      </dl>
      <h3>Raw affiliations on this byline</h3>
      {item_list(incoming_aff)}
    </section>
    <section>
      <h2>Proposed profile</h2>
      <p class="paper">{e(profile['canonical_name'])}</p>
      <p>{orcid_display} <span aria-hidden="true">·</span> {int(profile['works']):,} works · {e(date_range)}</p>
      {alias_display}
      <p class="ref"><span>Profile reference</span><code>{e(profile['profile_ref'])}</code></p>
      <h3>Observed affiliations on the supporting and recent works</h3>
      {item_list(profile_affiliations)}
    </section>
    <section class="evidence">
      <h2>Why this match was proposed</h2>
      <p>{e(example['explanation'])}</p>
      <p class="muted compact">{e(NAME_OPERATIONS[example['name_operation']])}</p>
      <h3>Supporting work already on the profile</h3>
      {paper_line(peer)}
      <dl>
        <dt>Raw author</dt><dd>{e(example['peer_raw_name'])}</dd>
        <dt>Incoming matched affiliation</dt><dd>{e(example['raw_affiliation'])}</dd>
        <dt>Supporting matched affiliation</dt><dd>{e(example['peer_raw_affiliation'])}</dd>
      </dl>
    </section>
    <section class="recent">
      <h2>Up to five most recent works on the profile</h2>
      <ol>{recent_lines}</ol>
    </section>
  </div>
</details>
"""


def write_report(destination,title,description,cards):
    template = Path(__file__).with_name('seed_affiliation_review.html').read_text()
    html = (template.replace('<!-- REPORT TITLE -->',e(title))
            .replace('<!-- REPORT DESCRIPTION -->',e(description))
            .replace('<!-- REPORT COUNT -->',f'{len(cards)} examples')
            .replace('<!-- REVIEW CARDS -->',''.join(cards)))
    destination.write_text(html)
    return destination


def render(run=REVIEW):
    root = run/'100-examples'
    examples=read(root/'selection.json')['examples']
    profiles={r['profile_ref']:r for r in read(root/'results/profiles.json')}
    papers=defaultdict(lambda:defaultdict(list))
    for row in read(root/'results/papers.json'):
        papers[row['profile_ref']][row['role']].append(row)
    affiliations={key(r):r['affiliations'] for r in read(root/'results/affiliations.json')}
    check(len(examples)==len(profiles)==len(papers)<=100,'Incomplete examples or unexpected sample size')
    for r in examples:
        p = papers[r['profile_ref']]
        check(len(p['incoming'])==len(p['supporting'])==1 and 1<=len(p['recent'])<=5
              and key(p['incoming'][0])==key(r)
              and key(p['supporting'][0])==(r['peer_work_id'],r['peer_source_updated_at'],int(r['peer_author_offset'])),
              'Work details do not match the reviewed proposal')
    cards = [card(x,profiles[x['profile_ref']],papers[x['profile_ref']],affiliations) for x in examples]
    title = f'{len(cards)} proposed additions to existing profiles' if cards else 'Proposed additions to existing profiles'
    description = ('Examples from the unpublished rules-only pass. Profile details come from the published release. '
                   'Contact email strings in raw affiliations are redacted.' if cards else
                   'The run did not propose any additions to existing profiles.')
    return write_report(root/'review-100.html',title,description,cards)


if __name__=='__main__':
    print(render())
