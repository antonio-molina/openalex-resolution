"""Pack the reviewed exact-scope overlay for publication, preserving raw evidence."""
from hashlib import sha256
import json
from pathlib import Path
import sqlite3

from .extract import check
from .full_scope_replay_bundle import PACKAGE
from .profile_bundle import occurrence_ref, readonly
from .publish_2026 import digest, read
from .scope_reconciliation import save

REVIEW = Path('reports/full-scope-replay-2014-2026-01')
RUN = Path('reports/publish-replay-2014-2026-v1')
DEST = 'openalex_resolution_sept26_replay_2014_2026_v1'
SCHEMAS = {
    'doi_only_works': [
        ('work_id','STRING'),('source_updated_at','TIMESTAMP'),('publication_date','DATE'),
        ('slice_end','INTEGER'),('authors_count','INTEGER'),('doi','STRING'),('eligibility_reason','STRING'),
        ('source_attributes_json','STRING'),('earlier_evidence_json','STRING'),
    ],
    'doi_only_authorships': [
        ('work_id','STRING'),('author_offset','INTEGER'),('profile_ref','STRING'),
        ('raw_author_json','STRING'),('raw_affiliations_json','STRING'),('disposition','STRING'),('reason','STRING'),
    ],
    'related_profile_reviews': [
        ('profile_ref','STRING'),('work_id','STRING'),('author_offset','INTEGER'),
        ('prior_profile_state','STRING'),('name_evidence','STRING'),('reason','STRING'),
    ],
}


def json_text(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':'))


def signature(values):
    encoded = [str(x).encode('utf-8') for x in values]
    return sha256(b''.join(str(len(x)).encode('ascii') + b':' + x for x in encoded)).hexdigest()


def records(db, table):
    if table == 'doi_only_works':
        for row in db.execute('SELECT * FROM new_work_versions ORDER BY work_id'):
            names = ('work_id','source_updated_at','publication_date','slice_end','authors_count',
                     'doi','eligibility_reason','earlier_evidence_json')
            obj = {name: row[name] for name in names}
            obj['source_attributes_json'] = json_text({name: row[name] for name in
                ('work_type','source_type','is_paratext','is_retracted')})
            yield obj
    elif table == 'doi_only_authorships':
        for row in db.execute('SELECT a.*,w.source_updated_at FROM new_authorships a '
                              'JOIN new_work_versions w USING(work_id) ORDER BY a.work_id,a.author_offset'):
            obj = {name: row[name] for name in
                   ('work_id','author_offset','raw_affiliations_json','disposition','reason')}
            obj['profile_ref'] = occurrence_ref(row['work_id'], row['source_updated_at'], row['author_offset'])
            obj['raw_author_json'] = json_text(dict(raw_name=row['raw_name'], raw_orcid=row['raw_orcid']))
            yield obj
    else:
        for row in db.execute('SELECT * FROM related_profile_reviews ORDER BY profile_ref,work_id,author_offset'):
            yield dict(row)


def payload(root, review):
    audit = read(review / 'bundle-audit.json')
    overlay = review / PACKAGE
    check(digest(overlay) == audit['overlay_sha256'], 'Reviewed overlay fingerprint changed')
    parts = root / 'payload'
    parts.mkdir(parents=True, mode=0o700, exist_ok=True)
    reference = root / 'payload-manifest.json'
    if reference.exists():
        manifest = read(reference)
        check(manifest['overlay_sha256'] == audit['overlay_sha256']
              and set(manifest['tables']) == set(SCHEMAS), 'Saved payload targets differ from the approved overlay')
        for table, entry in manifest['tables'].items():
            check(digest(parts / f'{table}.jsonl') == entry['sha256'], f'Payload changed: {table}')
        return manifest

    manifest = dict(overlay_sha256=audit['overlay_sha256'], tables={})
    with sqlite3.connect(readonly(overlay), uri=True) as db:
        db.row_factory = sqlite3.Row
        for table, schema in SCHEMAS.items():
            path = parts / f'{table}.jsonl'
            counts = 0
            fingerprints = [0] * 4
            with path.open('w') as stream:
                for obj in records(db, table):
                    sig = signature(obj[key] for key, _ in schema)
                    for i in range(4):
                        fingerprints[i] ^= int(sig[i * 15:(i + 1) * 15], 16)
                    counts += 1
                    stream.write(json_text(obj) + '\n')
            manifest['tables'][table] = dict(rows=counts, bytes=path.stat().st_size, sha256=digest(path),
                                             row_fingerprints=fingerprints)
    expected = audit['added']
    check(manifest['tables']['doi_only_works']['rows'] == expected['works']
          and manifest['tables']['doi_only_authorships']['rows'] == expected['authorships'],
          'Payload counts differ from approved scope')
    save(reference, manifest)
    return manifest
