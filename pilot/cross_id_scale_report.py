"""Audit and download the deterministic cross-ID draft and render both review reports."""
import argparse
from collections import defaultdict
import csv
import gzip
from hashlib import sha256
import json
import os
from shutil import copyfileobj
import sys

from .cross_id_scale import ROOT
from .extract import check
from .full_export import temporary_table
from .missing_orcid_history_validation import render
from .orcid_misalignment_evidence import pages
from .publish_2026 import digest, read
from .scope_reconciliation import save
from .seed_affiliation_review_html import write_report

DECLINE_EXPLANATIONS = {
    'no_contextual_postings': 'No profile shares the required name and coauthor or institution evidence.',
    'context_frame_bound': 'At least one name-and-context key matched more than 192 profile references.',
    'candidate_search_bound': 'The complete contextual shortlist exceeded 128 profiles.',
    'profile_history_bound': 'A shortlisted profile had more than 180 historical bylines, so the complete comparison was deferred.',
    'insufficient_potential_anchor': 'No established candidate had possible evidence on two different prior works.',
    'insufficient_independent_corroboration': 'The available profile histories did not corroborate the link on two separate publications.',
    'leading_profile_unavailable_as_anchor': 'The leading profile was provisional, held, or had conflicting ORCID evidence.',
    'competing_profiles_without_clear_lead': 'The leading candidate scored fewer than three points above the next plausible profile.',
    'batch_publication_collision': 'Multiple proposals would have assigned positions from the same publication to this profile.',
}
FINAL_RESULTS = {
    '42summary': '72final_summary',
    '43integrity': '73final_integrity',
    '44year_summary': '74final_year_summary',
    '46review_profiles': '76final_review_profiles',
    '48review_cases': '78final_review_cases',
    '50review_evidence': '80final_review_evidence',
    '54exact_archive_audit': '82final_exact_archive_audit',
    '94witness_audit': '85final_witness_audit',
    '95pilot_overlap': '86final_pilot_overlap',
    '99transport_audit': '84final_transport_audit',
}
ARCHIVE_FIELDS = ('w','k','source_updated_at','previous_ref','profile_ref','reason','points','runner_up',
                  'bound_used','publications','components','witnesses','explanation')
WITNESS_FIELDS = ('work_id','author_offset','source_updated_at','name_rule','publication_family',
                  'institution_signature_digests','coauthors')
POINT_FIELDS = ('papers','recurring_coauthor','institution_history','separate_signals','topic','date')
PART_ROWS = 192_000


def result(name):
    name = FINAL_RESULTS.get(name,name)
    return read(ROOT / 'results' / f'{name}.json')


def singleton(name):
    rows = result(name)
    check(len(rows) == 1, f'Missing singleton receipt {name}')
    return rows[0]


def expand_transport(record):
    row = dict(zip(ARCHIVE_FIELDS,json.loads(record),strict=True))
    row['components'] = dict(zip(POINT_FIELDS,row['components'],strict=True))
    row['witnesses'] = [dict(zip(WITNESS_FIELDS,witness,strict=True)) for witness in row['witnesses']]
    return json.dumps(row,ensure_ascii=False,separators=(',',':'))


def export_part(table, parts, start, size, *, prefetch=False):
    part = parts / f'{start:08d}.jsonl.gz'
    receipt = parts / f'{start:08d}.json'
    if receipt.exists():
        saved = read(receipt)
        check(saved['rows'] == size and saved['sha256'] == digest(part), 'Resumable archive part differs')
        return part,saved
    staged = part.with_suffix('.prefetch' if prefetch else '.partial')
    subtotal,xor = 0,0
    with gzip.open(staged,'wt',encoding='utf-8',newline='',compresslevel=3) as stream:
        for batch in pages(table,size,('payload',),page=12_000,start=start,workers=12):
            if batch:
                expand_transport(batch[0][0])
            for (record,) in batch:
                xor ^= int(sha256(record.encode()).hexdigest()[:15],16)
                stream.write(record+'\n')
                subtotal += 1
    check(subtotal == size,'Incomplete BigQuery archive part')
    if prefetch and start-archive_frontier(parts)<2*PART_ROWS:
        staged.unlink()
        return None,None
    staged.replace(part)
    saved = dict(rows=subtotal,fingerprint=xor,sha256=digest(part))
    save(receipt,saved)
    return part,saved


