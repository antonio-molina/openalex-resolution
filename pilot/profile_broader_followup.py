"""Continue rounds 8–10 with the existing portfolio and corpus-wide broader evidence."""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import os
import re

from .extract import REGION, check
from .likely_match_scale_archive import archive
from .profile_adaptive import ROOT as ADAPTIVE, SQL as ADAPTIVE_SQL, projected_retirements
from .profile_broader_scale import ROOT, SQL as BROADER_SQL, cost_receipt, execute
from .profile_broader_scale_report import update_round_index
from .profile_equilibrium import ledger, ref_of
from .profile_outward_scale import SQL as OUTWARD_SQL
from .profile_outward_scale_report import card, pointer
from .publish_2026 import digest, read, show
from .publish_seed_promotions import metadata
from .scope_reconciliation import save
from .seed_affiliation_review_html import write_report

SQL=Path(__file__).with_name('profile_broader_followup_sql')


def scoped(sql,number,keep=()):
    return re.sub(r'\b(ar|os)_[a-z][a-z0-9_]*\b',
        lambda match:match[0] if match[0] in keep else f'{match[1]}{number:02d}{match[0][len(match[1]):]}',sql)


def render(number,cases,details):
    positions={}
    profiles=defaultdict(list)
    for wrapper in details:
        r=json.loads(wrapper['payload'])
        positions[(r['ref'],pointer(r))]=r
        profiles[r['ref']].append(r)
    samples=[json.loads(r['payload']) for r in cases]
    folder=ROOT/f'round-{number:02d}'
    folder.mkdir(exist_ok=True)
    for lane,file,title in (
        ('positive','profile-additions.html','Proposed additions and profile merges'),
        ('retained','retained-or-rejected.html','Retained bylines and declined merges'),
    ):
        chosen=[c for c in samples if c['panel']==lane]
        check(len(chosen)<=100,'A decision report sample exceeded its cap')
        write_report(folder/file,title,f'Round {number}. {len(chosen):,} examples from the audited draft.',
                     [card(c,positions,profiles) for c in chosen])


