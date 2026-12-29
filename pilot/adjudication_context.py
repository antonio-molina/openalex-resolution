"""Local evidence comparisons for the second Gemini prompt. Raw values stay local."""
from collections import Counter
from datetime import date
from hashlib import sha256

from .authorship_review_cases import read
from .compatible_names import compare
from .evidence import norm, orcid, require
from .institution_resolve import temporal_status
from .missing_orcid import affiliation_words
from .orcid_review import byline, doi, orcid_path, record
from .rules import RARE, TEAM_LIMIT, full_name

PEER_LIMIT = 5


def verified_public_archive(root):
    """Read the fixed ORCID and publisher receipts after checking their recorded digests."""
    manifest = root/'source-sha256.txt'
    if not manifest.exists():
        return {}, {}
    hashes = {p:h for line in manifest.read_text().splitlines() for h,p in [line.split(None,1)]}

    def verified(path):
        relative = str(path.relative_to(root))
        require(sha256(path.read_bytes()).hexdigest()==hashes.get(relative), 'Public evidence receipt changed')

    owners = {}
    records = root/'records'
    for works in sorted(records.glob('*.works.json')):
        account = orcid(works.name.removesuffix('.works.json'))
        employment = records/f'{orcid_path(account)}.employments.json'
        if not employment.exists():
            continue
        verified(works)
        verified(employment)
        owners[account] = record(records, account)['works']
    publishers = {}
    for path in sorted((root/'crossref').glob('*.json')):
        verified(path)
        message = read(path)['message']
        publishers[doi(message['DOI'])] = message.get('author', [])
    return owners, publishers


def paper_date(value):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def year_gap(focal, peer):
    if not focal or not peer:
        return None
    gap = abs(focal.year-peer.year)
    return 0 if gap == 0 else 1 if gap <= 2 else 2 if gap <= 5 else 3


def aff_signatures(values):
    return {parts for raw in values if raw and len(parts := affiliation_words(raw)) >= 4}


def affiliation_contains(label, values):
    parts = affiliation_words(label)
    return len(parts)>=2 and any(
        parts == raw[i:i+len(parts)] for raw in values for i in range(len(raw)-len(parts)+1))


def observed_team(row):
    if row is None or int(row['n']) > TEAM_LIMIT:
        return None
    return {p['block'] for p in row['collaborators']
            if p['block'] and full_name(p['block']) and int(p['frequency']) <= RARE}


def categorical_match(left, right):
    return norm(left)==norm(right) if left and right else None


def catalog_affiliation(profile, raw_tokens, target_date):
    observed = [a for a in profile['affiliations']
                if a.get('source')=='Observed on assigned papers' and a.get('name')]
    if not raw_tokens or not observed:
        return 'unavailable'
    status = 'unconfirmed'
    for affiliation in observed:
        if affiliation_contains(affiliation['name'], raw_tokens):
            start = paper_date(affiliation.get('first_observed'))
            end = paper_date(affiliation.get('last_observed'))
            if target_date and start and end and start<=target_date<=end:
                return 'observed_date_match'
            status = 'match_timing_unconfirmed'
    return status


def public_context(focal, case, profile, raw_aff, public):
    account = orcid(profile.get('orcid'))
    owners, publishers = public
    identifier = doi(case['paper'].get('doi'))
    published_authors = publishers.get(identifier)
    claim = 'unavailable'
    if account in owners and identifier:
        statements = owners[account].get(identifier, {}).values()
        claim = 'absent'
        for statement in statements:
            source = statement['source']
            origin = (source.get('assertion-origin-orcid') or {}).get('path')
            reporter = (source.get('source-orcid') or {}).get('path')
            if orcid(origin or reporter) == account:
                claim = 'owner'
                break
            claim = 'third_party'
    publisher = 'unavailable'
    if focal is not None and account and published_authors:
        comparison = byline(focal, published_authors, account)
        publisher = 'unconfirmed'
        if comparison['aligns']:
            publisher = 'authenticated_position' if comparison['authenticated_offsets'] else 'reported_position'

    employment = None
    matches = [a for a in profile['affiliations']
               if a.get('source') == 'Archived public ORCID employment' and a.get('owner_asserted') is True]
    when = case['paper'].get('date')
    if matches and raw_aff:
        employment = 'unconfirmed'
        for item in matches:
            if affiliation_contains(item.get('name'), raw_aff):
                timing = temporal_status(when, item.get('start'), item.get('end'))
                if timing == 'supported':
                    employment = 'dated_match'
                    break
                employment = 'date_uncertain'
    return claim, publisher, employment


