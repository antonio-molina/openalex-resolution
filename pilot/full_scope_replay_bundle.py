"""Private review overlay for the exact-scope replay and the preserved release."""
from collections import Counter, defaultdict
from collections.abc import Mapping
from itertools import chain
import json
from pathlib import Path
import sqlite3

from .extract import check
from .evidence import norm, orcid
from .full_scope_replay import CATALOG, DELTA, PUBLISHED, SQL, write_sql
from .profile_bundle import BUNDLE, occurrence_ref, readonly
from .publish_2026 import digest, read
from .scope_reconciliation import save

HOLD = 'hold_importer_doi_only'
AFFILIATION_HOLD = 'hold_identity_and_indexed_doi_review'
PACKAGE = 'replay.sqlite3'
WORK_SHARDS = Path(__file__).with_name('publish_profiles_sql') / 'verify_work_shards.sql'
SCHEMA = """
CREATE TABLE new_work_versions (
    work_id TEXT PRIMARY KEY, source_updated_at TEXT NOT NULL, publication_date TEXT NOT NULL,
    slice_end INTEGER NOT NULL, authors_count INTEGER NOT NULL, doi TEXT NOT NULL, work_type TEXT,
    source_type TEXT, is_paratext TEXT, is_retracted TEXT,
    eligibility_reason TEXT NOT NULL, earlier_evidence_json TEXT NOT NULL
) WITHOUT ROWID;
CREATE TABLE new_authorships (
    work_id TEXT NOT NULL REFERENCES new_work_versions, author_offset INTEGER NOT NULL,
    raw_name TEXT, raw_orcid TEXT, raw_affiliations_json TEXT NOT NULL,
    disposition TEXT NOT NULL, reason TEXT NOT NULL,
    PRIMARY KEY (work_id, author_offset)
) WITHOUT ROWID;
CREATE TABLE related_profile_reviews (
    profile_ref TEXT NOT NULL, work_id TEXT NOT NULL, author_offset INTEGER NOT NULL,
    prior_profile_state TEXT NOT NULL, name_evidence TEXT NOT NULL, reason TEXT NOT NULL,
    PRIMARY KEY (profile_ref, work_id, author_offset),
    FOREIGN KEY (work_id, author_offset) REFERENCES new_authorships
) WITHOUT ROWID;
CREATE TABLE replay_integrity (key TEXT PRIMARY KEY, value TEXT NOT NULL) WITHOUT ROWID;
"""

VIEWS = """
CREATE TEMP VIEW replay_work_versions AS
 SELECT work_id,source_updated_at,slice_end,dispositions,group_refs FROM baseline.work_versions
 UNION ALL
 SELECT work_id,source_updated_at,slice_end,'',
        X'' FROM main.new_work_versions WHERE authors_count=0
 UNION ALL
 SELECT w.work_id,w.source_updated_at,w.slice_end,
        replace(hex(zeroblob(w.authors_count)), '00', 'T'),X''
 FROM main.new_work_versions w WHERE authors_count>0;
CREATE TEMP VIEW replay_authorship_assignments AS
 SELECT work_id,source_updated_at,author_offset,slice_end,disposition,profile_state,profile_ref
 FROM baseline.authorship_assignments
 UNION ALL
 SELECT w.work_id,w.source_updated_at,a.author_offset,w.slice_end,a.disposition,'held',
        occurrence_ref(w.work_id,w.source_updated_at,a.author_offset)
 FROM main.new_authorships a JOIN main.new_work_versions w USING(work_id);
CREATE TEMP VIEW replay_group_profiles AS
 SELECT p.*,
        CASE WHEN p.profile_state='grouped_on_hold' THEN 'held'
             WHEN EXISTS (SELECT 1 FROM main.related_profile_reviews h WHERE h.profile_ref=p.profile_ref)
             THEN 'hold_pending_indexed_doi_review'
             ELSE 'no_additional_hold' END AS replay_review_state
 FROM baseline.group_profiles p;
CREATE TEMP VIEW replay_new_affiliation_claims AS
 SELECT w.work_id,w.source_updated_at,a.author_offset,
        CAST(json_extract(c.value,'$.affiliation_offset') AS INTEGER) AS affiliation_offset,
        json_extract(c.value,'$.raw') AS raw_affiliation,
        'hold_identity_and_indexed_doi_review' AS disposition
 FROM main.new_authorships a JOIN main.new_work_versions w USING(work_id)
 CROSS JOIN json_each(a.raw_affiliations_json) c;
"""


