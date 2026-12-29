"""Assemble a bounded review batch from the existing local OpenAlex evidence."""
from collections import defaultdict
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3

from .evidence import key, orcid, read_extract, require
from .profile_bundle import readonly

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = 'singular-ally-404614.openalex_sept26.works_raw'
SEED_CANDIDATE_REASON = 'Original OpenAlex author ID appears on an authorship assigned to this profile'


def read(path):
    return json.loads(path.read_text())


def digest(value):
    encoded = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'))
    return hashlib.sha256(encoded.encode()).hexdigest()


def provisional_ref(case):
    return 'scitility-provisional:' + digest(case['occurrence'])


def read_catalog(path):
    db = sqlite3.connect(readonly(path), uri=True)
    db.row_factory = sqlite3.Row
    return closing(db)


def doi_key(value):
    return (value or '').strip().lower().removeprefix('https://doi.org/').removeprefix('http://doi.org/')


def local_papers(rows, review):
    titles = {}
    for path in sorted((review/'orcid'/'crossref').glob('*.json')):
        item = read(path).get('message', {})
        if item.get('DOI') and item.get('title'):
            titles[doi_key(item['DOI'])] = item['title'][0]
    return {r['id']: dict(work_id=r['id'], date=r['pub'], doi=r['doi'], venue=r['venue'],
                         title=titles.get(doi_key(r['doi']))) for r in rows}


def match_refs(db, rows):
    accounts = {a for r in rows if (a := orcid(r['raw_orcid']))}
    names = {r['raw_name'] for r in rows if r['raw_name']}
    matched = defaultdict(list)
    # Scan the compact profile catalog once. The published archive has no name or ORCID index.
    for ref, name, account in db.execute('SELECT profile_ref, canonical_name, orcid FROM group_profiles'):
        compact = account.replace('-', '')
        if compact in accounts:
            matched['account', compact].append(ref)
        if name in names:
            matched['name', name].append(ref)
    return matched


def seed_candidate_refs(row, seed_profiles):
    """Return all observed profiles for a seed only when the byline lacks a usable ORCID."""
    if orcid(row['raw_orcid']) or not row['seed']:
        return ()
    return tuple(sorted(seed_profiles.get(row['seed'], ())))


def archived_versions(db, rows):
    versions = {}
    for row in rows:
        found = db.execute('SELECT source_updated_at, LENGTH(dispositions) FROM work_versions WHERE work_id=?',
                           (row['id'],)).fetchone()
        # The panel recorded timestamps to the second. Require the same work, second and byline length.
        if (found and found[0][:19].replace('T', ' ') == row['ts'][:19].replace('T', ' ')
                and found[1] == int(row['n'])):
            versions[key(row)] = found[0]
    return versions


def archived_seed_profiles(db, rows, versions):
    by_seed, memberships = defaultdict(set), {}
    for row in rows:
        occurrence = key(row)
        if occurrence not in versions:
            continue
        member = db.execute('SELECT profile_ref FROM group_memberships WHERE work_id=? AND author_offset=?',
                            (row['id'], int(row['k']))).fetchone()
        if member:
            memberships[occurrence] = member[0]
            if row['seed']:
                by_seed[row['seed']].add(member[0])
    return by_seed, memberships


def candidate(db, institutions, profiles, papers, labels, ref):
    row = db.execute('SELECT * FROM group_profiles WHERE profile_ref=?', (ref,)).fetchone()
    members = db.execute('SELECT work_id,author_offset FROM group_memberships WHERE profile_ref=?', (ref,)).fetchall()
    require(len(members) == row['works'], 'Candidate membership count differs from the catalog')
    works = [dict(papers.get(work_id, {'work_id':work_id}),author_offset=offset) for work_id,offset in members]
    affiliations = [
        dict(name=labels.get(r['institution_id']), institution_id=r['institution_id'],
             first_observed=r['first_observed'], last_observed=r['last_observed'],
             source='Observed on assigned papers')
        for r in institutions.execute('SELECT * FROM profile_institutions WHERE profile_ref=?', (ref,))
    ]
    affiliations.extend(
        dict(name=claim['organization'], role=claim.get('role'), department=claim.get('department'),
             start=claim.get('start'), end=claim.get('end'), url=claim.get('public_url'),
             owner_asserted=claim.get('owner_asserted'),
             source='Archived public ORCID employment')
        for claim in profiles.get(ref, [])
    )
    return dict(profile_ref=ref, name=row['canonical_name'], orcid=row['orcid'],
                aliases=[a['name'] for a in json.loads(row['aliases_json'])],
                state=row['profile_state'], works=works, affiliations=affiliations)


