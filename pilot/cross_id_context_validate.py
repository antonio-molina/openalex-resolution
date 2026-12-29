"""Score the context-first recheck and extend independent proof for earlier proposals."""
import argparse
from collections import Counter
import csv
import os

from . import cross_id_history_validate as validation
from .cross_id_context_extract import COHORT_SIZE, PRIOR, ROOT
from .extract import check
from .missing_orcid_history import Paper
from .orcid_misalignment_evidence import clean_doi
from .publish_2026 import read
from .scope_reconciliation import save


def earlier_verification_candidates():
    earlier = read(PRIOR / 'decisions.json')
    older_labels = {(r['case_id'], r['arm']): r['verdict'] for r in read(PRIOR / 'independent-labels.json')}
    initial_pairs = {(r['case_id'], clean_doi(r['b']['doi'])) for r in read(PRIOR / 'truth-pairs.json')
                     if r['arm'] == 'proposal'}
    validation.ROOT = PRIOR
    _, histories, by_pointer, _ = validation.panel()
    validation.ROOT = ROOT
    supplemental = []
    for case in earlier:
        case_id = case['case_id']
        if (case['cohort'] not in {'random_missing', 'name_enriched_missing'} or case['action'] != 'propose_attachment'
                or older_labels.get((case_id, 'proposal'), 'unverified') != 'unverified'):
            continue
        target = case['byline']
        source = by_pointer[target['work_id'], target['source_updated_at'], target['author_offset']]
        seed_doi = clean_doi(source['doi'])
        if not seed_doi:
            continue
        winner = next(r for r in case['ranked'] if r['profile_ref'] == case['profile_ref'])
        accounts = {r['account'] for r in histories[case['profile_ref']] if r['account']}
        account = next(iter(accounts)) if len(accounts) == 1 else None
        pointers = [item['work'] for group in winner['evidence'] for item in group]
        rows = [by_pointer[p['work_id'], p['source_updated_at'], p['author_offset']] for p in pointers]
        ordered = sorted(rows, key=lambda row: ((case_id, clean_doi(row['doi'])) in initial_pairs,
                                                not bool(row['account']), row['work_id'], row['author_offset']))
        seen = {seed_doi}
        for peer in ordered:
            doi = clean_doi(peer['doi'])
            if not doi or doi in seen:
                continue
            if (case_id, doi) in initial_pairs and (peer['account'] or not account):
                continue
            supplemental.append(dict(case_id=case_id, arm='earlier_proposal_extension', a=source, b=peer,
                                     profile_account=account))
            seen.add(doi)
            if len(seen) >= 3:
                break
    return supplemental


def verification_candidates():
    new = read(ROOT / 'truth-pairs.json')
    new_decisions = {row['case_id']: row for row in read(ROOT / 'decisions.json')}
    for pair in new:
        case = new_decisions[pair['case_id']]
        recipient = next(row for row in case['ranked'] if row['profile_ref'] == case['profile_ref'])
        accounts = recipient['profile_summary']['orcids']
        if len(accounts) == 1:
            pair['profile_account'] = accounts[0]
    supplemental = earlier_verification_candidates()
    save(ROOT / 'verification-pairs.json', new + supplemental)
    print(f'{len(new)} pairs for new proposals and {len(supplemental)} additional pairs for earlier proposals',
          flush=True)


def prior_public_cache():
    previous = PRIOR / 'public-validation-evidence.json'
    earlier = ROOT / 'earlier-proof/public-validation-evidence.json'
    if not earlier.exists():
        return previous
    before, extra = read(previous), read(earlier)
    cache = {key: dict(before[key], **extra[key]) for key in ('doi_evidence', 'people', 'owner_works')}
    path = ROOT / 'public-verification-cache.json'
    save(path, cache)
    return path


