"""Audit the hold-only overlay and render the two local decision reports."""
import csv
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import gzip
import io
import json
import os
from pathlib import Path

from .active_hold_review import BASELINE, ROOT
from .competing_profile_reports import profile_panel
from .established_subset_reports import card
from .extract import RATE, REGION, TIB, bq, check
from .full_export import temporary_table
from .provisional_seed_pilot_reports import sample
from .publish_2026 import digest, read, show
from .publish_replay import write_sql
from .representative_history_extract import storage_receipt
from .scope_reconciliation import save
from .seed_affiliation_review_html import e,external,write_report

REASONS = {
    'release_retraction_index_only': 'Release the legacy retraction-index flag. No independent identity or attribution safeguard remains.',
    'release_compatible_name_variants': 'Release the identity review flag. The complete checked name forms are compatible and the other safeguards passed.',
    'explicit_identity_or_orcid_case': 'An explicit identity or multiple-ORCID case still protects this profile.',
    'different_valid_orcids': 'The current membership and account evidence contain conflicting valid ORCIDs.',
    'incompatible_full_names': 'The supplied full-name evidence includes a clearly incompatible comparison.',
    'repeated_author_positions': 'A repeated author name or multiple relevant positions on one work still require review.',
    'duplicate_work_doi': 'Distinct work records share one DOI or a duplicate DOI safeguard was recorded earlier.',
    'missing_exact_evidence': 'The exact current or archived byline evidence is incomplete.',
    'missing_name_or_account_evidence': 'A required name form or account anchor is missing.',
    'historical_name_evidence_incomplete': 'The currently recoverable name history does not cover the historical trigger.',
    'name_comparison_limit': 'This name history exceeds the bounded comparison size.',
    'name_compatibility_unresolved': 'The available name forms do not establish compatibility under the current rules.',
}
ARCHIVE_COLUMNS=('profile_ref','previous_reason_code','held_bylines','decision','final_explanation','review_evidence_json')


def archive(expected_profiles,expected_bylines):
    table=temporary_table(read(ROOT/'results/25releases_temp.json')['job'])
    meta=show(table)
    expected=int(meta['numRows'])
    check(meta['location']==REGION and expected==expected_profiles,'Unexpected hold release archive')
    dest=ROOT/'release-overlay.ndjson.gz'
    receipt=ROOT/'release-overlay-archive.json'
    if receipt.exists():
        r=read(receipt)
        check(r['table']==table and r['profiles']==expected and r['bylines']==expected_bylines
              and digest(dest)==r['sha256'],'Archived release overlay differs from its receipt')
        return r
    page=6000

    def fetch(offset):
        n=min(page,expected-offset)
        for _ in range(3):
            result=bq('--format=csv','head','--table','--start_row='+str(offset),'--max_rows='+str(n),table)
            if result.returncode==0:
                rows=csv.reader(io.StringIO(result.stdout))
                check(tuple(next(rows,[]))==ARCHIVE_COLUMNS,'Unexpected hold release archive columns')
                part=list(rows)
                if len(part)==n:
                    return part
        raise RuntimeError(f'Could not retrieve all hold release rows at offset {offset}')

    temp=ROOT/'release-overlay.incomplete.ndjson.gz'
    observed=set()
    bylines=0
    with gzip.open(temp,'wt',encoding='utf-8',compresslevel=5) as out, ThreadPoolExecutor(max_workers=7) as pool:
        for part in pool.map(fetch,range(0,expected,page)):
            for values in part:
                record=dict(zip(ARCHIVE_COLUMNS,values,strict=True))
                ref=record['profile_ref']
                check(ref not in observed and record['decision'].startswith('release_')
                      and bool(record['final_explanation']),'Duplicate or invalid hold release')
                observed.add(ref)
                record['held_bylines']=int(record['held_bylines'])
                bylines+=record['held_bylines']
                json.loads(record['review_evidence_json'])
                out.write(json.dumps(record,ensure_ascii=False,separators=(',',':'))+'\n')
    check(len(observed)==expected and bylines==expected_bylines,'Archive does not reconcile to profile and byline counts')
    temp.replace(dest)
    r=dict(table=table,profiles=expected,bylines=bylines,archive=dest.name,sha256=digest(dest),
           expiration_ms=int(meta['expirationTime']),bytes=dest.stat().st_size)
    save(receipt,r)
    return r


