"""Verify and archive the unpublished post-correction identity draft."""
from collections import defaultdict
import csv
import gzip
import json
import os
from pathlib import Path

from .competing_profile_reports import profile_panel
from .established_subset_reports import card
from .extract import PROJECT, RATE, REGION, TIB, check, run
from .full_export import temporary_table
from .orcid_misalignment_evidence import pages
from .orcid_review import orcid_path
from .post_correction import BASE, ROOT, BUDGET
from .provisional_seed_pilot_reports import sample
from .publish_2026 import digest, read, show
from .publish_replay import write_sql
from .representative_history_extract import storage_receipt
from .scope_reconciliation import save
from .seed_affiliation_review_html import e,external,write_report

NATALIA = 'F0437438C57D7DD03DF00EAEBB1D037DFF39686270E7FB6BEF46BD37C6058961'
REASONS = {
    'same_effective_orcid':'The profiles report the same valid ORCID after applying the published corrections, and their full names are compatible.',
    'same_seed_affiliation_or_coauthor':'The supporting works share an OpenAlex author ID and compatible names, with corroboration from their affiliations or a distinctive coauthor.',
    'release_after_effective_orcid_recheck':'After excluding verified misaligned ORCID positions, the remaining observed names are compatible and the other safeguards passed.',
    'reviewed_separate':'A prior reviewed decision requires these profiles to stay separate.',
    'existing_identity_hold':'An active identity hold still applies to at least one profile.',
    'conflicting_effective_orcids':'The profiles report different valid ORCIDs after the published corrections.',
    'profile_search_limit':'At least one history exceeded the full-profile comparison limit.',
    'repeated_name_on_work':'A source work contains multiple occurrences of this name.',
    'same_work_or_doi':'The proposed result would contain multiple positions on the same work or DOI.',
    'incomplete_profile_history':'The full memberships did not reconcile with the work evidence.',
    'missing_or_incomplete_name':'The profiles lack an adequate full-name history.',
    'conflict':'The complete membership evidence includes incompatible names.',
    'existing_incompatible_names':'One of the existing profiles already contains clearly incompatible names.',
    'unknown':'The name evidence did not establish compatibility under the existing rules.',
    'competing_or_incomplete_direct_support':'The evidence did not identify a disjoint group with direct support for every pair.',
    'name_compatibility_unresolved':'The recovered names were insufficient to clear this hold.',
    'incompatible_full_names':'The existing hold includes incompatible names.',
    'duplicate_work_doi':'The profile retains a DOI collision safeguard.',
    'repeated_author_positions':'The profile retains repeated-author safeguards.',
    'explicit_identity_or_orcid_case':'An explicit identity or multiple-ORCID case remains open.',
    'name_comparison_limit':'The name history exceeds the bounded comparison size.',
}
OUTPUTS = {'routes':('41routes_temp','corrected_routes','prior_bylines'),
           'profiles':('42profile_totals_temp','corrected_profile_delta','bylines'),
           'holds':('44hold_release_overlay_temp','corrected_hold_release_overlay','held_bylines')}
HOLD_COLUMNS = ('profile_ref','held_bylines','reason_code','removed_positions','name_verdict','canonical_name','decision')


def result(stage):
    return read(ROOT/'results'/f'{stage}.json')


def metrics(stage):
    return {k:int(v or 0) for k,v in result(stage)[0].items()}


def archive_holds(table,expected,positions):
    dest = ROOT/'holds-overlay.ndjson.gz'
    receipt = ROOT/'holds-archive.json'
    if receipt.exists():
        old = read(receipt)
        check(old['table']==table and old['rows']==expected and old['bylines']==positions
              and old['sha256']==digest(dest),'Archive differs from its receipt')
        return old
    tmp = dest.with_suffix('.partial.gz')
    observed = set()
    count = 0
    with gzip.open(tmp,'wt',encoding='utf-8',compresslevel=5) as out:
        for part in pages(table,expected,HOLD_COLUMNS,page=5000):
            for values in part:
                row = dict(zip(HOLD_COLUMNS,values,strict=True))
                check(row['profile_ref'] and row['profile_ref'] not in observed,'Duplicate or empty draft key')
                observed.add(row['profile_ref'])
                for name in ('held_bylines','removed_positions'):
                    row[name] = int(row[name])
                count += row['held_bylines']
                out.write(json.dumps(row,ensure_ascii=False,separators=(',',':'))+'\n')
    check(count==positions and len(observed)==expected,'Draft archive does not reconcile to the audit')
    tmp.replace(dest)
    value = dict(rows=expected,table=table,bylines=count,archive=dest.name,sha256=digest(dest),bytes=dest.stat().st_size)
    save(receipt,value)
    return value