def archived_batch(reports, *, all_panel=False):
    pilot, review = reports/'pilot-01', reports/'validation-01'
    rows = read_extract(pilot)
    papers = local_papers(rows, review)
    pairs = read(review/'offline'/'split_pairs.json')
    peers = defaultdict(set)
    for pair in pairs:
        left, right = tuple(pair['left']), tuple(pair['right'])
        peers[left].add(right)
        peers[right].add(left)
    focal = sorted((r for r in rows if all_panel or key(r) in peers), key=key)
    assignments = {tuple(r['key']): r for r in read(pilot/'proposals'/'assignments.json')}
    profiles = {r['profile_ref']: r['public_orcid_claims']
                for r in read(reports/'institution-pilot-01'/'profile-affiliations.json')}
    labels = {i['id'].rsplit('/', 1)[-1]: i['label'] for r in rows for i in r['catalog']}
    release = read(reports/'publish-profiles-2014-2026-v1'/'release.json')['manifest']
    with (
        read_catalog(reports/'profile-consolidation-2014-2026'/'author-review.sqlite3') as db,
        read_catalog(reports/'institution-scale-2014-2026'/'profile-institution-review.sqlite3') as institutions,
    ):
        matched = match_refs(db, focal)
        versions = archived_versions(db, rows)
        seed_profiles, nearby = archived_seed_profiles(db, rows, versions)
        candidates, cases = {}, []
        for r in focal:
            occurrence = key(r)
            if occurrence in nearby or occurrence not in versions:
                continue
            refs = defaultdict(list)
            for ref in matched['account', orcid(r['raw_orcid'])]:
                refs[ref].append('Same reported ORCID')
            for ref in matched['name', r['raw_name']]:
                refs[ref].append('Exact catalog display name')
            for ref in seed_candidate_refs(r, seed_profiles):
                refs[ref].append(SEED_CANDIDATE_REASON)
            for peer in sorted(peers[occurrence]):
                if peer in nearby:
                    refs[nearby[peer]].append('Published profile contains a paired pilot authorship')
            options = []
            for ref, reasons in sorted(refs.items()):
                if ref not in candidates:
                    candidates[ref] = candidate(db, institutions, profiles, papers, labels, ref)
                options.append(dict(candidates[ref], reasons=list(dict.fromkeys(reasons))))
            cases.append(dict(
                paper=papers[r['id']], source_updated_at=versions[occurrence], author_offset=int(r['k']),
                raw_author=dict(name=r['raw_name'], orcid=r['raw_orcid'], seed=r['seed']),
                raw_affiliations=r['raw_affiliations'], review_flags=assignments[occurrence]['guards'],
                candidates=options,
            ))
    return dict(schema_version=1, batch_id='pilot-2026-panel' if all_panel else 'pilot-2026-ambiguities', snapshot=SNAPSHOT,
                catalog_revision=release['catalog_sha256'], cases=cases)


def prepare_batch(batch):
    """Make deterministic case and evidence identifiers for an archived or incoming batch."""
    require(batch['schema_version'] == 1, 'Unsupported batch schema')
    for field in ('batch_id', 'snapshot', 'catalog_revision'):
        require(isinstance(batch[field], str) and batch[field].strip(), f'Missing {field}')
    cases = {}
    for item in batch['cases']:
        paper, version, offset = item['paper'], item['source_updated_at'], item['author_offset']
        require(isinstance(paper['work_id'], str) and paper['work_id'].strip(), 'Missing work ID')
        parsed = datetime.fromisoformat(version)
        require(parsed.utcoffset() is not None, 'Work version needs a time zone')
        version = parsed.astimezone(timezone.utc).isoformat(timespec='microseconds').replace('+00:00', 'Z')
        require(type(offset) is int and offset >= 0, 'Invalid author offset')
        require(isinstance(item['raw_author'], dict) and isinstance(item['raw_affiliations'], list),
                'Missing raw byline evidence')
        occurrence = dict(snapshot=batch['snapshot'], work_id=paper['work_id'],
                          source_updated_at=version, author_offset=offset)
        case_id = digest(occurrence)
        require(case_id not in cases, 'Duplicate authorship in batch')
        options = {}
        for profile in item['candidates']:
            ref = profile['profile_ref']
            require(isinstance(ref, str) and ref.strip() and ref not in options, 'Invalid candidate reference')
            works = {work['work_id']: work for work in profile['works']}
            require(len(works) == len(profile['works']), 'Duplicate candidate work')
            ordered = sorted(works.values(), key=lambda w: w['work_id'])
            ordered.sort(key=lambda w: w.get('date') or '', reverse=True)
            revision = profile.get('revision') or digest(dict(profile, works=ordered))
            options[ref] = dict(profile, revision=revision, works=ordered[:5],
                                works_count=len(ordered),
                                dated_works=sum(bool(w.get('date')) for w in ordered))
        case = dict(item, case_id=case_id, occurrence=occurrence, source_updated_at=version,
                    candidates=list(options.values()),
                    catalog_revision=batch['catalog_revision'])
        cases[case_id] = dict(case, evidence_sha256=digest(case))
        automation = batch.get('automation_review', {}).get(case_id)
        if automation:
            require(automation['profile_ref'] == provisional_ref(case), 'Invalid provisional reference')
            cases[case_id]['automation_review'] = automation
    return cases
