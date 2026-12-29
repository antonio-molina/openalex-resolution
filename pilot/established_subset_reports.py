"""Render standard positive and rejection reports for the established-profile draft."""
from collections import Counter, defaultdict
import json
import os
import sqlite3

os.environ.setdefault('OPENALEX_COMPETING_RUN','reports/established-subsets-01')

from .competing_profile_reports import REASONS, candidate_evidence, profile_panel
from .competing_profile_scale_score import attach_archives, position
from .established_subsets import Evidence, ROOT, review_constraints
from .extract import check
from .publish_2026 import read
from .scope_reconciliation import save
from .seed_affiliation_review_html import e, item_list, paper_line, write_report

REASONS.update({
    'protected_membership_or_repeated_name':'Held membership or repeated compatible author name on one paper',
    'reviewed_separate':'Kept separate by review instruction',
    'candidate_search_limit':'Candidate set exceeded the bounded subset search',
    'tied_maximum_subsets':'More than one equally large supported subset',
    'partial_subset':'Other candidates lacked direct support for joining the accepted subset',
    'globally_unselected':'An overlapping set prevented a unique supported merge',
    'no_supported_subset':'No directly supported subset',
})


def card(row, label, explanation, panels, comparisons, details=''):
    name = row['raw_name']
    title = row.get('title') or row['work_id']
    search = ' '.join((title,name or '',label,explanation,panels,comparisons)).casefold()
    return f"""
<details class="case" data-search="{e(search)}">
 <summary>
  <div><strong>{e(title)}</strong><span>{e(name)} · {e(row.get('publication_year'))}</span></div>
  <div class="summary-profile"><span>Draft decision</span><strong>{e(label)}</strong></div>
 </summary>
 <div class="card-content">
  <section><h2>Work and original byline</h2>{paper_line(row)}
   <p>{e(name)} · raw ORCID {e(row.get('raw_orcid') or 'not recorded')} · byline offset {e(row['author_offset'])}</p>
   <p class="muted">Selected source version {e(row['source_updated_at'])}</p>{item_list(row['affiliations'])}
  </section>
  <section><h2>Final draft explanation</h2><p>{e(explanation)}</p>{details}</section>
  {panels}
  <section class="evidence"><h2>Comparison evidence</h2>{comparisons}</section>
 </div>
</details>
"""


def differences(evidence, refs, separate, include_supported=True):
    comparisons = []
    for i,left in enumerate(refs):
        for right in refs[i+1:]:
            a,b = sorted((left,right))
            pair = evidence.pair(a,b)
            if (a,b) in separate:
                pair = pair | {'reasons':['reviewed_separate',*pair['reasons']]}
            elif not include_supported and pair['state']=='compatible':
                continue
            pointers = []
            if proof:=pair.get('evidence'):
                for side in ('left','right'):
                    row = proof[side]
                    pointers.append(f'<li>{e(row["work_id"])} · {e(row["source_updated_at"])} '
                                    f'· byline offset {e(row["author_offset"])}</li>')
            comparisons.append(f'<p class="muted"><code>{e(a)}</code> and <code>{e(b)}</code></p>'
                               +candidate_evidence(pair)
                               +('<ul class="muted">'+''.join(pointers)+'</ul>' if pointers else ''))
    return ''.join(comparisons) or '<p>No conflicting displayed pair. Candidate profiles keep their current identities.</p>'


def profile_cards(evidence, refs, winner=None):
    return ''.join(profile_panel(*evidence.profile(ref)[:2],winner) for ref in refs)


def draft_group(db, evidence, winner, refs):
    ref = next(r for r in refs if r!=winner)
    _,rows,_,_ = evidence.profile(ref)
    row = max(rows,key=lambda a:(a.get('publication_date') or '',a['work_id']))
    proof = db.execute('SELECT evidence_json FROM redirects WHERE old_ref=?',(ref,)).fetchone()[0]
    projected = db.execute('SELECT works FROM groups WHERE profile_ref=?',(winner,)).fetchone()[0]
    details = (f'<p>Projected combined works {projected:,}. Displayed profiles {min(len(refs),6)} of {len(refs)}.</p>'
               f'<p class="ref"><span>Original established reference</span><code>{e(ref)}</code></p>'
               f'<p class="ref"><span>Proposed surviving reference</span><code>{e(winner)}</code></p>')
    displayed = [winner,ref,*[r for r in refs if r not in (winner,ref)]][:6]
    return card(row,'Profile merge proposed',json.loads(proof)['explanation'],
                profile_cards(evidence,displayed,winner),differences(evidence,displayed,set()),details)