def witness_panel(c,works):
    output=[]
    matches={(row['w'],row['k']):row for row in works}
    for side in ('left_witness','right_witness'):
        w=c.get(side)
        if not w or w.get('raw_name') is None:
            continue
        matched=matches.get((w.get('w'),w.get('k')),{}) if w.get('origin')=='current_works_raw' else {}
        description=external(f"https://openalex.org/W{w['w']}",matched.get('title') or f"W{w['w']}") if w.get('w') else 'Published profile name'
        details=' · '.join(v for v in (w.get('origin','').replace('_',' '),
                         'byline offset '+str(w['k']) if w.get('k') is not None else '',w.get('ts') or '') if v)
        output.append(f'<p>{e(w["raw_name"])} · {description}<br><span class="muted">{e(details)}</span></p>')
    if not output:
        return '<p>No name comparison was recoverable for display.</p>'
    return ''.join(output)


def render(result):
    by_ref=defaultdict(list)
    for r in read(ROOT/'results/29review_rows.json'):
        by_ref[r['profile_ref']].append(dict(r,work_id=f'https://openalex.org/W{r["w"]}',raw_name=r['raw_name'] or '',
                                            author_offset=int(r['k']),source_updated_at=r['ts'],publication_year=int(r['y']),
                                            affiliations=r['affiliations'] or [],raw_orcid=None))
    cases=read(ROOT/'results/30review_cards.json')
    cards={True:[],False:[]}
    for decision in cards:
        selected=sample([c for c in cases if (str(c['release_hold']).casefold()=='true')==decision],
                        lambda c:c['decision'],lambda c:c['profile_ref'])
        for c in selected:
            ref=c['profile_ref']
            members=[r for r in by_ref[ref] if r['role']=='member']
            check(members,'Hold report missing profile work')
            incoming=max(members,key=lambda r:(r.get('publication_date') or '',r['work_id']))
            account=c.get('account') or ''
            aliases=list(dict.fromkeys(r['raw_name'] for r in members if r['raw_name']))
            profile=dict(profile_ref=ref,canonical_name=c['canonical_name'],
                         orcid='-'.join(account[i:i+4] for i in range(0,len(account),4)),
                         works=int(c['held_bylines']),first_year=min(r['publication_year'] for r in members),
                         last_year=max(r['publication_year'] for r in members),
                         aliases_json=json.dumps([dict(name=name) for name in aliases]))
            details=(f'<p>Established reference stays the same. {int(c["held_bylines"]):,} held bylines.</p>'
                     f'<p>Published reason · {e(c["reason_code"].replace("_"," "))}.</p>')
            if c['blockers']:
                detailed=''.join(f'<li>{e(REASONS[label])}</li>' for label in c['blockers'])
                details+=f'<h3>Recorded safeguards</h3><ul>{detailed}</ul>'
            panel=profile_panel(profile,members,ref).replace('Surviving profile ·','Existing profile ·')
            panel=panel.replace(f' · {profile["works"]:,} works · ',f' · {profile["works"]:,} held bylines · ')
            if int(c['held_bylines'])>len(members):
                panel=panel.replace('</section>','<p class="muted">Dates shown summarize the sampled recent works.</p></section>')
            rendered=card(incoming,'Hold release proposed' if decision else 'Hold retained',
                          REASONS[c['decision']],panel,witness_panel(c,by_ref[ref]),details)
            cards[decision].append(rendered.replace(' · raw ORCID not recorded · byline offset',' · byline offset'))
    reports=[]
    for decision,file,title,counter in (
        (True,'holds-proposed-for-release.html','Holds proposed for release','released'),
        (False,'holds-retained.html','Holds retained','retained'),
    ):
        count=result[counter]
        write_report(ROOT/file,title,
                     f'{count["bylines"]:,} bylines across {count["profiles"]:,} existing profiles. '
                     'Examples are selected by reason. Existing byline references are preserved.',cards[decision])
        reports.append(dict(path=file,examples=len(cards[decision])))
    return reports


