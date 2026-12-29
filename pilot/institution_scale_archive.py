"""Save the complete institution review as indexed, offset-preserving work records."""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import sqlite3

from .extract import bq, check
from .full_export import temporary_table
from .institution_scale import ROOT, WORK_PREFIX, stage_result
from .profile_bundle import readonly
from .publish_2025 import save

PAGE = 100_000
WORKERS = 12
BUNDLE = 'institution-review.sqlite3'
COLUMNS = ('work_num','source_updated_at','authorships','affiliations')
REASONS = {
    'R':'ror_in_raw_affiliation',
    'L':'raw_link_and_catalog_name',
    'E':'exact_unique_catalog_name',
    'O':'raw_name_and_dated_public_orcid',
    'H':'published_author_identity_on_hold',
    'T':'sensitive_work_affiliation',
    'D':'raw_name_and_source_link_disagree',
    'C':'competing_institution_candidates',
    'U':'insufficient_explicit_evidence',
    'M':'missing_raw_affiliation',
}


def accumulate(shard,row):
    work,ts,positions,packed = row
    key = hashlib.sha256(work.encode()).hexdigest()[:2]
    h = hashlib.sha256('|'.join(row).encode()).hexdigest()
    stats = shard[key]
    stats['works'] += 1
    stats['authorships'] += int(positions)
    stats['claims'] += packed.count(';')+1 if packed else 0
    for i in range(4):
        stats[f'h{i+1}'] ^= int(h[i*15:i*15+15],16)


def counters():
    return dict(works=0,authorships=0,claims=0,h1=0,h2=0,h3=0,h4=0)