def open_replay(overlay, baseline=CATALOG / BUNDLE):
    """Expose the populated replay with the immutable consolidated archive attached."""
    db = sqlite3.connect(readonly(overlay), uri=True)
    db.row_factory = sqlite3.Row
    db.execute('ATTACH DATABASE ? AS baseline', (readonly(baseline),))
    db.create_function('occurrence_ref', 3, occurrence_ref, deterministic=True)
    db.executescript(VIEWS)
    return db


def unpack(shards, additions):
    records = defaultdict(dict)
    for record in chain.from_iterable(shard['records'] for shard in shards):
        work_id = record['work_id']
        ts = record['ts']
        check(work_id in additions and ts and ts not in records[work_id], 'Invalid or duplicated raw version')
        records[work_id][ts] = record
    check(records.keys() == additions.keys(), 'Raw evidence omitted a new work')
    for work_id, work in additions.items():
        by_time = records[work_id]
        check(max(by_time) == work['ts'], 'Latest raw version changed')
        authors = by_time[work['ts']]['byline']
        check(len(authors) == int(work['authors_count'])
              and all(int(a['author_offset']) == i for i, a in enumerate(authors)), 'Raw byline offsets differ')
    return records


def verify_work_shards(results):
    observed = defaultdict(dict)
    for row in results:
        observed[int(row['slice_end'])][row['shard']] = {
            k: int(v) for k, v in row.items() if k not in ('slice_end', 'shard')}
    for year, folder in PUBLISHED.items():
        check(observed[year] == read(Path('reports') / folder / 'expected-shards.json'),
              f'Published packed decisions changed in slice ending {year}')


def evidence_sql(root, filename, additions):
    numbers = sorted(int(work_id.rsplit('W', 1)[1]) for work_id in additions)
    sql = (SQL / filename).read_text()
    check(sql.count('__WORK_NUMBERS__') == 1, 'Expected one specific key set')
    return write_sql(root / filename, sql.replace('__WORK_NUMBERS__', ','.join(map(str, numbers))))


def insert_evidence(db, additions, bylines, affiliations):
    totals = Counter(works=len(additions))
    for work_id, work in sorted(additions.items()):
        ts = work['ts']
        source_versions = bylines[work_id]
        raw_affiliations = affiliations[work_id]
        check(source_versions.keys() == raw_affiliations.keys(), 'Evidence version keys differ')
        current = source_versions[ts]
        current_aff = raw_affiliations[ts]['byline']
        year = int(work['published'][:4])
        earlier = [{**source_versions[t], 'affiliations': raw_affiliations[t]['byline']}
                   for t in sorted(source_versions) if t != ts]
        n = len(current['byline'])
        check(current['doi'] is not None, 'Selected indexed DOI missing in source')
        db.execute('INSERT INTO new_work_versions VALUES (?,?,?,?,?,?,?,?,?,?,?,?)',
                   (work_id, ts, work['published'], max(2024, year), n, current['doi'],
                    work['work_type'], work['source_type'], work['is_paratext'], current['is_retracted'],
                    'exact_retraction_index_doi_match', json.dumps(earlier, ensure_ascii=False)))
        totals.update(authorships=n, earlier_versions=len(earlier), empty_works=int(n == 0))
        for author, aff in zip(current['byline'], current_aff, strict=True):
            offset = int(author['author_offset'])
            check(offset == int(aff['author_offset']), 'Author and affiliation offsets differ')
            account = orcid(author['raw_orcid'])
            totals['valid_raw_orcid'] += bool(account)
            totals['raw_affiliation_claims_held'] += len(aff['claims'])
            totals['positions_without_raw_affiliation'] += not aff['claims']
            db.execute('INSERT INTO new_authorships VALUES (?,?,?,?,?,?,?)',
                       (work_id, offset, author['raw_name'], author['raw_orcid'],
                        json.dumps(aff['claims'], ensure_ascii=False), HOLD,
                        'The DOI admits this work through the retraction index. Review identity before linking this byline.'))
    return totals