def compare_context(case, profile, focal, candidate_rows, public):
    name = case['raw_author'].get('name')
    aliases = sorted({n for n in profile.get('aliases', []) if n and n != profile.get('name')})
    alias_verdicts = Counter(compare(name, alias)[0] for alias in aliases)
    raw = aff_signatures(case['raw_affiliations'])
    raw_tokens = {affiliation_words(text) for text in case['raw_affiliations'] if text}
    target_date = paper_date(case['paper'].get('date'))
    target_team = observed_team(focal)
    # Choose peer evidence near the authorship date. Stable work ID breaks ties.
    ordered = {}
    for peer in candidate_rows:
        ordered.setdefault(peer['id'], []).append(peer)
    # Exclude works where the evidence did not locate a distinct author position.
    distinct_works = [rows[0] for rows in ordered.values()
                      if len(rows)==1 and rows[0]['id'] != case['paper']['work_id']]
    def order(row):
        peer_date = paper_date(row.get('pub'))
        return (abs((peer_date-target_date).days) if peer_date and target_date else float('inf'),
                -(peer_date.toordinal() if peer_date else 0), row['id'])
    unique = {}
    for peer in sorted(distinct_works,key=order):
        publication = doi(peer.get('doi'))
        unique.setdefault(('doi',publication) if publication else ('work',peer['id']),peer)
    peers, recurring = [], Counter()
    for peer in list(unique.values())[:PEER_LIMIT]:
        peer_aff = aff_signatures(peer['raw_affiliations'])
        peer_team = observed_team(peer)
        shared = None if target_team is None or peer_team is None else target_team & peer_team
        if shared is not None:
            recurring.update(shared)
        peers.append(dict(
            year_gap=year_gap(target_date, paper_date(peer.get('pub'))),
            raw_affiliation_match=bool(raw & peer_aff) if raw and peer_aff else None,
            rare_collaborator_overlap=len(shared) if shared is not None else None,
            same_topic=categorical_match(focal.get('topic') if focal else None, peer.get('topic')),
            same_venue=categorical_match(case['paper'].get('venue'), peer.get('venue')),
        ))
    claim, publisher, employment = public_context(focal, case, profile, raw_tokens, public)
    work_gaps = [gap for w in profile['works']
                 if (gap := year_gap(target_date, paper_date(w.get('date')))) is not None]
    target_account = orcid(case['raw_author'].get('orcid'))
    candidate_account = orcid(profile.get('orcid'))
    return dict(
        name_operation=compare(name, profile.get('name'))[1],
        compatible_aliases=alias_verdicts['compatible'], uncertain_aliases=alias_verdicts['unknown'],
        # These summarize recorded candidates and their available evidence, never verified identity counts.
        candidate_works=int(profile.get('works_count',len(profile['works']))),
        closest_known_work_gap=min(work_gaps) if work_gaps else None,
        comparable_peers=len(unique),
        rare_collaborators_repeated=sum(count>=2 for count in recurring.values()) if any(
            p['rare_collaborator_overlap'] is not None for p in peers) else None,
        account_relation='same' if target_account and candidate_account==target_account
        else 'different' if target_account and candidate_account else 'unavailable',
        public_work_claim=claim,publisher_position=publisher,public_employment=employment,
        catalog_affiliation=catalog_affiliation(profile,raw_tokens,target_date),peers=peers,
    )