def summarize(archive_overlay=True):
    check(read(ROOT/'inputs-before.json')==read(ROOT/'inputs-after.json'),'Published input pins changed')
    baseline=read(BASELINE/'release.json')['manifest']
    counts=read(ROOT/'results/22decision_counts.json')
    integrity={k:int(v) for k,v in read(ROOT/'results/24integrity.json')[0].items()}
    released=Counter()
    retained=Counter()
    reasons=[]
    for row in counts:
        r=dict(decision=row['decision'],previous_reason=row['reason_code'],
               bylines=int(row['bylines']),profiles=int(row['profiles']))
        dst=released if str(row['release_hold']).casefold()=='true' else retained
        dst.update(bylines=r['bylines'],profiles=r['profiles'])
        reasons.append(r)
    check(int(integrity['positions'])==int(integrity['unique_positions'])==baseline['existing_assigned_holds']
          and integrity['released_positions']==released['bylines'] and integrity['retained_positions']==retained['bylines']
          and not any(integrity[k] for k in ('missing_decisions','released_blocked_positions','explicit_case_positions_released',
                                           'explicit_case_profiles_released')),'Draft released a protected or incompletely matched byline')
    audit={k:int(v) for k,v in read(ROOT/'results/31full_overlay_audit.json')[0].items()}
    check(audit==dict(positions=baseline['authorships'],
                      grouped=baseline['established_bylines']-retained['bylines'],
                      grouped_on_hold=retained['bylines'],provisional=baseline['provisional_bylines'],
                      released=released['bylines'],invalid=0),'Projected assignment states or explanations failed parity')
    storage_receipt(ROOT)
    with (ROOT/'cost-ledger.csv').open() as stream:
        completed=[row for row in csv.DictReader(stream) if row['status'] in {'done','error'}]
    billed=sum(int(row['billed'] or 0) for row in completed)
    estimated=billed*RATE/TIB
    storage=read(ROOT/'temporary-storage.json')['estimated_usd_through_expiry']
    prior=read(ROOT/'starting-cost.json')['cumulative_estimated_usd']
    expense=dict(billed_bytes=billed,bigquery_jobs=len(completed),analysis_usd=estimated,
                 temporary_storage_upper_usd=storage,incremental_estimated_usd=estimated+storage,
                 cumulative_estimated_usd=prior+estimated+storage,
                 remaining_usd=150-prior-estimated-storage,vertex_ai_calls=0)
    check(expense['remaining_usd']>0,'Run budget exceeded')
    result=dict(state='audited_unpublished',baseline=baseline['release_id'],released=dict(released),
                retained=dict(retained),reasons=reasons,blockers=read(ROOT/'results/23blocker_counts.json'),
                integrity=integrity,byline_states=audit,cost=expense)
    if archive_overlay:
        result['portable_release_overlay']=archive(released['profiles'],released['bylines'])
    result['reports']=render(result)
    save(ROOT/'cost-summary.json',expense)
    save(ROOT/'review-reports.json',result)
    draft=ROOT/'draft-sql'
    draft.mkdir(exist_ok=True)
    table=temporary_table(read(ROOT/'results/25releases_temp.json')['job']).replace(':','.',1)
    base='singular-ally-404614.'+baseline['release_id']
    templates=Path(__file__).with_name('active_hold_review_draft_sql')
    for template in sorted(templates.glob('*.sql')):
        write_sql(draft,template.stem,template.read_text().replace('__BASE__',base).replace('__RELEASES__',table))
    print(result,flush=True)


if __name__=='__main__':
    os.umask(0o077)
    summarize()
