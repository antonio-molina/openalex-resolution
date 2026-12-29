"""Render both standard reports with the expanded independent validation labels."""
from collections import Counter, defaultdict
import os

from .established_subset_reports import card
from .extract import check
from .provisional_seed_pilot import prepare
from .provisional_seed_pilot_reports import REASONS, evidence, papers, sample
from .provisional_seed_validation import PILOT, ROOT, author_key
from .publish_2026 import digest, read
from .scope_reconciliation import save
from .seed_affiliation_review_html import e,external,write_report


def label(validation):
    if validation['distinct_owner_accounts_on_witnesses'] or validation['multiple_owner_bindings']:
        return 'ORCID owner evidence is ambiguous. Review the identity before applying this proposal.'
    if validation['whole_profile_confirmed']:
        return 'Owner-attributed ORCID DOI evidence covers every work in both profiles.'
    if validation['witness_confirmed']:
        return 'Owner-attributed ORCID DOI evidence covers the supporting works. Full membership remains unverified.'
    if validation['registry_only_whole_support'] or validation['registry_only_witness_support']:
        return 'Public ORCID work entries provide context. Independent owner confirmation remains incomplete.'
    return 'Independent owner verification was inconclusive.'


def match_card(block,move,case,profiles):
    left,right=move['previous_ref'],move['profile_ref']
    witness_keys={author_key(move['proof'][side]) for side in ('left','right')}
    incoming=next(row for row in profiles[left] if author_key(row) in witness_keys)
    links=' · '.join(external(source,'ORCID record') for source in case['proof_sources'])
    details=(f'<p>OpenAlex author ID A{block["seed"]} · {len(move["positions"])} bylines in the incoming fragment.</p>'
             f'<p class="ref"><span>Incoming provisional reference</span><code>{e(left)}</code></p>'
             f'<p class="ref"><span>Proposed surviving provisional reference</span><code>{e(right)}</code></p>'
             f'<p>{e(label(case))} {links}</p>')
    flagged=case['distinct_owner_accounts_on_witnesses'] or case['multiple_owner_bindings']
    return card(incoming,'Independent identity review required' if flagged else 'Proposed provisional merge',
                move['explanation'],papers(profiles,(right,left),right),evidence(move['proof']),details)


def render():
    summary=read(ROOT/'precision-summary.json')
    validation={r['previous_ref']:r for r in read(ROOT/'precision-cases.json')}
    pilot=read(PILOT/'review-reports.json')
    profiles=defaultdict(list)
    for row in read(PILOT/'results/23export.json'):
        profiles[row['profile_ref']].append(prepare(row))
    blocks=read(PILOT/'decisions.json')
    proposals=[(block,move,validation[move['previous_ref']]) for block in blocks for move in block['moves']]
    check(len(proposals)==len(validation)==pilot['retired_profiles'],'Report audit does not match the reviewed proposal set')
    flagged=[item for item in proposals if item[2]['distinct_owner_accounts_on_witnesses']
             or item[2]['multiple_owner_bindings']]
    eligible=[item for item in proposals if item not in flagged]
    verified=sample([item for item in eligible if item[2]['whole_profile_confirmed']],
                    lambda t:(t[2]['orcid_scope'],t[2]['route']),lambda t:t[2]['previous_ref'])
    other=sample([item for item in eligible if not item[2]['whole_profile_confirmed']],
                 lambda t:(t[2]['orcid_scope'],t[2]['route']),lambda t:t[2]['previous_ref'])
    positive=[match_card(*entry,profiles) for entry in (verified+other)[:100]]
    original=[(b,p) for b in blocks for p in b['pair_results'] if p['decline_reason']]
    rejected=Counter(p['decline_reason'] for _,p in original)
    selected=sample(original,lambda t:t[1]['decline_reason'],lambda t:t[1]['left']+'|'+t[1]['right'])
    negative=[match_card(*entry,profiles) for entry in flagged[:100]]
    redirects={move['previous_ref']:move['profile_ref'] for _,move,_ in proposals}
    for block,pair in selected[:100-len(negative)]:
        a,b=pair['left'],pair['right']
        incoming=max(profiles[a],key=lambda row:(row.get('publication_date') or '',row['work_id']))
        details=(f'<p>OpenAlex author ID A{block["seed"]} · {block["profiles"]} candidate profiles in this block.</p>'
                 f'<p class="ref"><span>Draft reference for this byline</span>'
                 f'<code>{e(redirects.get(a,a))}</code></p>'
                 f'<p class="ref"><span>Draft reference for the compared profile</span>'
                 f'<code>{e(redirects.get(b,b))}</code></p>')
        negative.append(card(incoming,'Candidate pair kept separate',REASONS[pair['decline_reason']],
                             papers(profiles,(a,b)),evidence(pair['proof']),details))
    total=summary['total']
    write_report(ROOT/'profile-additions.html','Proposed provisional profile additions · independent audit',
                 f'{total["links"]:,} frozen draft redirects were audited. Owner-attributed DOI evidence covered '
                 f'both full profiles for {total["full_profile_confirmed"]:,}. The examples show full '
                 'confirmations first and include other proposed links sampled across evidence route and raw ORCID coverage.',
                 positive)
    write_report(ROOT/'new-profiles-and-rejections.html','New profiles and declined merges · independent audit',
                 f'Zero new profiles. {sum(rejected.values()):,} candidate profile-pair comparisons '
                 f'stayed separate in the original draft. {len(flagged):,} proposed links had competing owner '
                 'bindings under the independent rules and are shown first when present.',
                 negative)
    prior=pilot['cost']['cumulative_estimated_usd']
    expense=dict(bigquery_jobs=0,billed_bytes=0,analysis_usd=0,additional_storage_usd=0,vertex_ai_calls=0,
                 orcid_requests=summary['pair_doi_requests']+summary['record_requests_from_pairs']
                                 +summary['individual_doi_requests']+summary['additional_record_requests'],
                 incremental_estimated_usd=0,cumulative_estimated_usd=prior,remaining_usd=150-prior)
    results=dict(state='independently_audited_unpublished',positions=pilot['positions'],seeds=pilot['seeds'],
                 proposed_redirects=pilot['retired_profiles'],moved_bylines=pilot['moved_bylines'],
                 moved_bylines_without_usable_raw_orcid=pilot['moved_blank_raw_orcid_bylines'],
                 sampled_proposal_coverage=pilot['moved_bylines']/pilot['positions'],
                 weighted_eligible_proposal_coverage=(pilot['weighted_estimates']['moved_bylines']['estimated']/
                                                      pilot['eligible_frame_bylines']),
                 independently_confirmed_moved_bylines=total['moved_bylines_with_full_confirmation'],
                 independently_confirmed_moved_bylines_with_no_usable_raw_orcid=sum(
                     r['moved_without_usable_orcid_bylines'] for r in validation.values() if r['whole_profile_confirmed']),
                 competing_owner_bindings=len(flagged),precision=summary,cost=expense,
                 reports=[dict(path='profile-additions.html',examples=len(positive)),
                          dict(path='new-profiles-and-rejections.html',examples=len(negative))])
    save(ROOT/'cost-summary.json',expense)
    save(ROOT/'review-reports.json',results)
    save(ROOT/'output-hashes.json',{name:digest(ROOT/name) for name in (
        'precision-cases.json','precision-summary.json','profile-additions.html','new-profiles-and-rejections.html')})
    print(results,flush=True)


if __name__=='__main__':
    os.umask(0o077)
    render()