def profile_review(db):
    accounts = defaultdict(list)
    for work_id, offset, name, raw_orcid in db.execute(
            'SELECT work_id,author_offset,raw_name,raw_orcid FROM new_authorships'):
        account = orcid(raw_orcid)
        if account:
            accounts[account].append((work_id, offset, norm(name)))
    impacted = set()
    prior_held = set()
    check(not db.execute('SELECT 1 FROM new_work_versions n JOIN baseline.work_versions b USING(work_id) LIMIT 1')
          .fetchone(), 'A new work already appears in the base catalog')
    for ref, account, name, aliases, state in db.execute(
            'SELECT profile_ref,orcid,canonical_name,aliases_json,profile_state FROM baseline.group_profiles'):
        compact = account.replace('-', '') if account else None
        if compact not in accounts:
            continue
        impacted.add(ref)
        if state == 'grouped_on_hold':
            prior_held.add(ref)
        known_names = {norm(name)}
        for alias in json.loads(aliases or '[]'):
            if isinstance(alias, str):
                known_names.add(norm(alias))
            elif isinstance(alias, Mapping) and alias.get('name'):
                known_names.add(norm(alias['name']))
        db.executemany('INSERT INTO related_profile_reviews VALUES (?,?,?,?,?,?)',
                       ((ref, work_id, offset, state,
                         'exact_normalized_name' if raw_name and raw_name in known_names else 'account_only',
                         'An indexed-DOI byline reports this ORCID. The existing profile is flagged for review.')
                        for work_id, offset, raw_name in accounts[compact]))
    return dict(related_group_profiles=len(impacted), related_groups_previously_held=len(prior_held),
                related_groups_new_review_flags=len(impacted - prior_held))


def finish(root, run, additions):
    import os
    from .full_scope_replay import BASELINE
    verify_work_shards(run('verify_work_shards', WORK_SHARDS))
    bylines = unpack(run('raw_bylines', evidence_sql(root, 'bylines.sql', additions)), additions)
    affiliations = unpack(run('raw_affiliations', evidence_sql(root, 'raw_affiliations.sql', additions)), additions)
    baseline = CATALOG / BUNDLE
    audit = read(CATALOG / 'audit.json')
    fingerprint = digest(baseline)
    check(fingerprint == audit['review_catalog']['sha256']
          == verify_live_catalog_digest(root), 'Consolidated local baseline does not match release')
    overlay = root / PACKAGE
    check(not overlay.exists(), 'Replay artifact already exists')
    temporary = overlay.with_suffix('.incomplete.sqlite3')
    check(not temporary.exists(), 'Partial replay artifact already exists')
    with sqlite3.connect(temporary, uri=True) as db:
        db.execute('PRAGMA foreign_keys=ON')
        db.execute('ATTACH DATABASE ? AS baseline', (readonly(baseline),))
        db.executescript(SCHEMA)
        totals = insert_evidence(db, additions, bylines, affiliations)
        profiles = profile_review(db)
        check(all(totals[key] == expected for key, expected in DELTA.items()), 'Overlay count mismatch')
        check(db.execute('PRAGMA foreign_key_check').fetchall() == [], 'Overlay foreign key failed')
        check(db.execute('PRAGMA quick_check').fetchone()[0] == 'ok', 'Overlay integrity check failed')
        db.executemany('INSERT INTO replay_integrity VALUES (?,?)',
                       [('baseline_sha256', fingerprint), ('affiliation_policy', AFFILIATION_HOLD)])
    os.replace(temporary, overlay)
    total = {key: BASELINE[key] + totals[key] for key in BASELINE}
    save(root / 'bundle-audit.json', dict(total=total, added=dict(totals), baseline=BASELINE,
         baseline_sha256=fingerprint, overlay_sha256=digest(overlay), existing_group_profiles=audit['grouped_profiles'],
         existing_grouped_positions=audit['grouped_authorships'], existing_group_profiles_on_hold=audit['held_group_profiles'],
         existing_dispositions=audit['statuses'], existing_hold_cases=audit['hold_counts']['held_cases'],
         existing_hold_case_endpoints=audit['hold_counts']['held_endpoints'], **profiles))


def verify_live_catalog_digest(root):
    return read(root / 'results' / 'release_manifest.json')[0]['catalog_sha256']