def export(root):
    csv.field_size_limit(2**24)
    expected = stage_result(root,'31archive_check')[0]
    parity = stage_result(root,'33pilot_check')[0]
    check(not int(parity['errors']) and int(expected['works'])==int(expected['distinct_works']),
          'Full-scale output did not pass review gates')
    job = stage_result(root,'30packed_temp')['job']
    table = temporary_table(job)
    target = root/BUNDLE
    check(not target.exists(),'Completed archive already exists')
    working = root/'institution-review.incomplete.sqlite3'
    with sqlite3.connect(working) as db:
        db.execute('PRAGMA cache_size=-1572864')
        db.execute('''CREATE TABLE IF NOT EXISTS work_decisions(work_num INTEGER NOT NULL,
                   source_updated_at TEXT NOT NULL,authorships INTEGER NOT NULL,affiliations TEXT NOT NULL)''')
        db.execute('CREATE TABLE IF NOT EXISTS pages(start_at INTEGER PRIMARY KEY,rows INTEGER,shards TEXT)')
        db.execute('CREATE TABLE IF NOT EXISTS input(job TEXT PRIMARY KEY)')
        db.execute('INSERT OR IGNORE INTO input VALUES (?)',(job,))
        check(db.execute('SELECT job FROM input').fetchall()==[(job,)],'Partial archive uses another query job')
        db.commit()

        def page(offset):
            n = min(PAGE,int(expected['works'])-offset)
            for _ in range(3):
                response = bq('--format=csv','head','--table','--start_row='+str(offset),'--max_rows='+str(n),table)
                if response.returncode==0:
                    break
            check(response.returncode==0,f'Could not read review page {offset}')
            reader = csv.reader(io.StringIO(response.stdout))
            check(tuple(next(reader,()))==COLUMNS,'Unexpected review file columns')
            shard = defaultdict(counters)
            rows = []
            for row in reader:
                check(len(row)==4 and bool(row[1]),'Invalid export key or field count')
                accumulate(shard,row)
                rows.append((int(row[0]),row[1],int(row[2]),row[3]))
            check(len(rows)==n,f'Truncated work review page {offset}')
            return offset,rows,shard

        done = {r[0] for r in db.execute('SELECT start_at FROM pages')}
        offsets = [i for i in range(0,int(expected['works']),PAGE) if i not in done]
        with ThreadPoolExecutor(max_workers=WORKERS) as pool:
            for start in range(0,len(offsets),WORKERS):
                for offset,rows,shard in pool.map(page,offsets[start:start+WORKERS]):
                    with db:
                        db.executemany('INSERT INTO work_decisions VALUES (?,?,?,?)',rows)
                        db.execute('INSERT INTO pages VALUES (?,?,?)',(offset,len(rows),json.dumps(shard)))
                    print(f'Archived work decisions {offset:,}–{offset+len(rows)-1:,}',flush=True)
        merged = defaultdict(counters)
        for (page_shards,) in db.execute('SELECT shards FROM pages'):
            for shard,values in json.loads(page_shards).items():
                for key in ('works','authorships','claims'):
                    merged[shard][key] += values[key]
                for key in ('h1','h2','h3','h4'):
                    merged[shard][key] ^= values[key]
        validated = {r['shard']:{k:int(v) for k,v in r.items() if k!='shard'}
                     for r in stage_result(root,'32archive_shards')}
        check(dict(merged)==validated and db.execute('SELECT SUM(rows) FROM pages').fetchone()[0]==int(expected['works']),
              'Local work review does not match the BigQuery fingerprints')
        db.execute('CREATE UNIQUE INDEX IF NOT EXISTS reviewed_work_key ON work_decisions(work_num)')
        db.execute('CREATE TABLE IF NOT EXISTS reason_codes(code TEXT PRIMARY KEY,reason TEXT NOT NULL) WITHOUT ROWID')
        db.executemany('INSERT OR IGNORE INTO reason_codes VALUES (?,?)',REASONS.items())
        db.execute('CREATE TABLE IF NOT EXISTS provenance(property TEXT PRIMARY KEY,value TEXT NOT NULL) WITHOUT ROWID')
        provenance = dict(
            format='work-affiliation-review-v1',job=job,reason_codes=REASONS,
            scope=json.loads((root/'scope-receipt.json').read_text()),
            source=json.loads((root/'sources-before.json').read_text())['works'],
        )
        db.executemany('INSERT OR REPLACE INTO provenance VALUES (?,?)',
                       ((k,json.dumps(v,ensure_ascii=False)) for k,v in provenance.items()))
        check(db.execute('PRAGMA quick_check').fetchone()==('ok',),'Work review SQLite integrity check failed')
        db.commit()
    with working.open('rb') as f:
        checksum = hashlib.file_digest(f,'sha256').hexdigest()
    working.replace(target)
    save(root/'archive-receipt.json',dict(job=job,format='work-affiliation-review-v1',filename=BUNDLE,
         sha256=checksum,bytes=target.stat().st_size,works=int(expected['works']),
         authorships=int(expected['authorships']),explicit_claims=int(expected['explicit_claims']),
         verified_shards=len(merged),method='BigQuery tabledata reads, no query jobs'))


def lookup(root,work):
    work_num = int(work.split('/W')[-1].removeprefix('W'))
    with sqlite3.connect(readonly(root/BUNDLE),uri=True) as db:
        row = db.execute('SELECT source_updated_at,authorships,affiliations FROM work_decisions WHERE work_num=?',
                         (work_num,)).fetchone()
    check(row is not None,'Work is absent from the pinned eligible review scope')
    timestamp,authorships,packed = row
    claims = defaultdict(list)
    for entry in packed.split(';') if packed else ():
        author,raw,linked,code,proposal,ids = entry.split('|')
        claims[int(author)].append(dict(raw_offsets=[int(i) for i in raw.split(',') if i],
            linked_offsets=[int(i) for i in linked.split(',') if i],reason=REASONS[code],
            proposal=proposal or None,candidates=[proposal] if proposal else [i for i in ids.split(',') if i]))
    return dict(work_id=WORK_PREFIX+str(work_num),source_updated_at=timestamp,
                positions=[dict(author_offset=k,claims=claims[k] or [{'reason':REASONS['M']}])
                           for k in range(authorships)])


if __name__=='__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument('--root',type=Path,default=ROOT)
    parser.add_argument('--work')
    opts = parser.parse_args()
    if opts.work:
        print(json.dumps(lookup(opts.root,opts.work),indent=2))
    else:
        export(opts.root)