def output_receipts(expected,prior):
    stage = '57draft_fingerprints'
    queries = []
    for kind,(_,relation,counter) in OUTPUTS.items():
        queries.append(f'''SELECT '{kind}' AS table_kind,COUNT(*) AS records,COALESCE(SUM({counter}),0) AS bylines,
 BIT_XOR(FARM_FINGERPRINT(TO_JSON_STRING(t))) AS xor_hash,
 SUM(CAST(FARM_FINGERPRINT(TO_JSON_STRING(t)) AS BIGNUMERIC)) AS sum_hash FROM {relation} t''')
    sql = write_sql(ROOT/'sql',stage,'\nUNION ALL\n'.join(queries)+'\n')
    if not (ROOT/'results'/f'{stage}.json').exists():
        run(ROOT,prior,sql,analysis_limit=31,cumulative_limit=BUDGET,minimum_cap=256*2**20)
    else:
        with (ROOT/'cost-ledger.csv').open() as stream:
            check(any(x['purpose']==stage and x['status']=='done' and x['sha256']==digest(sql)
                      for x in csv.DictReader(stream)),'Saved fingerprint query differs from receipt')
    received = {}
    for row in result(stage):
        kind = row['table_kind']
        counts = (int(row['records']),int(row['bylines']))
        check(counts==expected[kind],'Exact draft payload differs from audited counts')
        ref = temporary_table(result(OUTPUTS[kind][0])['job'])
        meta = show(ref)
        check(meta['location']==REGION and int(meta['numRows'])==counts[0],'Draft output metadata changed')
        received[kind] = dict(table=ref,rows=counts[0],bylines=counts[1],xor_hash=row['xor_hash'],sum_hash=row['sum_hash'],
                              expiration_ms=int(meta['expirationTime']),bytes=int(meta['numBytes']))
    check(set(received)==set(OUTPUTS),'Incomplete draft outputs')
    save(ROOT/'draft-tables.json',received)
    return received