def context_checks():
    validation.ROOT = ROOT
    evidence, _, _, _ = validation.panel()
    by_position = {(w, k): row for (w, k, _), row in evidence.items()}
    audits = []
    for row in read(ROOT / 'results/24context_audit.json'):
        paper = Paper.from_row(by_position[int(row['w']), int(row['k'])])
        audits.append(dict(w=row['w'], k=row['k'],
                           missing_institution_keys=sorted(paper.institutions - set(row['institutions'])),
                           missing_coauthor_keys=sorted(paper.coauthors - set(row['coauthors']))))
    check(len(audits) == COHORT_SIZE, 'Unexpected number of context inputs')
    save(ROOT / 'context-parity.json', audits)
    check(not any(r['missing_institution_keys'] or r['missing_coauthor_keys'] for r in audits),
          'A target context key was lost in candidate generation')


def verify_cross_id_witnesses():
    """Compare additional distinct witnesses for the actual different-ID proposals."""
    validation.ROOT = ROOT
    _, _, by_pointer, _ = validation.panel()
    initial = read(ROOT / 'independent-labels.json')
    inspected = {}
    for pair in read(ROOT / 'truth-pairs.json'):
        inspected.setdefault(pair['case_id'], set()).add(clean_doi(pair['b']['doi']))
    pairs = []
    for case in read(ROOT / 'decisions.json'):
        if case.get('seed_relation') != 'different':
            continue
        byline = case['byline']
        left = by_pointer[byline['work_id'], byline['source_updated_at'], byline['author_offset']]
        recipient = next(c for c in case['ranked'] if c['profile_ref'] == case['profile_ref'])
        accounts = recipient['profile_summary']['orcids']
        profile_account = accounts[0] if len(accounts) == 1 else None
        pointers = [item['work'] for group in recipient['evidence'] for item in group]
        peers = [by_pointer[p['work_id'], p['source_updated_at'], p['author_offset']] for p in pointers]
        seen = inspected.get(case['case_id'], set()) | {clean_doi(left['doi']), None}
        initial_count = len(seen)
        for right in sorted(peers, key=lambda row: (not bool(row['account']), row['work_id'], row['author_offset'])):
            doi = clean_doi(right['doi'])
            if doi in seen:
                continue
            seen.add(doi)
            pairs.append(dict(case_id=case['case_id'], arm='proposal', a=left, b=right,
                              profile_account=profile_account))
            if len(seen) == initial_count + 3:
                break
    folder = ROOT / 'additional-cross-id-proof'
    folder.mkdir(exist_ok=True)
    save(folder / 'truth-pairs.json', pairs)
    validation.ROOT = folder
    validation.collect(prior_public=ROOT / 'public-validation-evidence.json')
    validation.labels()
    supplemental = read(folder / 'independent-labels.json')
    merged = {(r['case_id'], r['arm']): r for r in initial}
    for verdict in supplemental:
        key = verdict['case_id'], verdict['arm']
        original = merged.get(key, dict(verdict='unverified', comparisons=[]))
        observed = {original['verdict'], verdict['verdict']} - {'unverified'}
        merged[key] = dict(verdict, verdict=observed.pop() if len(observed) == 1 else 'unverified',
                           comparisons=original['comparisons'] + verdict['comparisons'])
    save(ROOT / 'independent-labels-extended.json', [merged[key] for key in sorted(merged)])
    saved = ROOT / 'initial-verification'
    saved.mkdir(exist_ok=True)
    for name in ('summary.json', 'profile-additions.html', 'retained-or-rejected.html', 'review-reports.json'):
        path = ROOT / name
        if path.exists() and not (saved / name).exists():
            path.rename(saved / name)
    print(f'{len(pairs)} additional comparisons for {len(supplemental)} different-ID proposals', flush=True)


