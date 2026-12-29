"""Incremental automation stages with a conservative provisional-profile fallback."""
from .authorship_review_cases import SEED_CANDIDATE_REASON, prepare_batch, provisional_ref
from .adjudication_context import compare_context
from .compatible_names import compare
from .evidence import norm, orcid
from .incremental_review import account_names, candidate_block, resolve_batch
from .missing_orcid import affiliation_words
from .rules import RARE, TEAM_LIMIT, full_name

POLICY = 'automation-first-pilot-v1'


def affiliations(values):
    return {words for raw in values if raw and len(words := affiliation_words(raw)) >= 4}


def team(row):
    if not row or int(row['n']) > TEAM_LIMIT:
        return None
    return {p['block'] for p in row['collaborators']
            if p['block'] and full_name(p['block']) and int(p['frequency']) <= RARE}


def heuristic(case, raw_rows, public_evidence=None):
    """Derive contextual comparisons without using a seed or inferring a missing ORCID."""
    account, name = account_names(case)
    focal = next((r for r in raw_rows.get(case['paper']['work_id'], [])
                  if int(r['k']) == case['author_offset']), None)
    incoming_aff = affiliations(case['raw_affiliations'])
    incoming_team = team(focal)
    evidence = []
    for p in sorted(case['candidates'], key=lambda p: p['profile_ref']):
        other = orcid(p.get('orcid'))
        names = {p.get('name'), *p.get('aliases', [])} - {None, ''}
        comparisons = {compare(name, alias)[0] for alias in names}
        candidate_rows = [r for work in p['works'] for r in raw_rows.get(work['work_id'], [])
                          if other and orcid(r['raw_orcid']) == other and r['raw_name']
                          and (work.get('author_offset') is None or int(r['k'])==work['author_offset'])
                          and compare(r['raw_name'], p.get('name'))[0] == 'compatible']
        candidate_aff = affiliations([a for r in candidate_rows for a in r['raw_affiliations']])
        catalog_aff = affiliations([a.get('name') for a in p['affiliations']])
        shared_count = None
        peer_teams = [values for r in candidate_rows if (values := team(r)) is not None]
        if incoming_team is not None and peer_teams:
            shared_count = max(len(incoming_team & values) for values in peer_teams)
        supports_baseline = any(
            incoming_team is not None and (peer := team(r)) is not None and len(incoming_team & peer) >= 2
            and incoming_aff & affiliations(r['raw_affiliations']) for r in candidate_rows)
        evidence.append(dict(
            candidate_ref=p['profile_ref'],
            retrieved_only_by_openalex_id=set(p.get('reasons', [])) == {SEED_CANDIDATE_REASON},
            blocked=bool(candidate_block(case, p, p['works'])
                                                        or account and other and account != other
                                                        or 'conflict' in comparisons),
            exact_full_name=bool(full_name(norm(name)) and any(norm(name) == norm(alias) for alias in names)),
            compatible_full_name=bool(comparisons and comparisons == {'compatible'}),
            same_valid_raw_account=bool(account and other and account == other),
            raw_affiliation_match=bool(incoming_aff & candidate_aff),
            catalog_affiliation_match=bool(incoming_aff & catalog_aff),
            comparable_peer_bylines=len(candidate_rows), shared_rare_collaborators=shared_count,
            shadow_baseline=bool(supports_baseline),
        ))
        if public_evidence is not None:
            exact_focal = focal if focal and focal['ts'][:19].replace(' ','T')==case['source_updated_at'][:19] else None
            evidence[-1]['rich_context'] = compare_context(case,p,exact_focal,candidate_rows,public_evidence)
    return evidence


def resolve_automatically(batch, decisions_db=None, *, adjudicate, raw_rows=None, public_evidence=None):
    raw_rows = raw_rows or {}
    cases = prepare_batch(batch)
    rows = resolve_batch(batch, decisions_db)
    by_case = {row['case_id']: row for row in rows}
    items = dict(zip(cases, batch['cases'], strict=True))
    for case_id, case in cases.items():
        row = by_case[case_id]
        row.update(automation_policy=POLICY, heuristic=[], ai={'status': 'not_needed'},
                   needs_review=False, hold=row['action'] == 'hold', review_reason=None)
        if row['action'] == 'existing_profile' or row['reason'] == 'saved_review':
            row.update(profile_state='existing' if row['action']=='existing_profile' else 'new',
                       automatic_anchor_eligible=True)
            continue
        if row['action'] == 'new_profile' and case.get('candidate_search_complete') is True:
            row.update(profile_state='new', automatic_anchor_eligible=True)
            continue

        # Use the complete supplied candidate work list for duplicate checks, as in the rule pass.
        candidates = {p['profile_ref']: p['works'] for p in items[case_id]['candidates']}
        compare_case = dict(case, candidates=[dict(p, works=candidates[p['profile_ref']])
                                              for p in case['candidates']])
        features = heuristic(compare_case, raw_rows, public_evidence)
        row['heuristic'] = features
        feature_pool = [f for f in features if not f['blocked'] and (
            not f['retrieved_only_by_openalex_id'] or f['compatible_full_name'] or f['raw_affiliation_match']
            or f['catalog_affiliation_match'] or f['shared_rare_collaborators']
            or f.get('rich_context',{}).get('publisher_position')=='authenticated_position'
            or f.get('rich_context',{}).get('public_work_claim')=='owner')]
        if public_evidence is not None:
            def priority(candidate):
                rich = candidate['rich_context']
                return (rich['publisher_position']!='authenticated_position', not candidate['same_valid_raw_account'],
                        rich['public_work_claim']!='owner', not candidate['compatible_full_name'],
                        rich['public_employment']!='dated_match', not candidate['raw_affiliation_match'],
                        -(rich['rare_collaborators_repeated'] or 0), candidate['candidate_ref'])
            feature_pool.sort(key=priority)
            for candidate in feature_pool[:12]:
                candidate['case_context'] = dict(search_complete=case.get('candidate_search_complete') is True,
                    shortlist_truncated=len(feature_pool)>12,has_usable_raw_orcid=bool(account_names(case)[0]),
                    has_raw_affiliation=bool(case['raw_affiliations']),candidate_count=len(features),
                    eligible_candidate_count=len(feature_pool))
        feature_pool = feature_pool[:12]
        if row['hold']:
            row['ai'] = {'status': 'protected_hold'}
        elif feature_pool:
            proposal = adjudicate(feature_pool)
            # Context-only evidence remains a proposal until independently calibrated.
            # The protected exact account/name route is implemented in resolve_batch.
            row['ai'] = proposal
        else:
            row['ai'] = {'status': 'no_unblocked_candidate'}

        reason = 'candidate_search_incomplete' if row['action'] == 'new_profile' else row['reason']
        row.update(action='provisional_profile', profile_ref=provisional_ref(case),
                   profile_state='provisional', needs_review=True, review_reason=reason,
                   automatic_anchor_eligible=False)
        qualifier = (' The AI recommendation is available for review.'
                     if row['ai'].get('status') == 'completed' and row['ai'].get('verdict') == 'LINK'
                     else '')
        row['explanation'] += (' A separate provisional profile preserves this authorship for review.'
                               + qualifier)
    return rows