def render(summary):
    published = defaultdict(list)
    positions = {}
    for r in result('51review_works'):
        row = dict(r,work_id='https://openalex.org/W'+r['w'],raw_name=r['raw_name'] or '',
                   publication_year=int(r['y']),author_offset=int(r['k']),source_updated_at=r['ts'],
                   raw_orcid=orcid_path(r['account']) if r['account'] else None,affiliations=r['affiliations'] or [])
        published[row['profile_ref']].append(row)
        positions[r['w'],r['k']] = row
    profiles = {r['profile_ref']:r for r in result('52review_profiles')}
    cases = result('50review_cases')
    for c in cases:
        if c['category']=='merge' and c['survivor']!=c['ref_b']:
            c['category'] = 'new_profile'
    positive = [c for c in cases if c['category'] in {'merge','hold_release'}]
    featured = [c for c in positive if c['ref_a']==NATALIA]
    positive = (featured+sample([c for c in positive if c not in featured],lambda c:c['decision'],
                               lambda c:c['ref_a']+(c.get('ref_b') or '')))[:100]
    negative = sample([c for c in cases if c['category'] in {'merge_declined','hold_retained','new_profile'}],
                      lambda c:(c['category'],c['decision']),lambda c:c['ref_a']+(c.get('ref_b') or ''))
    for label,selected in ((True,positive),(False,negative)):
        cards = []
        for c in selected:
            left = positions[c['lw'],c['lk']]
            right = positions.get((c.get('rw'),c.get('rk')))
            title = {'merge':'Profile merge proposed','hold_release':'Hold removal proposed',
                     'merge_declined':'Merge declined','hold_retained':'Hold retained',
                     'new_profile':'New established profile proposed'}[c['category']]
            sections = []
            for ref in (c['ref_a'],c.get('ref_b')):
                if ref in profiles and published[ref]:
                    panel = profile_panel(profiles[ref],published[ref],c.get('survivor')).replace('Existing candidate ·','Existing profile ·')
                    sections.append(panel)
            proof = json.loads(c['proof_json'])
            facts = ''
            if right:
                facts = (f'<p>{external(right["work_id"],right.get("title") or right["work_id"])} · '
                         f'{e(right["raw_name"])} · byline offset {right["author_offset"]}</p>')
            if proof.get('kind'):
                facts += f'<p>Corroboration · {e(proof["kind"].replace("_"," "))}</p>'
            if proof.get('account'):
                account = orcid_path(proof['account'])
                facts += f'<p>Effective ORCID · {external("https://orcid.org/"+account,account)}</p>'
            if proof.get('removed_positions'):
                facts += f'<p>Corrected account positions excluded · {int(proof["removed_positions"]):,}</p>'
            details = f'<p>Draft survivor · <code>{e(c["survivor"])}</code></p>' if c.get('survivor') else ''
            text = REASONS.get(c['decision'],c['decision'].replace('_',' ').capitalize())
            cards.append(card(left,title,text,''.join(sections),facts,details).replace('raw ORCID ','effective ORCID '))
        if label:
            name = 'profile-additions.html'
            heading = 'Proposed profile merges and hold removals'
            desc = (f'{summary["merges"]["accepted_clusters"]:,} proposed profile groups, '
                    f'{summary["merges"]["moved_bylines"]:,} byline reference changes and '
                    f'{summary["holds"]["proposed_clear_bylines"]:,} hold removals. Up to 100 stratified cases.')
        else:
            name = 'new-profiles-and-rejections.html'
            heading = 'New profiles, retained holds and declined profile merges'
            desc = (f'{summary["merges"]["new_established_profiles"]:,} established profiles proposed from provisional groups. '
                    f'{summary["byline_states"]["held"]:,} bylines stay held. Up to 100 stratified examples.')
        write_report(ROOT/name,heading,desc,cards)