def finalize():
    validation.ROOT = ROOT
    labels_file = ('independent-labels-extended.json' if (ROOT / 'independent-labels-extended.json').exists()
                   else 'independent-labels.json')
    validation.report(labels_file=labels_file)
    earlier = [r for r in read(ROOT / labels_file) if r['arm'] == 'earlier_proposal_extension']
    previous_cohorts = read(PRIOR / 'summary.json')['cohorts']
    unverified = sum(previous_cohorts[cohort]['proof_labels'].get('unverified', 0)
                     for cohort in ('random_missing', 'name_enriched_missing'))
    earlier_summary = dict(previously_unverified=unverified, rechecked=len(earlier),
                           labels=dict(Counter(r['verdict'] for r in earlier)))
    old = {(r['w'], r['k']): int(r['name_frame_refs']) for r in read(ROOT / 'baseline-panel.json')}
    gate = read(ROOT / 'results/19target_gate.json')
    context = read(ROOT / 'results/24context_audit.json')
    stage = dict(prior_name_refs=sum(old.values()), contextual_refs=sum(int(r['name_frame_refs']) for r in gate),
                 cases_with_contextual_refs=sum(int(r['name_frame_refs']) > 0 for r in gate),
                 cases_with_institution_refs=sum(int(r['institution_refs']) > 0 for r in context),
                 cases_with_coauthor_refs=sum(int(r['coauthor_refs']) > 0 for r in context),
                 gate_counts=dict(Counter(r['gate'] for r in gate)))
    save(ROOT / 'retrieval-summary.json', dict(context=stage, earlier_verification=earlier_summary))
    with (ROOT / 'cost-ledger.csv').open() as stream:
        costs = list(csv.DictReader(stream))
    ledger = read(ROOT / 'budget.json')
    analysis = float(costs[-1]['cumulative_usd'])
    temp = read(ROOT / 'temporary-storage.json')['estimated_usd_through_expiry']
    billed = sum(int(r['billed'] or 0) for r in costs if r['status'] in {'done', 'error'})
    total = analysis + temp + ledger['prior_usd']
    save(ROOT / 'cost-summary.json', dict(billed_bytes=billed, analysis_estimated_usd=analysis,
         temporary_storage_estimated_usd=temp, ai_usd=0, paid_public_metadata_usd=0,
         incremental_estimated_usd=analysis + temp, cumulative_estimated_usd=total,
         remaining_estimated_usd=ledger['limit_usd'] - total, budget_usd=ledger['limit_usd']))
    summary = read(ROOT / 'summary.json')
    save(ROOT / 'review-reports.json', dict(mode='review_only', total_cases=COHORT_SIZE,
         profile_additions=dict(path='profile-additions.html', examples=min(100, summary['proposals']),
                                total=summary['proposals']),
         retained_or_rejected=dict(path='retained-or-rejected.html', examples=min(100, summary['deferred']),
                                   total=summary['deferred'], new_profiles=0),
         previous_proposal_verification=earlier_summary, remaining_budget_usd=ledger['limit_usd'] - total))


def main(stage):
    validation.ROOT = ROOT
    if stage == 'extract-local':
        validation.export(audit_stage='23a_redirect_audit')
        context_checks()
        validation.score(panel_size=COHORT_SIZE)
        verification_candidates()
    elif stage == 'verify-earlier':
        pairs = earlier_verification_candidates()
        folder = ROOT / 'earlier-proof'
        folder.mkdir(exist_ok=True)
        save(folder / 'truth-pairs.json', pairs)
        validation.ROOT = folder
        validation.collect(prior_public=PRIOR / 'public-validation-evidence.json')
        validation.labels()
        print(f'{len(pairs)} additional witness comparisons on earlier proposals', flush=True)
    elif stage == 'verify':
        validation.collect(prior_public=prior_public_cache(), pairs_file='verification-pairs.json')
        validation.labels(pairs_file='verification-pairs.json')
    elif stage == 'verify-cross-id':
        verify_cross_id_witnesses()
    else:
        finalize()


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=('extract-local', 'verify-earlier', 'verify', 'verify-cross-id', 'report'))
    main(parser.parse_args().stage)
