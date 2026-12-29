"""Audit the scaled rules-only result and write both local review reports."""
import argparse
from collections import defaultdict
import json
import os

from .extract import check
from .likely_match_scale_archive import archive
from .profile_adaptive import ROOT as ADAPTIVE
from .profile_broader_scale import ROOT, cost_receipt
from .profile_outward_scale_report import card, pointer
from .publish_2026 import digest, read
from .scope_reconciliation import save
from .seed_affiliation_review_html import write_report


def table(name):
    return read(ROOT/'results'/f'{name}.json')


def row(name):
    return {key:int(value or 0) for key,value in table(name)[0].items()}


def audit():
    prior=read(ADAPTIVE/'round-06.json')
    stats={key:row(name) for key,name in {
        'census':'44census','new_redirects':'46b_route_count','positions':'47positions','scope':'47a_exact_scope',
        'separations':'48manual','outcomes':'49outcomes','attachments_audit':'52a_attachment_witnesses',
        'merges_audit':'52b_merge_witnesses','complete_groups':'52c_complete_groups',
        'orcid_witnesses':'52d_account_witnesses','transport':'64transport_audit'}.items()}
    census=stats['census']
    red=stats['new_redirects']
    positions=stats['positions']
    scope=stats['scope']
    result=stats['outcomes']
    transport=stats['transport']
    check(census['bylines']==prior['bylines']==positions['positions']==positions['unique_positions']==
          positions['source_feature_join_positions']==245510500 and scope['all_eligible_works']==54449202
          and positions['works']+scope['eligible_works_without_bylines']==scope['all_eligible_works']
          and not (scope['lost_positions'] or scope['added_out_of_scope_positions']),
          'The baseline and final exact scopes differ')
    check(not any(positions[k] for k in ('duplicates','missing_features','different_versions'))
          and not any(census[k] for k in ('active_holds','multiple_orcid_profiles','same_work_profiles',
                                         'changed_profiles_with_paper_overlap','inconsistent_profiles')),
          'A position, effective account, hold, or paper safeguard failed')
    check(prior['provisional_bylines']-census['provisional_bylines']==result['attachments']==transport['attachments']
          ==transport['exact_positions'] and census['moves']==result['attachments']+result['established_bylines_moved'],
          'The byline movement counts do not reconcile')
    check(prior['profiles']-census['active_profiles']==red['new_sources']==red['unique_sources']
          ==transport['retired_refs']==transport['unique_retired_refs']
          and result['merged_established_profiles']==red['retired_established']==transport['established_merges']
          and not (red['missing_redirects'] or red['false_retirements']),
          'New redirects do not reconcile')
    expected={'published':144072675,'convergence':2681536,'outward':762427,'adaptive':1098873,
              'broader':red['new_sources']}
    generations={r['generation']:{k:int(v) for k,v in r.items() if k!='generation'} for r in table('46_redirect_audit')}
    check(set(generations)==set(expected),'A redirect generation was omitted')
    for key,n in expected.items():
        g=generations[key]
        missing=141612 if key=='published' else 0
        check(g['sources']==n and g['absent_before']==g['absent_after']==missing
             and not (g['legacy_mapping_changed'] or g['reused_existing_source']),
             f'A redirect generation changed or has new missing destinations: {key}')
    check(not any((stats['separations']['violated_separations'],stats['attachments_audit']['invalid'],
                   stats['merges_audit']['invalid_merge'],stats['complete_groups']['unsupported_internal_pairs'],
                   stats['orcid_witnesses']['invalid_exact_orcid'],result['missing_explanations'],
                   result['missing_merge_explanations'],transport['invalid_attachments'],transport['invalid_merges']))
          and stats['orcid_witnesses']['checked_exact_orcid']==result['exact_orcid_attachments'],
          'A route lacks exact supporting evidence, has a conflict, or lacks a final explanation')
    counts={r['outcome']:int(r['cases']) for r in table('50decision_counts')}
    check(sum(counts.values())==result['provisional_positions_retrieved'] and
          counts.get('profile_addition',0)==result['attachments'],'Byline outcomes do not reconcile')
    merges={r['decision']:dict(evaluated=int(r['cases']),selected=int(r['selected'])) for r in table('51merge_counts')}
    check(sum(r['evaluated'] for r in merges.values())==result['pairs'],'Established pair results do not reconcile')
    cost=cost_receipt(filename='round-07-cost-summary.json')
    data=dict(before=prior,**stats,redirect_generations=generations,byline_outcomes=counts,merge_outcomes=merges,
              attachment_rules=table('49a_rules'),cost=cost,ai_calls=0,published=False)
    save(ROOT/'round-07.json',data)
    return data


