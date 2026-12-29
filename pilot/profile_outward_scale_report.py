"""Reconcile and render the full outward/competing merge draft."""
import argparse
from collections import defaultdict
from html import escape
import json
import os

from .extract import check
from .likely_match_convergence import ROOT as CONTROL
from .likely_match_scale_archive import archive
from .likely_match_scale_report import paper
from .profile_outward_scale import ROOT
from .publish_2026 import digest, read
from .scope_reconciliation import save
from .seed_affiliation_review_html import e,item_list,write_report

AUDITS={
    'census':'44census','redirects':'46redirects','positions':'47positions','separations':'48manual',
    'redirect_exceptions':'46b_redirect_exception_audit','exact_scope':'47a_exact_scope',
    'outcomes':'49outcomes','attachment_witnesses':'52a_attachment_witnesses',
    'merge_witnesses':'52b_merge_witnesses','complete_groups':'52c_complete_groups','transport':'64transport_audit',
}


def tab(stage):
    return read(ROOT/'results'/f'{stage}.json')


def audit():
    items={label:{k:int(v or 0) for k,v in tab(stage)[0].items()} for label,stage in AUDITS.items()}
    comparator=read(CONTROL/'summary.json')
    before=comparator['census']
    census=items['census']
    red=items['redirects']
    legacy=items['redirect_exceptions']
    positions=items['positions']
    scope=items['exact_scope']
    out=items['outcomes']
    transport=items['transport']
    check(census['bylines']==before['bylines']==positions['positions']==positions['unique_positions']==
          positions['source_feature_join_positions']==245510500
          and scope['all_eligible_works']==comparator['works']['scoped_works']
          and positions['works']+scope['eligible_works_without_bylines']==scope['all_eligible_works']
          and not (scope['lost_positions'] or scope['added_out_of_scope_positions']),
          'The corpus scope does not reconcile')
    check(not any(positions[k] for k in ('duplicates','missing_features','different_versions'))
          and not any(census[k] for k in ('active_holds','multiple_orcid_profiles','same_work_profiles',
                                         'changed_profiles_with_paper_overlap','inconsistent_profiles')),
          'An exact key, hold, account, work, or profile consistency check failed')
    check(census['established_bylines']-before['bylines']+before['provisional_bylines']==out['attachments']
          ==transport['attachments']==transport['exact_positions']
          and census['moves']==out['attachments']+out['established_bylines_moved'],
          'Placement counts do not reconcile')
    check(before['active_profiles']-census['active_profiles']==red['new_sources']==red['unique_sources']
          ==transport['retired_refs']==transport['unique_retired_refs']
          and out['merged_established_profiles']==red['retired_established']==transport['established_merges'],
          'Retired profile references do not reconcile')
    check(red['historic_sources']==comparator['redirects']['historic_redirects_preserved']
          and red['convergence_sources']==comparator['net_profiles_retired']
          and not any(red[k] for k in ('historic_source_overlap','missing_redirects','false_retirements')),
          'Historical redirects or draft aliases are inconsistent')
    check(red['invalid_redirects']==legacy['inherited_exceptions']==legacy['unique_inherited_sources']
          and not any(legacy[k] for k in ('newly_unresolvable','changed_exception_targets',
              'exceptions_with_active_published_target','invalid_new_redirects','invalid_comparator_redirects')),
          'A historical redirect was changed or the run created an unresolvable redirect')
    check(not any((items['separations']['violated_separations'],items['attachment_witnesses']['invalid'],
                   items['merge_witnesses']['invalid_merge'],items['complete_groups']['unsupported_internal_pairs'],
                   out['missing_explanations'],out['missing_merge_explanations'],
                   transport['invalid_attachments'],transport['invalid_merges'])),
          'An unsupported route, conflict, or missing final explanation was found')
    check(read(ROOT/'inputs-before.json')==read(ROOT/'inputs-after.json'),'Input pins differ')
    counts={r['outcome']:int(r['cases']) for r in tab('50decision_counts')}
    check(sum(counts.values())==out['provisional_positions_retrieved'] and counts.get('profile_addition',0)==out['attachments'],
          'Byline reports omit decisions')
    merge_counts={r['decision']:dict(evaluated=int(r['cases']),selected=int(r['selected'])) for r in tab('51merge_counts')}
    check(sum(r['evaluated'] for r in merge_counts.values())==out['pairs'],'Merge reports omit evaluated pairs')
    result=dict(baseline=comparator['baseline'],comparator_before=before,published=False,**items,
                byline_outcomes=counts,merge_outcomes=merge_counts,
                bunch_case=[json.loads(r['payload']) for r in tab('53bunch')],
                bunch_candidates=json.loads(tab('53bunch_candidates')[0]['payload']),cost=read(ROOT/'cost-summary.json'))
    save(ROOT/'summary.json',result)
    return result


