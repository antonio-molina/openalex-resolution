"""Apply a bounded incremental authorship policy to a pinned local evidence batch."""
from collections import Counter, defaultdict
from contextlib import closing, nullcontext
from itertools import combinations
import sqlite3

from .authorship_review import DecisionConflict, decision_for
from .authorship_review_cases import digest, doi_key, prepare_batch
from .compatible_names import compare
from .evidence import norm, orcid

POLICY = 'incremental-compatible-name-pilot-v1'
GROUP_CUES = {'consortium', 'committee', 'collaboration', 'investigators', 'network'}
PROTECTED_FLAGS = {'sensitive', 'earlier_sensitive', 'same_name_twice', 'global_orcid_review'}


def account_names(case):
    author = case['raw_author']
    return orcid(author.get('orcid')), author.get('name')


def result(case, action, reason, explanation, *, ref=None, evidence=None):
    return dict(case_id=case['case_id'], occurrence=case['occurrence'], paper=case['paper'],
                raw_author=case['raw_author'], input_evidence_sha256=case['evidence_sha256'],
                policy=POLICY, action=action, profile_ref=ref, reason=reason,
                evidence=evidence or {}, explanation=explanation)


def candidate_block(case, candidate, works):
    paper = case['paper']
    if candidate.get('state') != 'grouped':
        return 'The candidate profile is on hold or its active state is unknown.'
    if any(w['work_id'] == paper['work_id'] for w in works):
        return 'The candidate already has a position on this work.'
    doi = doi_key(paper.get('doi'))
    if doi and any(doi_key(w.get('doi')) == doi for w in works):
        return 'The candidate already has an assigned work with this DOI.'
    return None


def resolve_batch(batch, decisions_db=None):
    cases = prepare_batch(batch)
    input_items = dict(zip(cases, batch['cases'], strict=True))
    by_account = defaultdict(list)
    for case in cases.values():
        account, _ = account_names(case)
        if account:
            by_account[account].append(case)
    ambiguous_accounts = {}
    for account, members in by_account.items():
        names = {account_names(c)[1] for c in members}
        works = [c['paper']['work_id'] for c in members]
        dois = [d for c in members if (d := doi_key(c['paper'].get('doi')))]
        if len(set(works)) != len(works) or len(set(dois)) != len(dois):
            ambiguous_accounts[account] = ('hold', 'repeated_work_or_doi', 'This account appears twice on one work or DOI in the batch.')
        else:
            comparisons = [compare(a, b)[0] for a, b in combinations(sorted(names, key=lambda n: n or ''), 2)]
            if 'conflict' in comparisons:
                ambiguous_accounts[account] = ('hold', 'incompatible_batch_names', 'The batch reports clearly different names on this ORCID.')
            elif 'unknown' in comparisons:
                ambiguous_accounts[account] = ('unresolved', 'indeterminate_batch_names', 'The byline names on this ORCID are not all demonstrably compatible.')
    assignments = [resolve_case(case, input_items[case_id], batch, ambiguous_accounts, decisions_db)
                   for case_id, case in cases.items()]
    targets = defaultdict(list)
    for row in assignments:
        if row['profile_ref']:
            targets[row['profile_ref']].append(row)
    for group in targets.values():
        work_counts = Counter(row['paper']['work_id'] for row in group)
        doi_counts = Counter(doi_key(row['paper'].get('doi')) for row in group if doi_key(row['paper'].get('doi')))
        for row in group:
            if work_counts[row['paper']['work_id']] > 1 or doi_counts[doi_key(row['paper'].get('doi'))] > 1:
                row.update(action='hold', profile_ref=None, reason='duplicate_target_work',
                           explanation='Multiple assignments would put this profile on the same work or DOI.')
    return assignments