def archive_frontier(parts):
    start = 0
    while (parts / f'{start:08d}.json').exists():
        start += PART_ROWS
    return start


def prefetch_tail():
    """Fetch distant archive parts while the primary exporter reads from the front."""
    audit = singleton('99transport_audit')
    count = int(audit['row_count'])
    job = read(ROOT / 'results/83final_transport_temp.json')['job']
    parts = ROOT / '.archive-parts'
    check(read(parts/'source.json')==dict(job=job,count=count,proof_fingerprint=audit['fingerprint']),
          'Prefetch requires a matching active archive')
    table = temporary_table(job)
    prefetched = 0
    for start in reversed(range(0,count,PART_ROWS)):
        if start-archive_frontier(parts)<4*PART_ROWS:
            break
        if (parts / f'{start:08d}.json').exists():
            continue
        _,saved = export_part(table,parts,start,min(PART_ROWS,count-start),prefetch=True)
        if saved is not None:
            prefetched += saved['rows']
    print(f'Prefetched {prefetched:,} exact draft positions.',flush=True)


def archive():
    audit = singleton('99transport_audit')
    expected = int(audit['row_count'])
    check(expected==int(singleton('54exact_archive_audit')['row_count']), 'Archive transport row count differs')
    job = read(ROOT / 'results/83final_transport_temp.json')['job']
    table = temporary_table(job)
    output = ROOT / 'attachment-draft.jsonl.gz'
    receipt = ROOT / 'archive-receipt.json'
    if receipt.exists():
        existing = read(receipt)
        check(existing['sha256'] == digest(output) and existing['rows'] == expected,
              'Archive differs from its receipt')
        return existing
    parts = ROOT / '.archive-parts'
    parts.mkdir(exist_ok=True)
    save(parts / 'source.json', dict(job=job, count=expected, proof_fingerprint=audit['fingerprint']))
    fingerprint, count = 0, 0
    files = []
    for start in range(0,expected,PART_ROWS):
        size = min(PART_ROWS,expected-start)
        part,saved = export_part(table,parts,start,size)
        files.append(part)
        count += saved['rows']
        fingerprint ^= saved['fingerprint']
        if count == expected or (start // PART_ROWS) % 8 == 7:
            print(f'Archived {count:,} of {expected:,} exact draft positions.',flush=True)
    check(count == expected and fingerprint == int(audit['fingerprint'] or 0),
          'Archive and BigQuery fingerprint differ')
    temp = output.with_suffix('.partial.gz')
    with temp.open('wb') as stream:
        for part in files:
            with part.open('rb') as source:
                copyfileobj(source,stream,length=2**20)
    temp.replace(output)
    result = dict(path=output.name, sha256=digest(output), rows=count, fingerprint=fingerprint,job=job,
                  transport_bytes=int(audit['payload_bytes'] or 0), encoding='gzip JSONL of compact arrays',
                  fields=list(ARCHIVE_FIELDS), witness_fields=list(WITNESS_FIELDS), component_fields=list(POINT_FIELDS))
    save(receipt, result)
    return result


def pointer(row):
    return dict(work_id=f"https://openalex.org/W{row['w']}", source_updated_at=row['source_updated_at'],
                author_offset=int(row['k']), raw_name=row['raw_name'], title=row['title'],
                publication_date=row['publication_date'], doi=row['doi'],
                raw_affiliations=row['raw_affiliations'] or [], venue=row['venue'])


def review_rows():
    cases = result('48review_cases')
    profiles = {row['profile_ref']: row for row in result('46review_profiles')}
    evidence, recent, witnesses = {}, defaultdict(list), defaultdict(list)
    for row in result('50review_evidence'):
        item = pointer(row)
        if row['role'] == 'incoming':
            evidence[row['w'], row['k']] = item
        elif row['role'] == 'recent':
            recent[row['ref']].append(item)
        elif row['role'] == 'witness':
            witnesses[row['incoming_w'], row['incoming_k']].append(item)
    rows = []
    for case in cases:
        key = case['w'], case['k']
        proof = {(int(item['w']), int(item['k'])): item for item in json.loads(case['proof'] or '[]')}
        reasons = {'recurring_distinctive_coauthor': 'A distinctive coauthor recurs on separate supporting papers.',
                   'corroborating_institution_history': 'Separate supporting papers share a specific institution.',
                   'coauthor_and_institution_on_separate_papers': 'A coauthor and an institution match across separate supporting papers.'}
        current = evidence[key]
        candidates = []
        refs = [ref for ref in (case['best_ref'], case['rival_ref']) if ref]
        for index, ref in enumerate(refs):
            profile = profiles.get(ref, {})
            candidates_recent = recent[ref]
            supporting = []
            if index == 0:
                for peer in witnesses[key]:
                    work = int(peer['work_id'].split('/W')[-1])
                    matching = proof.get((work, peer['author_offset']), {})
                    supporting.append([dict(work=peer, name_rule=matching.get('name_rule'),
                                            shared_coauthors=matching.get('coauthors', []),
                                            shared_institutions=[])])
            names = [name for name in {profile.get('canonical_name'), *(p['raw_name'] for p in candidates_recent)} if name]
            matched = case['best_ref'] == ref
            candidates.append(dict(profile_ref=ref, score=int(case['points'] or 0) if matched else 'Rival',
                independent_publications=int(case['publications'] or 0) if matched else 'Other',
                blocking_reason='Identity hold' if profile.get('held') in (True, 'true') else None,
                components={}, evidence=supporting,
                profile_summary=dict(works=int(profile.get('works') or 0), names=sorted(names),
                    affiliations=sorted({a for p in candidates_recent for a in p['raw_affiliations']}),
                    years=[int(y) for y in (profile.get('first_year'), profile.get('last_year')) if y],
                    orcids=[profile['orcid']] if profile.get('orcid') else [], recent=candidates_recent)))
        row = dict(byline=current, action='defer' if case['decline'] else 'propose_attachment', reason=case['reason'],
                   profile_ref=case['best_ref'] if not case['decline'] else None, retained_ref=case['previous_ref'],
                   ranked=candidates, cohort='2014–2026 corpus draft')
        if case['decline']:
            row['explanation'] = DECLINE_EXPLANATIONS.get(case['decline'], case['decline'].replace('_', ' '))
        else:
            row['explanation'] = 'Compatible names. ' + reasons[case['reason']]
        rows.append(row)
    return rows


def summary(archive_receipt=None):
    counts = singleton('42summary')
    audit = {k: int(v) for k, v in singleton('43integrity').items()}
    universe = {k: int(v) for k, v in singleton('11inventory').items()}
    scope = {k: int(v) for k, v in singleton('92score_audit').items()}
    witnesses = {k: int(v) for k, v in singleton('94witness_audit').items()}
    complete = {}
    for part in range(4):
        for key, value in singleton(f'96ap{part}_completeness').items():
            complete[key] = complete.get(key, 0) + int(value or 0)
    complete['incomplete_histories'] = int(singleton('96b_history_completeness')['incomplete_histories'])
    check(not (complete['incomplete_shortlists'] or complete['incomplete_histories'])
          and complete['expected_candidate_scores'] == complete['actual_candidate_scores'] + complete['safely_pruned_candidates'],
          'The scored shortlist or profile history was incomplete')
    weak = {k:int(v) for k,v in singleton('97bound_audit').items()}
    repair = {k:int(v) for k,v in singleton('68recheck_audit').items()}
    effects = {k:int(v) for k,v in singleton('88recheck_effects').items()}
    check(repair['rechecks'] == repair['actual'] and not (repair['missing_scores'] or repair['invalid_remaining_bound'])
          and repair['bylines']==effects['rechecked_bylines'] and repair['rechecks']<=complete['safely_pruned_candidates'],
          'Repeated-token and collective-alias recheck failed')
    complete['actual_candidate_scores'] += repair['rechecks']
    complete['safely_pruned_candidates'] -= repair['rechecks']
    years = result('44year_summary')
    accepted = int(counts['accepted'])
    check(accepted == audit['attachments'] == audit['exact_positions']
          and not any(audit[k] for k in ('protected_moves', 'invalid_recipient', 'invalid_proof', 'retired_recipients')),
          'Draft safety audit failed')
    check(witnesses == {'audited_attachments': accepted, 'invalid': 0}, 'Draft witness positions failed audit')
    check(accepted == sum(int(r['proposed_attachments']) for r in years)
          and universe['pending_missing'] == scope['eligible_pending'] == sum(int(r['eligible_pending']) for r in years)
          and scope['gated'] == scope['unique_decisions'] == int(counts['counted_targets'])
          and scope['outside_pending'] == 0 and scope['unique_works'] == scope['work_headers'] == 54449202,
          'Corpus coverage audit failed')
    check(read(ROOT / 'inputs-before.json') == read(ROOT / 'inputs-after.json'), 'Published inputs changed')
    if archive_receipt is not None:
        check(archive_receipt['rows'] == accepted, 'Draft archive count differs')
    ledger = list(csv.DictReader((ROOT / 'cost-ledger.csv').open()))
    check(ledger[-1]['status'] == 'done', 'Cloud job still outstanding')
    budget = read(ROOT / 'budget.json')
    release = read(ROOT / 'baseline-manifest.json')
    analysis = float(ledger[-1]['cumulative_usd'])
    temp = read(ROOT / 'temporary-storage.json')['estimated_usd_through_expiry']
    total = analysis + temp + budget['prior_usd']
    check(total <= budget['limit_usd'], 'Cumulative budget exceeded')
    cost = dict(billed_bytes=sum(int(r['billed'] or 0) for r in ledger if r['status'] in {'done', 'error'}),
                analysis_usd=analysis, temporary_storage_usd=temp, ai_usd=0, publication_usd=0,
                incremental_estimated_usd=analysis+temp,cumulative_estimated_usd=total,
                remaining_estimated_usd=budget['limit_usd']-total)
    retained = universe['pending_missing'] - accepted
    data = dict(release=budget['release'], before=universe, candidates=counts, scope=scope, integrity=audit,
                years=years, after_draft=dict(accepted=accepted, pending_missing=retained,
                    provisional=universe['provisional']-accepted, established=universe['grouped']+universe['held']+accepted,
                    held=universe['held'], total=universe['positions'], redirects=release['profile_redirects']),
                cost=cost, no_contextual_postings=scope['eligible_pending']-scope['gated'],
                witnesses=witnesses,completeness=complete,pruning_audit=dict(initial=weak, recheck=repair, effects=effects),
                pilot_overlap=singleton('95pilot_overlap'))
    return data


def render_pair(accepted, retained):
    rows = review_rows()
    positive = [render(row) for row in rows if row['action'] == 'propose_attachment']
    deferred = [render(row) for row in rows if row['action'] == 'defer']
    write_report(ROOT / 'profile-additions.html', 'Proposed profile additions',
                 f'{len(positive)} stratified examples of {accepted:,} draft attachments. Current release preserved.',
                 positive)
    write_report(ROOT / 'retained-or-rejected.html', 'Retained or rejected bylines',
                 f'{len(deferred)} stratified examples of {retained:,} retained bylines. No new profiles were created.',
                 deferred)
    return dict(additions=dict(examples=len(positive),total=accepted),retained=dict(examples=len(deferred),total=retained))


def main():
    data = summary()  # Audit before downloading even a partial archive.
    rendered = render_pair(data['after_draft']['accepted'],data['after_draft']['pending_missing'])
    save(ROOT / 'review-reports.json', dict(rendered,costs=data['cost']))
    receipt = archive()
    data = summary(receipt)
    save(ROOT / 'summary.json', dict(data, archive=receipt, published=False))
    save(ROOT / 'cost-summary.json', data['cost'])
    print(data['after_draft'],data['cost'],flush=True)


if __name__ == '__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    action=parser.add_mutually_exclusive_group()
    action.add_argument('--expand',action='store_true',help='Stream the verified compact archive as JSON objects')
    action.add_argument('--prefetch-tail',action='store_true',help='Read distant archive parts alongside the primary export')
    options=parser.parse_args()
    if options.expand:
        with gzip.open(ROOT/'attachment-draft.jsonl.gz','rt',encoding='utf-8') as stream:
            for record in stream:
                sys.stdout.write(expand_transport(record)+'\n')
    elif options.prefetch_tail:
        prefetch_tail()
    else:
        main()