def pointer(row):
    return row['w'],row['k'],row['ts']


def label(value):
    return (value or '').replace('_',' ').capitalize()


def card(c,positions,profiles):
    source=c['source']
    target=c['target']
    work=positions[(source,pointer(c['incoming']))]
    peer=positions.get((c['support_ref'],pointer(c['supporting']))) if c['supporting'] and c['supporting']['w'] else None
    status=label(c['outcome'])
    if c['panel']=='positive':
        status={'merge':'Proposed established merge','whole':'Proposed profile merge'}.get(
            c['kind'],'Proposed byline attachment')
    supporting=paper(peer)+item_list(peer['affiliations']) if peer else ''
    recent=sorted(profiles.get(target,[]),key=lambda p:(p.get('published') or '',p['w']),reverse=True)
    # A sampled incoming record is also indexed under its source reference.
    # Limit the displayed history to distinct papers from the target.
    recent=list({p['doi'] or p['w']:p for p in reversed(recent)}.values())
    recent=sorted(recent,key=lambda p:(p.get('published') or '',p['w']),reverse=True)[:5]
    names=' / '.join(dict.fromkeys(r['raw_name'] for r in recent if r['raw_name']))
    account=c.get('target_account')
    account_link=(f'<a href="https://orcid.org/{e(account)}">{e(account)}</a>' if account else 'None')
    aliases=' / '.join(c.get('target_names') or [])
    group=(f'<section><h2>Established candidate</h2><p>{e(names)}</p><p><code>{e(target)}</code></p>'
           f'<p>{e(c["target_size"])} bylines at evaluation · Effective ORCID {account_link}</p>'
           f'<p>Normalized names · {e(aliases)}</p><h3>Recent works and affiliations</h3><ol>'
           +''.join(f'<li>{paper(p)}{item_list(p["affiliations"])}</li>' for p in recent)+'</ol></section>') if target else (
           '<section><h2>Established candidate</h2><p>No eligible candidate could be shown.</p></section>')
    reason=c['explanation'] or label(c['outcome'])
    inquiry=' '.join((work['title'] or '',work['raw_name'] or '',source,target or '',status,reason,
                      aliases,account or '',*work['affiliations']))
    count=(f'<p>Established candidates retrieved · {c["retrieved_candidates"]:,}</p>'
           if c['kind']=='byline' and c.get('retrieved_candidates') is not None else '')
    return (f'<details class="case" data-search="{escape(inquiry.casefold(),quote=True)}"><summary>'
            f'<div><strong>{e(work["title"] or "Untitled work")}</strong><span>{e(work["raw_name"])}</span></div>'
            f'<div><strong>{e(status)}</strong></div></summary><div class="card-content">'
            f'<section><h2>Incoming authorship or profile witness</h2>{paper(work)}'
            f'<p>{e(work["raw_name"])} · position {work["k"]+1}</p>'
            f'<p>Raw ORCID · {e(work["raw_orcid"] or "None")}<br>Version · {e(work["ts"])}</p>'
            f'<p><code>{e(source)}</code></p><h3>Raw affiliation</h3>{item_list(work["affiliations"])}</section>'
            +group+f'<section class="evidence"><h2>Final decision and evidence</h2><p>{e(reason)}</p>{count}{supporting}'
            f'</section></div></details>')


def render(result):
    positions={}
    profiles=defaultdict(list)
    for wrapper in tab('59review_details'):
        row=json.loads(wrapper['payload'])
        positions[(row['ref'],pointer(row))]=row
        profiles[row['ref']].append(row)
    samples=[json.loads(r['payload']) for r in tab('60review_cases')]
    reports={}
    out=result['outcomes']
    comparison=result['merge_outcomes']
    for panel,name,title,incoming,profiles_total in (
        ('positive','profile-additions.html','Proposed profile merges and byline additions',
         out['attachments'],out['merged_established_profiles']),
        ('retained','retained-or-rejected.html','Retained bylines and declined profile proposals',
         out['provisional_positions_retrieved']-out['attachments'],
         sum(x['evaluated']-x['selected'] for x in comparison.values())),
    ):
        chosen=[c for c in samples if c['panel']==panel]
        check(len(chosen)<=100,'Review sample exceeds its bound')
        profile_label=('established retirement routes' if panel=='positive'
                       else 'evaluated profile pairs without a direct retirement route')
        desc=(f'{len(chosen):,} examples from {incoming:,} byline decisions and '
              f'{profiles_total:,} {profile_label}.')
        write_report(ROOT/name,title,desc,[card(c,positions,profiles) for c in chosen])
        reports[name]=dict(examples=len(chosen),byline_outcomes=incoming,profile_outcomes=profiles_total)
    save(ROOT/'review-reports.json',dict(reports=reports,byline_outcomes=result['byline_outcomes'],
        merge_outcomes=result['merge_outcomes'],cost=result['cost']))
    write_summary(result)