def resolve_case(case, item, batch, ambiguous_accounts, decisions_db):
    account, name = account_names(case)
    options = case['candidates']
    works = {p['profile_ref']: p['works'] for p in item['candidates']}
    context = batch.get('account_context', {}).get(case['case_id'], {})
    try:
        reviewed = decision_for(decisions_db, case) if decisions_db is not None else None
    except DecisionConflict:
        return result(case, 'hold', 'stale_review', 'Saved review evidence changed. A fresh review is needed.')

    flags = set(case.get('review_flags', []))
    if flags and (reviewed is None or flags & PROTECTED_FLAGS):
        return result(case, 'hold', 'source_review_guard', 'Existing source guards require review: ' +
                      ', '.join(sorted(flags)).replace('_', ' ') + '.', evidence={'flags': sorted(flags)})
    if context.get('repeated_work') or context.get('sensitive'):
        return result(case, 'hold', 'source_review_guard', 'The source records a repeated position or sensitive attribution.')
    if account in ambiguous_accounts:
        return result(case, *ambiguous_accounts[account])
    if reviewed:
        if reviewed['action'] == 'assign_candidate':
            chosen = next(p for p in options if p['profile_ref'] == reviewed['profile_ref'])
            if blocked := candidate_block(case, chosen, works[chosen['profile_ref']]):
                return result(case, 'hold', 'review_target_protected', blocked)
        return result(case, 'existing_profile' if reviewed['action'] == 'assign_candidate' else 'new_profile',
                      'saved_review', reviewed['rationale'], ref=reviewed['profile_ref'],
                      evidence={'decision_id': reviewed['decision_id'], 'action': reviewed['action']})

    if not account:
        return result(case, 'unresolved', 'no_valid_raw_orcid', 'No structurally valid raw ORCID supports an automatic assignment.')
    if not context.get('scope_checked') or context.get('other_unchecked_names'):
        return result(case, 'unresolved', 'account_context_incomplete',
                      'The batch does not enumerate enough evidence to reconcile the other byline names on this account.')
    if compare(name, name)[0] != 'compatible' or GROUP_CUES.intersection(norm(name).split()):
        return result(case, 'unresolved', 'insufficient_full_name', 'The byline is too abbreviated or may name a group.')

    same = [p for p in options if orcid(p.get('orcid')) == account]
    if len(same) > 1:
        return result(case, 'hold', 'competing_same_account_profiles',
                      'More than one catalog profile reports this ORCID. A reviewer must resolve the competing profiles.',
                      evidence={'candidate_profiles': [p['profile_ref'] for p in same]})
    if same:
        profile = same[0]
        ref = profile['profile_ref']
        names = sorted({n for n in [profile.get('name'), *profile.get('aliases', [])] if n})
        comparisons = [{'profile_name': n, 'verdict': verdict, 'operation': operation}
                       for n in names for verdict, operation in [compare(name, n)]]
        evidence = {'account': account, 'name_comparisons': comparisons, 'candidate_profile': ref}
        if blocked := candidate_block(case, profile, works[ref]):
            return result(case, 'hold', 'candidate_protected', blocked, evidence=evidence)
        if any(c['verdict'] == 'conflict' for c in comparisons):
            return result(case, 'hold', 'incompatible_profile_names',
                          'The same ORCID appears with a clearly different name on the candidate profile.', evidence=evidence)
        if not comparisons or any(c['verdict'] != 'compatible' for c in comparisons):
            return result(case, 'unresolved', 'candidate_name_requires_review',
                          'This ORCID matches the candidate, but its recorded names need more evidence.', evidence=evidence)
        matched = next((c for c in comparisons if c['profile_name'] == profile.get('name')), comparisons[0])
        operation = matched['operation']
        explanations = {'normalized_name': 'Their full names match after normalization.',
                        'punctuation': 'Their name tokens match after punctuation normalization.',
                        'diacritics': 'Their name tokens match after folding diacritics.',
                        'token_order': 'Both bylines contain the same full-name tokens in a different order.',
                        'initials_or_omitted_tokens': 'Matching full-name tokens support the abbreviated or shorter form.'}
        return result(case, 'existing_profile', operation,
                      f'“{name}” reports the same ORCID as “{matched["profile_name"]}”. {explanations[operation]}',
                      ref=ref, evidence=evidence)
    if options:
        return result(case, 'unresolved', 'candidate_without_confirmed_account',
                      'The catalog has name or context candidates, but none shares the valid raw ORCID.')
    ref = 'scitility-pilot:' + digest({'policy': POLICY, 'snapshot': case['occurrence']['snapshot'], 'orcid': account})
    return result(case, 'new_profile', 'no_catalog_candidate',
                  f'“{name}” has a valid raw ORCID and a usable full name. The pinned catalog produced no applicable candidate.',
                  ref=ref, evidence={'account': account, 'provisional': True})


def read_saved(path):
    if not path.exists():
        return nullcontext(None)
    db = sqlite3.connect(path.resolve().as_uri()+'?mode=ro', uri=True)
    return closing(db)