def main(*,established_first=False):
    os.umask(0o077)
    release = read(BASE/'release.json')['manifest']
    check(read(ROOT/'inputs-before.json')==read(ROOT/'inputs-after.json'),'A pinned input changed')
    holds = metrics('20holds_audit')
    merge = metrics('43merge_audit')
    states = metrics('53draft_positions_audit')
    redirect = metrics('46redirects_audit')
    members = metrics('54merged_membership_audit')
    witness = metrics('55witness_audit')
    internal = metrics('56internal_name_audit')
    check((holds['held_bylines'],holds['held_profiles'])==(release['existing_assigned_holds'],release['held_profiles'])
          and not holds['explicit_case_error'],'Hold count no longer matches the release')
    check(not any(merge[k] for k in ('missing_proof','duplicated_members','redirect_chain_error','protected_moves','multi_account_clusters'))
          and merge['redirects_added']==merge['unique_sources'],'A proposed redirect lacks direct proof or overrides a safeguard')
    check(members['clusters']==merge['accepted_clusters'] and not members['invalid_clusters'],'Merged memberships violate work, DOI or effective ORCID parity')
    check(witness==dict(route_witnesses=merge['redirects_added'],invalid=0),'A moved profile lost its exact supporting work positions')
    check(internal['participating_profiles']==merge['eliminated_profile_count']+merge['accepted_clusters']
          and not internal['internal_name_conflicts'],'An existing incompatible name would enter a merged profile')
    check(states['positions']==release['authorships'] and not states['invalid']
          and states['held']==holds['held_bylines']-holds['proposed_clear_bylines']
          and states['moved']==merge['moved_bylines']
          and states['provisional']==release['provisional_bylines']-merge['newly_grouped_bylines']
          and states['grouped']+states['held']+states['provisional']==states['positions'],
          'Draft bylines do not reconcile')
    check(redirect['previous_redirects']==release['profile_redirects'] and not redirect['new_key_conflicts']
          and not redirect['circular_redirects'],'New routes would overwrite existing redirects')
    redirect['projected_redirects'] = redirect['previous_redirects']+merge['redirects_added']
    projected_profiles = dict(established=release['established_profiles']-merge['retired_established']+merge['new_established_profiles'],
                             provisional=release['provisional_profiles']-merge['retired_provisional'],
                             held=holds['held_profiles']-holds['proposed_clear_profiles'])
    prior = read(ROOT/'starting-cost.json')['cumulative_estimated_usd']
    receipts = output_receipts({'routes':(merge['redirects_added'],merge['moved_bylines']),
                                'profiles':(merge['accepted_clusters'],members['participating_bylines']),
                                'holds':(holds['proposed_clear_profiles'],holds['proposed_clear_bylines'])},prior)
    with (ROOT/'cost-ledger.csv').open() as f:
        query_receipts = [r for r in csv.DictReader(f) if r['status'] in {'done','error'}]
    billed = sum(int(r['billed'] or 0) for r in query_receipts)
    analysis = billed*RATE/TIB
    if not (ROOT/'temporary-storage.json').exists():
        storage_receipt(ROOT)
    storage = read(ROOT/'temporary-storage.json')
    check(set(storage['tables'])=={r['purpose'] for r in query_receipts
                                  if r['status']=='done' and r['purpose'].endswith('_temp')},
          'Temporary storage receipt omits a completed table')
    temporary = storage['estimated_usd_through_expiry']
    cost = dict(billed_bytes=billed,bigquery_jobs=len(query_receipts),analysis_usd=analysis,temporary_storage_upper_usd=temporary,
                incremental_estimated_usd=analysis+temporary,cumulative_estimated_usd=prior+analysis+temporary,
                remaining_usd=BUDGET-prior-analysis-temporary,vertex_ai_calls=0)
    check(cost['remaining_usd']>0,'Run exceeds the budget')
    summary = dict(published=False,baseline=release['release_id'],evidence_pair_counts=result('36pairs_audit'),
                   merges=merge,holds=holds,byline_states=states,profile_counts=projected_profiles,redirects=redirect,cost=cost)
    if established_first:
        protection=metrics('45retained_holds_audit')
        check(protection==dict(held_bylines=holds['held_bylines'],held_profiles=holds['held_profiles'],
                               moved_held_bylines=0,protected_profile_moves=0),'A remaining hold was changed')
        corrections=metrics('45b_correction_audit')
        check(corrections==dict(corrections=release['orcid_corrections'],evidence_error=0,owner_collision=0),
              'A published ORCID correction or its separate coauthor was lost')
        stages=result('45c_phase_audit')
        check(not any(int(r['anchor_moves_in_first_stage']) for r in stages),'An established anchor moved during attachment')
        summary.update(established_attachments=metrics('38c_attachment_audit'),merge_stages=stages,
                       preserved_orcid_corrections=corrections,retained_holds_audit=protection)
    else:
        summary.update(frame=metrics('16frames_audit'),generic=metrics('29generic_audit'),account_screen=result('22account_screen_audit'),
                       named_cases=result('45named_cases_audit'))
    render(summary)
    summary['draft_tables'] = receipts
    summary['hold_archive'] = archive_holds(receipts['holds']['table'],holds['proposed_clear_profiles'],holds['proposed_clear_bylines'])
    directory = ROOT/'draft-sql'
    directory.mkdir(exist_ok=True)
    for path in (Path(__file__).with_name('post_correction_draft_sql')).glob('*.sql'):
        sql = path.read_text().replace('__BASE__',f"{PROJECT}.{release['release_id']}")
        for symbol,kind in (('__ROUTES__','routes'),('__HOLD_RELEASES__','holds')):
            sql = sql.replace(symbol,'`'+receipts[kind]['table'].replace(':','.',1)+'`')
        write_sql(directory,path.stem,sql)
    save(ROOT/'cost-summary.json',cost)
    save(ROOT/'review-reports.json',summary)
    print(dict(bylines=states,merges=merge,holds=holds,cost=cost),flush=True)


if __name__=='__main__':
    os.umask(0o077)
    main()