def write_summary(result):
    before=result['comparator_before']
    census=result['census']
    outcomes=result['outcomes']
    redirects=result['redirects']
    legacy=result['redirect_exceptions']
    cost=result['cost']
    bunch=result['bunch_case'][0] if result['bunch_case'] else None
    lines=[
        '# Audited outward resolution draft', '',
        'Publication approval is pending. This pass used no AI.', '',
        '| Measure | Before outward matching | Draft |', '|---|---:|---:|',
    ]
    for label,key in (('Bylines','bylines'),('Active profiles','active_profiles'),
                      ('Established profiles','established_profiles'),('Provisional profiles','provisional_profiles'),
                      ('Provisional bylines','provisional_bylines')):
        lines.append(f'| {label} | {before[key]:,} | {census[key]:,} |')
    lines.extend((
        '', f'{outcomes["attachments"]:,} bylines gained an established profile. '
        f'{outcomes["attachments_without_orcid"]:,} of them had no usable effective ORCID. '
        f'{outcomes["attachments_after_competing_targets_collapsed"]:,} attached after an accepted merge resolved competing targets.',
        '', f'The draft retires {redirects["retired_established"]:,} established and '
        f'{redirects["retired_provisional"]:,} provisional references. It preserves all '
        f'{redirects["historic_sources"]:,} historical and {redirects["convergence_sources"]:,} comparator redirect sources.',
        '', f'{legacy["inherited_exceptions"]:,} historical redirect destinations were already absent from '
        f'the published bylines, across {legacy["inherited_target_count"]:,} target references. Their mappings '
        'are preserved. All redirects added by this draft resolve to active profiles.',
        '', f'Estimated run cost is ${cost["incremental_estimated_usd"]:,.2f}, including '
        f'${cost["bigquery_analysis_estimated_usd"]:,.2f} in billed-query estimates and '
        f'${cost["one_day_temporary_storage_usd"]:,.2f} for one day of temporary storage. '
        f'The cumulative estimate is ${cost["cumulative_estimated_usd"]:,.2f}, leaving ${cost["remaining_usd"]:,.2f}.',
        '', '- [Profile additions and established merges](profile-additions.html)',
        '- [Retained bylines and declined merges](retained-or-rejected.html)',
        '- [Audit counts, case evidence and costs](summary.json)',
        '- [Query cost ledger](cost-ledger.csv)', '',
        'These are draft audit counts. The review examples do not estimate population precision.', '',
    ))
    if bunch and bunch['outcome']=='remaining_competing_routes_within_source':
        lines.extend((
            '## T. Jared Bunch example', '',
            'In the full run, two eligible targets for the Arrhythmic Burden byline converged on '
            'the same surviving profile. Other bylines in the same provisional source still led '
            'to competing survivors, so the exact byline remains provisional. The full candidate '
            'and pair evidence is included in the audit counts.', '',
        ))
    (ROOT/'RESULTS.md').write_text('\n'.join(lines))


def main():
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive',action='store_true')
    args=parser.parse_args()
    result=audit()
    render(result)
    if args.archive:
        for stage,name,expected in (
            ('61attachment_transport_temp','byline-attachment-draft',result['outcomes']['attachments']),
            ('62merge_transport_temp','established-merge-draft',result['outcomes']['merged_established_profiles']),
            ('63retired_transport_temp','retired-reference-delta',result['redirects']['new_sources']),
        ):
            archive(stage,name,expected,root=ROOT)
        save(ROOT/'replay-contract.json',dict(
            published_baseline=result['baseline'],comparator='likely-match-convergence-2014-2026-01',
            comparator_summary_sha256=digest(CONTROL/'summary.json'),
            comparator_route_archive_sha256=read(CONTROL/'profile-route-draft-archive.json')['sha256'],
            replay='Apply the frozen comparator to the published release. Apply established merge routes by comparator ref and attachments by exact work/version/offset. Exact attachment explanations take precedence; preserve the comparator explanation for unchanged positions.',
            redirects='Keep all historic and comparator redirect sources, resolve their destinations through the retired-reference delta, and append the new sources.',
            publication_authorized=False))


if __name__=='__main__':
    main()
