"""Build the private consolidated review catalog and look up its published identities."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3

from .consolidate_profiles import ARCHIVES, PUBLISHED, ROOT, published, result
from .extract import check
from .full_export import HISTORY_STATUSES
from .publish_2026 import digest, read

GROUP_CODES = frozenset('PWX')
GROUP_OFFSETS = re.compile('[PWX]')
PROFILE_COLUMNS = (
    'profile_ref','canonical_name','orcid','profile_state','origin_slice_end','works','authorships',
    'first_year','last_year','historical_authorships','authorships_2025','authorships_2026',
    'by_year_json','aliases_json',
)
PROFILE_SCHEMA = """CREATE TABLE group_profiles (
    profile_ref TEXT NOT NULL,canonical_name TEXT NOT NULL,orcid TEXT NOT NULL,profile_state TEXT NOT NULL,
    origin_slice_end INTEGER NOT NULL,works INTEGER NOT NULL,authorships INTEGER NOT NULL,
    first_year INTEGER NOT NULL,last_year INTEGER NOT NULL,historical_authorships INTEGER NOT NULL,
    authorships_2025 INTEGER NOT NULL,authorships_2026 INTEGER NOT NULL,
    by_year_json TEXT NOT NULL,aliases_json TEXT NOT NULL
)"""
BUNDLE = 'author-review.sqlite3'
WORK_STAGE = 'assignments.incomplete.sqlite3'
PROFILE_STAGE = 'group-profiles.stage.sqlite3'


def readonly(path):
    return path.resolve().as_uri()+'?mode=ro'


def occurrence_ref(work_id, timestamp, offset):
    """Match BigQuery's compact TIMESTAMP JSON and published standalone hash."""
    seconds, digits = timestamp.removesuffix('Z').split('.')
    fraction = '' if digits=='000000' else '.'+(digits[:3] if digits[3:]=='000' else digits)
    value = dict(policy='occurrence-v2',id=work_id,ts=seconds+fraction+'Z',k=offset)
    return hashlib.sha256(json.dumps(value,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()


def connect_review(path):
    db = sqlite3.connect(readonly(path),uri=True)
    db.row_factory = sqlite3.Row
    db.create_function('occurrence_ref',3,occurrence_ref,deterministic=True)
    return db


def published_hold(path, table):
    ledger = [json.loads(line) for line in (path/'publication-ledger.jsonl').read_text().splitlines()]
    successful = [e for e in ledger if e['event']=='load_actual' and e['stage']==table and not e.get('error')]
    check(len(successful)==1 and not successful[0]['bad_records'],'Missing published hold receipt')
    request = next(e for e in ledger if e['event']=='load_submitted' and e['job']==successful[0]['job'])
    payload = path/'payload'/f'{table}.jsonl'
    check(digest(payload)==request['payload_sha256'],'Published hold payload differs from load receipt')
    return payload,successful[0]['rows']


def import_holds(root, db):
    db.execute('''CREATE TABLE profile_hold_events(profile_ref TEXT NOT NULL,flagged_in_slice_end INTEGER NOT NULL,
                detail_json TEXT NOT NULL,PRIMARY KEY(profile_ref,flagged_in_slice_end)) WITHOUT ROWID''')
    for y in (2024,2025):
        path,count = published_hold(root.parent/PUBLISHED[y],'anchor_review')
        with path.open() as f:
            db.executemany('INSERT INTO profile_hold_events VALUES (?,?,?)',
                           ((json.loads(line)['published_ref'],y,line.rstrip('\n')) for line in f))
        found = db.execute('SELECT COUNT(*) FROM profile_hold_events WHERE flagged_in_slice_end=?',(y,)).fetchone()[0]
        check(found==count,'Hold payload lost records')
    db.execute('''CREATE TABLE multiple_orcid_holds(case_id TEXT,side TEXT,work_id TEXT,source_updated_at TEXT,
               author_offset INTEGER,review_status TEXT,PRIMARY KEY(case_id,side)) WITHOUT ROWID''')
    path,count = published_hold(root.parent/PUBLISHED[2026],'multiple_orcid_holds')
    with path.open() as f:
        records = [json.loads(line) for line in f]
    fields = ('case_id','side','work_id','source_updated_at','author_offset','review_status')
    check(len(records)==count,'Hold cases lost records')
    db.executemany('INSERT INTO multiple_orcid_holds VALUES (?,?,?,?,?,?)',
                   ([r[k] for k in fields] for r in records))


def build_assignments(root):
    root.mkdir(exist_ok=True,parents=True)
    working = root/WORK_STAGE
    check(not working.exists() and not (root/BUNDLE).exists(),'Existing catalog or incomplete build')
    pins = published(root)
    with sqlite3.connect(working,uri=True) as db:
        db.execute('PRAGMA cache_size=-1572864')
        db.execute('''CREATE TABLE work_versions(work_id TEXT NOT NULL,source_updated_at TEXT NOT NULL,
                   slice_end INTEGER NOT NULL,dispositions TEXT NOT NULL,group_refs BLOB NOT NULL)''')
        statuses = {}
        for y,path in ARCHIVES.items():
            source = root.parent/path
            receipt = read(source/'archive-receipt.json')
            archive = source/'review.sqlite3'
            check(digest(archive)==receipt['sha256']==pins[y]['archive_sha256']
                  and receipt['works']==pins[y]['works'] and receipt['positions']==pins[y]['authorships'],
                  'Reviewed work archive differs from the published release')
            db.execute('ATTACH DATABASE ? AS approved',(readonly(archive),))
            copied = db.execute('''INSERT INTO work_versions
                             SELECT id,version_utc,?,dispositions,refs FROM approved.works''',(y,)).rowcount
            check(copied==receipt['works'],'Work archive copy lost rows')
            db.commit()
            db.execute('DETACH DATABASE approved')
            statuses[y] = receipt['statuses']
            print(f'Copied {copied:,} works from the slice ending in {y}',flush=True)
        db.execute('CREATE UNIQUE INDEX work_versions_id ON work_versions(work_id)')
        counts = db.execute('SELECT slice_end,COUNT(*),SUM(LENGTH(dispositions)),MAX(LENGTH(dispositions)) '
                            'FROM work_versions GROUP BY slice_end').fetchall()
        check(all((works,positions)==(pins[y]['works'],pins[y]['authorships']) for y,works,positions,_ in counts),
              'Local work archive copy totals disagree')
        db.execute('CREATE TABLE author_offsets(author_offset INTEGER PRIMARY KEY)')
        db.executemany('INSERT INTO author_offsets VALUES (?)',
                       ((k,) for k in range(max(row[3] for row in counts))))
        db.execute('CREATE TABLE disposition_codes(code TEXT PRIMARY KEY,disposition TEXT,state TEXT) WITHOUT ROWID')
        db.executemany('INSERT INTO disposition_codes VALUES (?,?,?)',
                       ((code,status,'grouped' if code in GROUP_CODES else
                         'held' if status.startswith('hold_') else 'unresolved')
                        for code,status in HISTORY_STATUSES.items()))
        db.execute('''CREATE TABLE group_memberships(profile_ref TEXT NOT NULL,work_id TEXT NOT NULL,
                   author_offset INTEGER NOT NULL,slice_end INTEGER NOT NULL,code TEXT NOT NULL)''')
        membership_counts = Counter()
        buffer = []
        for work,y,codes,refs in db.execute('SELECT work_id,slice_end,dispositions,group_refs FROM work_versions WHERE LENGTH(group_refs)>0'):
            expected = 0
            for index,match in enumerate(GROUP_OFFSETS.finditer(codes)):
                code = match[0]
                offset = 32*index
                buffer.append((refs[offset:offset+32].hex().upper(),work,match.start(),y,code))
                membership_counts[y,code] += 1
                expected += 32
            check(len(refs)==expected,'Invalid packed group references')
            if len(buffer)>=25_000:
                db.executemany('INSERT INTO group_memberships VALUES (?,?,?,?,?)',buffer)
                buffer.clear()
        if buffer:
            db.executemany('INSERT INTO group_memberships VALUES (?,?,?,?,?)',buffer)
        db.commit()
        db.execute('CREATE UNIQUE INDEX group_memberships_group_work ON group_memberships(profile_ref,work_id)')
        import_holds(root,db)
        db.commit()
        receipt = dict(works=sum(r[1] for r in counts),authorships=sum(r[2] for r in counts),statuses=statuses,
                       memberships=[dict(slice_end=y,code=c,count=n) for (y,c),n in sorted(membership_counts.items())])
        (root/'assignment-copy-receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
        print(f'Indexed {sum(membership_counts.values()):,} grouped positions',flush=True)


def lookup(path, work, ref, limit):
    with connect_review(path) as db:
        if work is not None:
            rows = db.execute('SELECT * FROM authorship_assignments WHERE work_id=? ORDER BY author_offset',(work,))
            return [dict(r) for r in rows]
        row = db.execute('SELECT * FROM group_profiles WHERE profile_ref=?',(ref.upper(),)).fetchone()
        check(row is not None,'No grouped profile with that reference')
        members = db.execute('''SELECT m.work_id,w.source_updated_at,m.author_offset,m.slice_end,d.disposition
                         FROM group_memberships m JOIN work_versions w USING(work_id)
                         JOIN disposition_codes d ON d.code=m.code
                         WHERE m.profile_ref=? ORDER BY m.work_id LIMIT ?''',(ref.upper(),limit))
        events = db.execute('SELECT detail_json FROM profile_hold_events WHERE profile_ref=? ORDER BY flagged_in_slice_end',
                            (ref.upper(),))
        cases = db.execute('''SELECT h.* FROM multiple_orcid_holds h
                           JOIN case_profile_holds p USING(case_id,side) WHERE p.profile_ref=?
                           ORDER BY h.case_id,h.side''',(ref.upper(),))
        return dict(profile=dict(row),authorships=[dict(r) for r in members],
                    hold_events=[json.loads(r[0]) for r in events],multiple_orcid_holds=[dict(r) for r in cases])


if __name__=='__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument('--root',type=Path,default=ROOT)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--build-assignments',action='store_true')
    action.add_argument('--work')
    action.add_argument('--profile')
    parser.add_argument('--limit',type=int,default=20)
    args = parser.parse_args()
    if args.build_assignments:
        build_assignments(args.root)
    else:
        check(args.limit>0,'Choose a positive membership page size')
        print(json.dumps(lookup(args.root/BUNDLE,args.work,args.profile,args.limit),ensure_ascii=False,indent=2))