def declined(evidence, w,k, ref, candidates, reason, separate, *, kan=None):
    refs = [row['profile_ref'] for row in json.loads(candidates)]
    incoming = position(w,k,ref,'provisional','',evidence.work(w))
    shown = refs[:6]
    if kan:
        why = ('Five profiles have direct support for the proposed merge. The sixth lacks qualifying topic '
               'support with four of the five and stays separate. This paper keeps its provisional reference.')
    else:
        why = f'{REASONS.get(reason,reason)}. The incoming paper keeps its provisional reference.'
    details = (f'<p>{len(refs)} candidates · {len(shown)} displayed.</p>'
               f'<p class="ref"><span>Retained byline reference</span><code>{e(ref)}</code></p>')
    if kan:
        details += (f'<p class="ref"><span>Established profile kept separate</span>'
                    f'<code>{e(kan["kept_separate"])}</code></p>')
    return card(incoming,'Sixth Kan Wang profile kept separate' if kan else 'Proposal declined',why,
                profile_cards(evidence,shown),differences(evidence,shown,separate, bool(kan)),details)


def render(db):
    attach_archives(db)
    evidence = Evidence(db)
    separate = review_constraints()
    accepted, rejected = [], []
    counts = dict(db.execute('SELECT reason,COUNT(*) FROM candidate_results GROUP BY reason'))
    groups = db.execute('SELECT COUNT(*) FROM groups').fetchone()[0]
    retired = db.execute('SELECT COUNT(*) FROM redirects').fetchone()[0]
    moved = db.execute('SELECT COUNT(*) FROM assignments').fetchone()[0]
    reviewed = read(ROOT/'review-constraints.json') if (ROOT/'review-constraints.json').exists() else []
    kan_audit = []
    shown_groups = set()
    for review in reviewed:
        w,k = map(int,review['case_id'].split(':'))
        source = db.execute('SELECT original_ref,candidates FROM contest_data.contests WHERE w=? AND k=?',(w,k)).fetchone()
        check(source is not None,'The reviewed Kan Wang contest is missing from the current cohort')
        excluded = review['kept_separate']
        expected = set(review['expected_subset'])
        redirects = dict(db.execute('SELECT old_ref,new_ref FROM redirects WHERE old_ref IN (%s)'
                                    % ','.join('?' for _ in expected), sorted(expected)))
        targets = {redirects.get(ref,ref) for ref in expected}
        check(len(targets)==1,'Reviewed five profiles did not converge')
        winner = targets.pop()
        members = json.loads(db.execute('SELECT members FROM groups WHERE profile_ref=?',(winner,)).fetchone()[0])
        check(expected<=set(members) and excluded not in members,'Reviewed sixth profile did not stay separate')
        check(db.execute('SELECT 1 FROM redirects WHERE old_ref=?',(excluded,)).fetchone() is None,
              'Reviewed sixth profile acquired a redirect')
        accepted.append(draft_group(db,evidence,winner,members))
        rejected.append(declined(evidence,w,k,*source,'reviewed_separate',separate,kan=review))
        shown_groups.add(winner)
        kan_audit.append(dict(case_id=review['case_id'],survivor=winner,merged_profiles=members,
                              kept_separate=excluded,incoming_provisional_ref=source[0]))
    positive_strata = db.execute('''WITH categories AS (
         SELECT g.profile_ref,g.members,g.works,json_array_length(g.members) AS fragments,
                COALESCE(json_extract(p.payload,'$.orcid'),'')!='' AS has_orcid
         FROM groups g JOIN profile_data.profiles p USING(profile_ref)
       ), numbered AS (
         SELECT *,ROW_NUMBER() OVER (PARTITION BY has_orcid,fragments>=4
                                     ORDER BY works DESC,profile_ref) AS stratum_rank
         FROM categories
       )
       SELECT profile_ref,members FROM numbered ORDER BY stratum_rank,has_orcid DESC,fragments DESC,profile_ref
       LIMIT 101''')
    for winner,members in positive_strata:
        if winner not in shown_groups and len(accepted)<100:
            accepted.append(draft_group(db,evidence,winner,json.loads(members)))
    rejected_total = sum(v for r,v in counts.items() if r not in ('complete_subset','supported_subset'))
    reasons = [reason for reason in sorted(counts) if reason not in ('complete_subset','supported_subset')]
    quota = max(1,(100-len(rejected))//(len(reasons)+2))
    for reason in reasons:
        for w,k,ref,candidates in db.execute('''SELECT c.w,c.k,c.original_ref,c.candidates
                 FROM candidate_results r JOIN contest_data.contests c USING(w,k)
                 WHERE reason=? ORDER BY c.y DESC,c.w,c.k LIMIT ?''',(reason,quota)):
            rejected.append(declined(evidence,w,k,ref,candidates,reason,separate))
    # Count local proposals that lost members during cross-case reconciliation.
    routes = dict(db.execute('SELECT old_ref,new_ref FROM redirects'))
    reconciled = Counter()
    retained_examples = defaultdict(list)
    reviewed_cases = {tuple(map(int,row['case_id'].split(':'))) for row in reviewed}
    for w,k,ref,raw,subset in db.execute('''SELECT c.w,c.k,c.original_ref,c.candidates,r.subset
                    FROM contest_data.contests c JOIN candidate_results r USING(w,k)
                    WHERE r.subset!='[]' ORDER BY c.y DESC,c.w,c.k'''):
        refs = json.loads(subset)
        survivor = {routes.get(candidate,candidate) for candidate in refs}
        eligible = None
        if len(survivor)==1:
            reconciled['proposals_preserved']+=1
            if len(refs)==len(json.loads(raw)):
                reconciled['all_candidates_converged']+=1
            else:
                reconciled['partial_subsets_preserved']+=1
                eligible = 'partial_subset'
        else:
            reconciled['proposals_not_preserved_in_full']+=1
            eligible = 'globally_unselected'
        if eligible and (w,k) not in reviewed_cases and len(retained_examples[eligible])<quota:
            retained_examples[eligible].append((w,k,ref,raw,eligible))
    for examples in retained_examples.values():
        for w,k,ref,raw,reason in examples:
            if len(rejected)<100:
                rejected.append(declined(evidence,w,k,ref,raw,reason,separate))
    write_report(ROOT/'profile-additions.html','Established profile additions · review draft',
                 f'{groups:,} proposed surviving profiles, {retired:,} references retired by redirect, '
                 f'and {moved:,} bylines moved. Examples include the reviewed Kan Wang group and sample across '
                 'survivors with or without a recorded ORCID and merges of two to three or at least four '
                 'profiles. Cases with most works come first within each group. Up to six profiles are shown.',
                 accepted)
    write_report(ROOT/'new-profiles-and-rejections.html','New profiles and rejected proposals · review draft',
                 f'Zero new profiles. {rejected_total:,} contests produced no local merge proposal. '
                 f'{reconciled["proposals_not_preserved_in_full"]:,} local proposals did not survive reconciliation in full. '
                 'Examples cover the reviewed Kan Wang exclusion, local rejection reasons and proposals declined during reconciliation, newest first '
                 'within reason. Up to six profiles are shown per case. Provisional bylines keep their existing references.',
                 rejected)
    manifest = read(ROOT/'baseline-release.json')['manifest']
    graph = read(ROOT/'graph-audit.json')
    cost = read(ROOT/'cost-summary.json')
    result = dict(state='audited_unpublished',groups=groups,retired_profiles=retired,moved_bylines=moved,
                  established_profiles_after=manifest['established_profiles']-retired,
                  established_bylines_after=manifest['established_bylines'],
                  provisional_bylines_preserved=manifest['provisional_bylines'],
                  provisional_profiles_preserved=manifest['provisional_profiles'],
                  bylines_preserved=manifest['authorships'],held_bylines_preserved=manifest['existing_assigned_holds'],
                  redirects_before=manifest['profile_redirects'],redirects_after=manifest['profile_redirects']+retired,
                  new_profiles=0,local_outcomes=counts,reconciliation=dict(reconciled),graph=graph,reviewed_cases=kan_audit,
                  reports=[dict(path='profile-additions.html',examples=len(accepted)),
                           dict(path='new-profiles-and-rejections.html',examples=len(rejected))],cost=cost)
    save(ROOT/'review-reports.json',result)
    print(json.dumps(result,indent=2))


if __name__ == '__main__':
    os.umask(0o077)
    with sqlite3.connect((ROOT/'draft.sqlite3').resolve().as_uri()+'?mode=ro',uri=True) as db:
        render(db)