def main():
    os.umask(0o077)
    check(read(ROOT/'round-07-replay.json')['round']==7,'Round 7 has not been audited and archived')
    pins=read(ROOT/'inputs-before.json')
    prior=read(ROOT/'budget-plan.json')['prior_usd']
    refs={
        'works':next(ref for ref in pins if ref.endswith('_lm_works')),
        'raw':next(ref for ref in pins if ref.endswith('.works_raw')),
        'adaptive_edges':next(ref for ref in pins if ref.endswith('_ar_evidence')),
        'adaptive_cross':ref_of(ADAPTIVE,'30z_cross_temp'),
        'adaptive_variants':ref_of(ADAPTIVE,'32z_seed_variant_temp'),
    }
    for key in ('adaptive_cross','adaptive_variants'):
        ref=refs[key]
        obj=show(ref.replace('.',':',1))
        check(obj['location']==REGION and obj['type']=='TABLE','An archived evidence input changed')
        pins[ref]={k:obj[k] for k in ('etag','schema','numRows','expirationTime')}
    metadata(pins)
    save(ROOT/'followup-inputs.json',pins)
    history=[read(ADAPTIVE/f'round-{n:02d}.json') for n in (5,6)]
    completed=[7]
    for number in range(8,11):
        stop=ROOT/'STOP_AFTER_ROUND'
        if stop.exists() and number>int(stop.read_text().strip()):
            break
        prefix=62+number
        before=read(ROOT/f'round-{number-1:02d}.json')
        prev='os' if number==8 else f'os{number-1:02d}'
        refs.update(previous_final=f'{prev}_final',previous_separations=f'{prev}_separations',
                    previous_retired=f'{prev}_retired' if number==8 else f'{prev}_combined_retired',
                    previous_portfolio_routes=f'ar{number-1:02d}_r01',
                    previous_portfolio_accepted=f'ar{number-1:02d}_y01')

        def step(label,file,temp=False,keep=(),primary=''):
            query=Path(file).read_text()
            query=query.replace('__R__','01').replace('__P__','00').replace('__PRIMARY__',primary)
            if label=='portfolio_edges':
                query=query.replace("best.strategy!='outward matching'",
                    "best.strategy NOT IN ('outward matching','broader retrieval')")
            query=scoped(query,number,keep)
            for key,ref in refs.items():
                query=query.replace(f'__{key.upper()}__',ref)
            return execute(f'{prefix}_{label}'+('_temp' if temp else ''),query,pins,prior)

        def own(name,temp=False,keep=()):
            return step(name,SQL/f'{name}.sql',temp,keep)

        own('base',True)
        own('profile',True)
        own('broad_graph',True,('os_checked',))
        own('witness_union',True,('os_merge_scores',))
        own('resolve_left',True)
        own('evidence',True)
        own('portfolio_manual',True)
        step('empty_map',ADAPTIVE_SQL/'18z_mapping_temp.sql',True)
        if number==8:
            step('empty_deferred',ADAPTIVE_SQL/'18zz_deferred_temp.sql',True)
        else:
            step('empty_deferred',SQL/'reconsider.sql',True)
        step('portfolio_edges',ADAPTIVE_SQL/'round-edges.sql',True)
        chances=step('portfolio_opportunity',ADAPTIVE_SQL/'round-opportunity.sql')
        forecast=projected_retirements(chances,history)
        primary=max(forecast,key=forecast.get) if forecast else 'broader retrieval'
        check(primary in ('broader retrieval','likely-match','established-first retrieval','outward matching'),
              'Unexpected strategy')
        step('portfolio_routes',ADAPTIVE_SQL/'round-reroute.sql',True,primary=primary)
        step('portfolio_blocks',ADAPTIVE_SQL/'round-blocks.sql',True)
        step('portfolio_accept',ADAPTIVE_SQL/'round-accept.sql',True)
        lanes=step('portfolio_lanes',ADAPTIVE_SQL/'round-lanes.sql')
        decline=step('portfolio_declines',ADAPTIVE_SQL/'round-declines.sql')
        own('core',True)
        step('core_profiles',OUTWARD_SQL/'13profiles_temp.sql',True)
        own('empty_merges',True)
        own('separations',True)
        step('established',OUTWARD_SQL/'32established_temp.sql',True)
        own('remap_checked',True)
        step('surviving_choices',BROADER_SQL/'33surviving_choices_temp.sql',True)
        step('preferred',BROADER_SQL/'34preferred_temp.sql',True)
        for label,file in (
            ('incoming','35incoming_temp'),('papers','36existing_papers_temp'),('paper_checks','37byline_paper_checks_temp'),
            ('separation_guard','37z_attachment_separation_temp'),('account_guard','38joint_accounts_temp'),
            ('name_guard','39joint_names_temp'),('attachments','40attachments_temp'),('decisions','41decisions_temp'),
        ):
            step(label,BROADER_SQL/f'{file}.sql',True)
        step('final',OUTWARD_SQL/'42final_temp.sql',True)
        step('final_profiles',OUTWARD_SQL/'43final_profiles_temp.sql',True)
        step('byline_retired',OUTWARD_SQL/'45retired_temp.sql',True)
        own('redirects',True)
        census={k:int(v or 0) for k,v in own('census')[0].items()}
        scope={k:int(v or 0) for k,v in step('exact_scope',OUTWARD_SQL/'47a_exact_scope.sql')[0].items()}
        separations={k:int(v or 0) for k,v in step('manual_audit',OUTWARD_SQL/'48manual.sql')[0].items()}
        witness={k:int(v or 0) for k,v in step('witness_audit',OUTWARD_SQL/'52a_attachment_witnesses.sql')[0].items()}
        initial=before['census'] if number==8 else before['after']
        check(census['bylines']==census['before_bylines']==245510500 and scope['all_eligible_works']==54449202
              and not (scope['lost_positions'] or scope['added_out_of_scope_positions'])
              and census['before_profiles']==initial['active_profiles']
              and initial['active_profiles']-census['active_profiles']==census['retired_refs']==census['unique_sources']
              and initial['provisional_bylines']-census['provisional_bylines']==census['whole_new_established']+census['attachments']
              and not (census['invalid'] or census['structural_conflicts'] or census['invalid_attachments']
                       or census['repeated_papers_in_merged_profiles'] or census['whole_reference_separation_conflicts']
                       or separations['violated_separations'] or witness['invalid']),
               f'Iteration {number} failed its exact scope, redirects, or identity audit')
        analysis_at_close=next(float(r['cumulative_usd']) for r in ledger(ROOT)
                               if r['purpose']==f'{prefix}_witness_audit' and r['status']=='done')
        row=dict(round=number,primary_strategy=primary,projected_retirements=forecast,
                 opportunities=chances,lanes=lanes,declines=decline,after=census,scope=scope,
                 analysis_to_date=analysis_at_close,published=False)
        save(ROOT/f'round-{number:02d}.json',row)
        own('review_cases',True)
        step('review_keys',OUTWARD_SQL/'55review_keys_temp.sql',True)
        step('review_works',OUTWARD_SQL/'56review_works_temp.sql',True)
        step('review_names',OUTWARD_SQL/'57review_names_temp.sql',True)
        step('review_aff',OUTWARD_SQL/'58review_aff_temp.sql',True)
        details=step('review_details',OUTWARD_SQL/'59review_details.sql')
        cases=step('review_panel',OUTWARD_SQL/'60review_cases.sql')
        render(number,cases,details)
        update_round_index()
        step('attachment_transport',OUTWARD_SQL/'61attachment_transport_temp.sql',True)
        for name,query in (
            ('whole_transport',f'''CREATE TEMP TABLE whole_transport_{number:02d} AS
SELECT a AS source,b AS target,strategy,best.reason AS rule,score,explanation,
 best.aw AS source_work,best.ak AS source_offset,UNIX_MICROS(best.ats) AS source_updated_at_us,
 best.bw AS witness_work,best.bk AS witness_offset,UNIX_MICROS(best.bts) AS witness_updated_at_us
FROM ar{number:02d}_y01'''),
            ('redirect_transport',f'''CREATE TEMP TABLE redirect_transport_{number:02d} AS
SELECT * FROM os{number:02d}_combined_retired'''),
        ):
            execute(f'{prefix}_{name}_temp',query,pins,prior)
        for suffix,expected in (('attachment_transport',census['attachments']),
                                 ('whole_transport',census['whole_merges']),
                                 ('redirect_transport',census['retired_refs'])):
            archive(f'{prefix}_{suffix}_temp',f'round-{number:02d}-{suffix.replace("_","-")}',expected,root=ROOT)
        history.append(row)
        completed.append(number)
        print(f"Round {number} · {census['active_profiles']:,} active profiles · "
              f"{census['provisional_bylines']:,} provisional bylines · {census['retired_refs']:,} retired",flush=True)
        if not (census['whole_merges'] or census['attachments']):
            break
    metadata(pins)
    cost_receipt()
    update_round_index()
    save(ROOT/'followup-replay.json',dict(rounds=completed,published=False,
         round7_sha256=digest(ROOT/'round-07-replay.json'),
         precedence='Starting from round 7, apply each round whole-profile routes followed by its exact-byline changes. A later exact or whole-profile decision replaces the earlier final explanation. Compose inherited redirect destinations through all new retirement deltas.'))


if __name__=='__main__':
    main()