def render(data):
    members=defaultdict(list)
    positions={}
    for wrapper in table('59review_details'):
        r=json.loads(wrapper['payload'])
        positions[(r['ref'],pointer(r))]=r
        members[r['ref']].append(r)
    samples=[json.loads(r['payload']) for r in table('60review_cases')]
    for panel,file,title in (
        ('positive','profile-additions.html','Proposed additions and established-profile merges'),
        ('retained','retained-or-rejected.html','Retained bylines and declined merge proposals'),
    ):
        chosen=[c for c in samples if c['panel']==panel]
        check(len(chosen)<=100,'A report exceeded its example cap')
        desc=f'Round 7 broad retrieval uses the audited round 6 baseline. {len(chosen):,} examples.'
        write_report(ROOT/file,title,desc,[card(c,positions,members) for c in chosen])


def update_round_index():
    first=ROOT/'round-07.json'
    if not first.exists():
        return
    seven=read(first)
    lines=['# Corpus-wide broader retrieval and follow-up iterations','',
        '| Round | Leading strategy | Retired profiles | Established references retired | Newly established bylines | Active profiles | Provisional bylines |',
        '|---|---|---:|---:|---:|---:|---:|---:|']
    counts=seven['census']
    routes=seven['new_redirects']
    lines.append(f'| [07](round-07.json) | Broader retrieval and exact ORCID | {routes["new_sources"]:,} | '
                 f'{routes["retired_established"]:,} | {seven["outcomes"]["attachments"]:,} | '
                 f'{counts["active_profiles"]:,} | {counts["provisional_bylines"]:,} |')
    reports=['- Round 07 · [Additions and merges](profile-additions.html) · [Retained or rejected](retained-or-rejected.html)']
    for number in range(8,11):
        name=f'round-{number:02d}'
        path=ROOT/f'{name}.json'
        if not path.exists():
            break
        data=read(path)
        counts=data['after']
        lines.append(f'| [{number:02d}]({name}.json) | {data["primary_strategy"]} | {counts["retired_refs"]:,} | '
                     f'{counts["retired_established"]:,} | {counts["whole_new_established"]+counts["attachments"]:,} | '
                     f'{counts["active_profiles"]:,} | {counts["provisional_bylines"]:,} |')
        if (ROOT/name/'profile-additions.html').exists():
            reports.append(f'- Round {number:02d} · [Additions and merges]({name}/profile-additions.html) · '
                           f'[Retained or rejected]({name}/retained-or-rejected.html)')
    cost=ROOT/'cost-summary.json'
    receipt=read(cost if cost.exists() else ROOT/'round-07-cost-summary.json')
    scope='Total run' if cost.exists() else 'Round 7'
    lines.extend(('',f'{scope} estimated cost is ${receipt["incremental_estimated_usd"]:.2f}. '
                  f'Cumulative spend is ${receipt["cumulative_estimated_usd"]:.2f}, leaving ${receipt["remaining_usd"]:.2f}.',
                  '', 'All results are unpublished. No AI was used.', '', '## Review reports', '', *reports,''))
    (ROOT/'ROUND_COUNTS.md').write_text('\n'.join(lines))


def main():
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive',action='store_true')
    args=parser.parse_args()
    data=audit()
    render(data)
    update_round_index()
    if args.archive:
        for stage,name,expected in (
            ('61attachment_transport_temp','byline-attachment-draft',data['outcomes']['attachments']),
            ('62merge_transport_temp','established-merge-draft',data['outcomes']['merged_established_profiles']),
            ('63retired_transport_temp','retired-reference-delta',data['new_redirects']['new_sources']),
        ):
            archive(stage,name,expected,root=ROOT)
        save(ROOT/'round-07-replay.json',dict(input=ADAPTIVE.name,round=7,
         prior_sha256=digest(ADAPTIVE/'replay-contract.json'),published=False,
         precedence='First apply established merge routes and exact-position attachments. Keep the final explanation for each touched byline and retain the prior explanation for each unchanged position. Compose each old redirect destination through the new retired reference delta.'))


if __name__=='__main__':
    main()
