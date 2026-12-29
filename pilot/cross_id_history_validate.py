"""Score and independently check the bounded current-release cross-ID panel."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from math import sqrt
import os
import re
from urllib.parse import urlencode

from . import orcid_misalignment_evidence as service
from .cross_id_history_extract import ROOT
from .extract import check
from .full_export import temporary_table
from .missing_orcid_history import HistoryIndex, POLICY, Paper
from .missing_orcid_history_validation import render
from .newest_profile_truth import classify, distinct_positions, project_person
from .orcid_review import orcid_path
from .publish_2026 import digest, read
from .representative_history_truth import contacts, owner_works, pmc_group
from .scope_reconciliation import save
from .seed_affiliation_review_html import write_report

EMAIL = re.compile(r'[\w.+-]+@[\w.-]+')
PAIR_CAP = 480
WORK_CAP = 1200
ACCOUNT_CAP = 550


def key(row):
    return int(row['w']), int(row['k']), row['ts']


def export(audit_stage='23redirect_audit'):
    path = ROOT / 'evidence.json'
    if path.exists():
        check(digest(path) == read(ROOT / 'evidence-export.json')['sha256'], 'Existing export changed')
        return
    receipt = read(ROOT / 'results' / f'{audit_stage}.json')[0]
    count = int(receipt['evidence_rows'])
    check(0 < count <= 200_000, 'Bounded evidence export exceeded')
    ref = temporary_table(read(ROOT / 'results/22evidence_temp.json')['job'])
    data = {}
    for batch in service.pages(ref, count, ('payload',), page=900):
        for (payload,) in batch:
            row = json.loads(payload)
            row['raw_affiliations'] = [EMAIL.sub('[email redacted]', a) for a in row['raw_affiliations'] or [] if a]
            check(key(row) not in data, 'Duplicate exact evidence')
            data[key(row)] = row
    check(len(data) == count, 'Evidence paging was incomplete')
    save(path, [data[k] for k in sorted(data)])
    save(ROOT / 'evidence-export.json', dict(rows=count, sha256=digest(path)))


def prepare(row):
    return dict(row, work_id=f"https://openalex.org/W{row['w']}", source_updated_at=row['ts'],
                author_offset=int(row['k']), effective_orcid=row['account'])


def panel():
    evidence = {key(row): prepare(row) for row in read(ROOT / 'evidence.json')}
    histories = defaultdict(list)
    by_pointer = {}
    for row in evidence.values():
        histories[row['ref']].append(row)
        by_pointer[row['work_id'], row['source_updated_at'], row['author_offset']] = row
    profiles = {ref: dict(profile_ref=ref, state='established' if all(r['state'] == 'grouped' for r in rows) else 'provisional',
                          hold=any(r['explicit_hold'] or r['state'] == 'grouped_on_hold' for r in rows), works=rows)
                for ref, rows in histories.items()}
    return evidence, histories, by_pointer, profiles


def compact_candidate(candidate, history):
    papers = sorted(history, key=lambda row: (row['publication_date'] or '', row['work_id']), reverse=True)
    names = sorted({row['raw_name'] for row in papers if row['raw_name']})
    affiliations = sorted({aff for row in papers for aff in row['raw_affiliations']})
    years = sorted({row['y'] for row in papers})
    summary = dict(works=len({row['work_id'] for row in papers}), names=names[:12], affiliations=affiliations[:12],
                   years=[years[0], years[-1]], orcids=sorted({row['account'] for row in papers if row['account']}),
                   recent=[Paper.from_row(row).pointer() for row in papers[:5]])
    return dict(candidate, profile_summary=summary)


def score(panel_size=1140):
    evidence, histories, by_pointer, profiles = panel()
    by_position = {(w, k): row for (w, k, _), row in evidence.items()}
    check(len(by_position) == len(evidence), 'Selected works include duplicate byline positions')
    results, comparisons = [], []
    for case in read(ROOT / 'results/19target_gate.json'):
        source = by_position[int(case['w']), int(case['k'])]
        # The CLI formats TIMESTAMP columns to seconds. The JSON payload preserves
        # the exact timestamp from the SQL join and provides the occurrence key.
        check(source['ts'][:19].replace('T', ' ') == case['ts'][:19],
              'Panel timestamp differs from the selected exact evidence')
        cohort = case['cohort']
        case_id = sha256(repr(key(source)).encode()).hexdigest()[:20]
        held = cohort == 'hold_control' or bool(source['explicit_hold'])
        target = dict(source, hold=held)
        if cohort == 'masked_orcid_control':
            target['effective_orcid'] = None
        elif not held:
            check(not target['effective_orcid'], 'Usable ORCID leaked into genuine missing cohort')
        if held:
            result = HistoryIndex([]).decide(target)
        elif case['gate'] != 'score':
            result = dict(policy=POLICY, action='defer', profile_ref=None, reason=case['gate'],
                          byline=Paper.from_row(target).pointer(), ranked=[])
        else:
            refs = case['candidates'] or []
            check(all(ref in profiles for ref in refs), 'Candidate history missing')
            inventory = [profiles[ref] for ref in refs]
            if cohort == 'masked_orcid_control':
                inventory = [dict(p, works=[row for row in p['works'] if key(row) != key(source)])
                             for p in inventory]
            index = HistoryIndex(inventory)
            result = index.decide(target)
        result.update(case_id=case_id, cohort=cohort, retained_ref=source['ref'],
                      published_source_state=source['state'], name_frame_refs=int(case['name_frame_refs']))
        if result['action'] == 'propose_attachment':
            best = next(row for row in result['ranked'] if row['profile_ref'] == result['profile_ref'])
            check(profiles[best['profile_ref']]['state'] == 'established'
                  and not profiles[best['profile_ref']]['hold'] and not held, 'Proposed hold or invalid recipient')
            history = histories[best['profile_ref']]
            seeds = {row['seed'] for row in history if row['seed']}
            result['seed_relation'] = ('shared' if source['seed'] in seeds else
                                       'different' if source['seed'] and seeds else 'unavailable')
            result['same_published_profile'] = source['ref'] == best['profile_ref']
            witnesses = []
            for group in best['evidence']:
                for record in group:
                    work = record['work']
                    witnesses.append(by_pointer[work['work_id'], work['source_updated_at'], work['author_offset']])
            references = {'proposal': witnesses}
        else:
            references = {}
        if cohort == 'masked_orcid_control':
            references['masked_expected'] = histories[source['ref']]
        for arm, witnesses in references.items():
            ordered = sorted(witnesses, key=lambda r: (not bool(r['account']), not bool(r['doi']),
                                                         r['work_id'], r['author_offset']))
            seen = {service.clean_doi(source['doi'])}
            for peer in ordered:
                peer_doi = service.clean_doi(peer['doi'])
                if peer['w'] == source['w'] or not peer_doi or peer_doi in seen:
                    continue
                comparisons.append(dict(case_id=case_id, arm=arm, a=source, b=peer))
                seen.add(peer_doi)
                if len(seen) == 3:
                    break
        displayed = sorted(result['ranked'], key=lambda row: row['profile_ref'] != result['profile_ref'])[:5]
        display_refs = {candidate['profile_ref'] for candidate in displayed}
        result['ranked'] = [compact_candidate(c, histories[c['profile_ref']])
                            if c['profile_ref'] in display_refs else c for c in result['ranked']]
        results.append(result)
    check(len(results) == panel_size and len({r['case_id'] for r in results}) == panel_size, 'Unexpected panel')
    save(ROOT / 'decisions.json', results)
    save(ROOT / 'truth-pairs.json', comparisons)
    print(Counter((r['cohort'], r['action']) for r in results), flush=True)
    print(f'{len(comparisons)} blinded public comparison pairs', flush=True)


def collect(*, prior_public=None, pairs_file='truth-pairs.json'):
    path = ROOT / 'public-validation-evidence.json'
    if path.exists():
        return
    service.ROOT = ROOT
    pairs = read(ROOT / pairs_file)
    dois = sorted({d for p in pairs for r in (p['a'], p['b']) if (d := service.clean_doi(r['doi']))})
    check(len(pairs) <= PAIR_CAP and len(dois) <= WORK_CAP, 'Public metadata envelope exceeded')
    previous = read(prior_public) if prior_public else {}
    public = defaultdict(list, {d: records for d, records in previous.get('doi_evidence', {}).items() if d in dois})
    new_dois = [d for d in dois if not public.get(d)]
    crossref = service.Service('crossref', 1.15 if prior_public else 0.8)

    def metadata(group):
        url = service.CROSSREF + '?' + urlencode({'filter': ','.join('doi:' + d for d in group),
                                                    'rows': len(group), 'select': 'DOI,author'})
        return crossref.fetch(url, crossref_position_evidence)

    with ThreadPoolExecutor(max_workers=4) as pool:
        batches = list(pool.map(metadata, service.batches(new_dois, 18)))
        pmc = list(pool.map(pmc_group, service.batches(new_dois, 12)))
    for batch in batches:
        for d, item in (batch.get('data') or {}).items():
            authors = [dict(first=a['name'], last=None, account=a['account'], authenticated=a['authenticated'],
                            unique_contacts=a.get('unique_contacts', [])) for a in item['authors']]
            public[d].append(dict(source=item['source'], authors=authors))
    for batch in pmc:
        for d, item in batch['found'].items():
            public[d].append(item)
    accounts = {row['account'] for pair in pairs for row in (pair['a'], pair['b']) if row['account']}
    accounts.update(pair['profile_account'] for pair in pairs if pair.get('profile_account'))
    for pair in pairs:
        for row in (pair['a'], pair['b']):
            accounts.update(item['account'] for item in distinct_positions(public, row, service.clean_doi(row['doi']))
                            if item.get('account'))
    check(len(accounts) <= ACCOUNT_CAP, 'Public ORCID metadata envelope exceeded')
    registry = service.Service('orcid', 0.3)
    people = {a: r for a, r in previous.get('people', {}).items() if a in accounts and r['status'] == 'ok'}
    works = {a: r for a, r in previous.get('owner_works', {}).items() if a in accounts and r['status'] == 'ok'}
    pending = accounts - (people.keys() & works.keys())

    def account_record(account):
        person = registry.fetch('https://pub.orcid.org/v3.0/' + orcid_path(account) + '/person', project_person)
        return account, person, owner_works(account)[1]

    with ThreadPoolExecutor(max_workers=5) as pool:
        receipts = list(pool.map(account_record, sorted(pending)))
    people.update({a: p for a, p, _ in receipts})
    works.update({a: w for a, _, w in receipts})
    save(path, dict(doi_evidence=dict(public), people=people, owner_works=works,
                    requests=dict(crossref_batches=len(batches), pubmed_batches=len(pmc),
                                  orcid_person=len(receipts), orcid_works=len(receipts)),
                    coverage=dict(dois=len(dois), crossref_records=sum(len(r.get('data') or {}) for r in batches),
                                  pubmed_records=sum(len(r['found']) for r in pmc),
                                  orcid_person_ok=sum(p['status'] == 'ok' for _, p, _ in receipts),
                                  orcid_works_ok=sum(w['status'] == 'ok' for _, _, w in receipts)),
                    crossref_status=[b['status'] for b in batches], pmc_status=[b['status'] for b in pmc]))


def crossref_position_evidence(payload):
    """Keep only email fingerprints unique to one author on the deposited work."""
    records = service.crossref_items(payload)
    for item in payload.get('message', {}).get('items', []):
        record = records.get(service.clean_doi(item.get('DOI')))
        if not record:
            continue
        fingerprints = [contacts([a['name'] for a in author.get('affiliation') or [] if a.get('name')])
                        for author in item.get('author', [])]
        counts = Counter(token for position in fingerprints for token in position)
        for author, position in zip(record['authors'], fingerprints, strict=True):
            author['unique_contacts'] = [token for token in position if counts[token] == 1]
    return records


def labels(*, pairs_file='truth-pairs.json'):
    metadata = read(ROOT / 'public-validation-evidence.json')
    public = metadata['doi_evidence']
    labels = defaultdict(list)
    for pair in read(ROOT / pairs_file):
        left, right = pair['a'], pair['b']
        label = classify(left, dict(right, account=right['account'] or pair.get('profile_account')),
                         public, metadata['owner_works'], metadata['people'])
        negative = separately_authenticated_coauthors(left, right, public)
        if negative and label['verdict'] != 'verified_match':
            label = dict(verdict='verified_mismatch', reason='separately_authenticated_coauthor_positions',
                         sources=negative)
        elif negative:
            label = dict(verdict='unverified', reason='conflicting_independent_identity_evidence', sources=negative)
        labels[pair['case_id'], pair['arm']].append(dict(label, left=left['doi'], right=right['doi']))
    output = []
    for (case_id, arm), rows in sorted(labels.items()):
        verified = {r['verdict'] for r in rows} - {'unverified'}
        output.append(dict(case_id=case_id, arm=arm,
                           verdict=verified.pop() if len(verified) == 1 else 'unverified', comparisons=rows))
    save(ROOT / 'independent-labels.json', output)


def separately_authenticated_coauthors(left, right, public):
    """Two distinct authenticated accounts coexist as distinct positions on one of the papers."""
    dois = [service.clean_doi(row['doi']) for row in (left, right)]
    if not all(dois) or dois[0] == dois[1]:
        return []
    IDs = [{a['account'] for a in distinct_positions(public, row, d) if a['authenticated'] and a['account']}
           for row, d in zip((left, right), dois, strict=True)]
    if len(IDs[0]) != 1 or len(IDs[1]) != 1 or IDs[0] == IDs[1]:
        return []
    accounts = IDs[0] | IDs[1]
    return sorted({record['source'] for d in dois for record in public.get(d, [])
                   if accounts <= {a['account'] for a in record['authors'] if a['authenticated']}})


def wilson(success, total):
    if not total:
        return None
    p, z = success / total, 1.96
    d = 1 + z*z/total
    middle = (p + z*z/(2*total))/d
    width = z*sqrt((p*(1-p)+z*z/(4*total))/total)/d
    return [max(0, middle - width), min(1, middle + width)]


def select(rows):
    buckets = defaultdict(list)
    for row in rows:
        buckets[row['cohort'], row['reason'], row.get('archived_label')].append(row)
    for bucket in buckets.values():
        bucket.sort(key=lambda row: sha256(row['case_id'].encode()).hexdigest())
    # Round-robin outcomes to show rare decisions alongside large failure categories.
    return [bucket[i] for i in range(max(map(len, buckets.values()), default=0))
            for bucket in buckets.values() if len(bucket) > i][:100]


def report(labels_file='independent-labels.json'):
    receipts = {(r['case_id'], r['arm']): r for r in read(ROOT / labels_file)}
    truth = {key: record['verdict'] for key, record in receipts.items()}
    decisions = read(ROOT / 'decisions.json')
    cohorts = {}
    for cohort in sorted({row['cohort'] for row in decisions}):
        rows = [r for r in decisions if r['cohort'] == cohort]
        accepted = [r for r in rows if r['action'] == 'propose_attachment']
        counts = Counter(truth.get((r['case_id'], 'proposal'), 'unverified') for r in accepted)
        known = counts['verified_match'] + counts['verified_mismatch']
        controls = [r for r in rows if truth.get((r['case_id'], 'masked_expected')) == 'verified_match']
        for r in accepted:
            r['archived_label'] = truth.get((r['case_id'], 'proposal'), 'unverified')
            checks = receipts.get((r['case_id'], 'proposal'), {}).get('comparisons', [])
            r['verification_reasons'] = sorted({item['reason'] for item in checks})
            r['verification_sources'] = sorted({url for item in checks for url in item.get('sources', [])})
        cohorts[cohort] = dict(sample=len(rows), with_history_candidates=sum(bool(r['ranked']) for r in rows),
            proposals=len(accepted), reasons=dict(Counter(r['reason'] for r in rows)),
            proposal_coverage=len(accepted)/len(rows), proposal_coverage_wilson_95=wilson(len(accepted), len(rows)),
            proof_labels=counts, observed_precision=counts['verified_match']/known if known else None,
            observed_precision_wilson_95=wilson(counts['verified_match'], known),
            all_proposal_precision_bounds=([counts['verified_match']/len(accepted),
                1-counts['verified_mismatch']/len(accepted)] if accepted else None),
            proposal_seed_relation=dict(Counter(r['seed_relation'] for r in accepted)),
            verified_different_seed=sum(r['seed_relation'] == 'different' and r['archived_label'] == 'verified_match'
                                        for r in accepted),
            independently_verified_expected_profiles=len(controls),
            verified_expected_profiles_recovered=sum(r['profile_ref'] == r['retained_ref'] for r in controls))
    positives = [r for r in decisions if r['action'] == 'propose_attachment']
    deferred = [r for r in decisions if r['action'] != 'propose_attachment']
    totals = dict(cohorts=cohorts, panel_size=len(decisions), proposals=len(positives), deferred=len(deferred))
    save(ROOT / 'summary.json', totals)
    for filename, title, pool in (
        ('profile-additions.html', 'Proposed profile additions', positives),
        ('retained-or-rejected.html', 'Retained or rejected bylines', deferred),
    ):
        examples = select(pool)
        description = (f'{len(examples)} examples of {len(pool)} outcomes. Examples are stratified by cohort, '
                       'rule and verification label. Masked controls are analytical and all assignments are proposals.')
        write_report(ROOT / filename, title, description, [render(row) for row in examples])
    print(totals, flush=True)


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=('export', 'score', 'collect', 'labels', 'report'))
    globals()[parser.parse_args().stage]()
