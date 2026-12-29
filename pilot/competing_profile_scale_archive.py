"""Archive pinned temporary BigQuery exports into private local SQLite."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import io
import os
import sqlite3

from .competing_profile_scale import ROOT
from .extract import REGION, bq, check
from .full_export import temporary_table
from .publish_2026 import read, show
from .scope_reconciliation import save

TABLES = {
    'works': ('28work_export_temp', 'w,payload', 'w INTEGER PRIMARY KEY,payload TEXT NOT NULL'),
    'profiles': ('29profile_export_temp', 'profile_ref,payload',
                 'profile_ref TEXT PRIMARY KEY,payload TEXT NOT NULL'),
    'contests': ('30contest_export_temp', 'w,k,y,seed,original_ref,candidates',
                 'w INTEGER,k INTEGER,y INTEGER,seed INTEGER,original_ref TEXT,candidates TEXT,PRIMARY KEY(w,k)'),
}
PAGE = 16000
WORKERS = 12


def archive(kind, *, compact=False):
    stage, columns, schema = TABLES[kind]
    check(not compact or kind=='works','Only the work archive has a compact projection')
    if compact:
        stage='32compact_work_export_temp'
        check(len(set(read(ROOT/'results/33compact_audit.json')[0].values()))==1,'Compact audit failed')
    delta=compact and (ROOT/'work-archive-predecessor.json').exists()
    if delta:
        stage='34compact_changes_temp'
        audit=read(ROOT/'results/35compact_changes_audit.json')[0]
        check(int(audit['mismatches'])==0,'Changed compact archive failed parity')
    label='works-compact-delta' if delta else 'works-compact' if compact else kind
    receipt = read(ROOT/'results'/f'{stage}.json')
    export = temporary_table(receipt['job'])
    metadata = show(export)
    check(metadata['location']==REGION and metadata['type']=='TABLE','Unexpected temporary export')
    expected = int(metadata['numRows'])
    if delta:
        check(expected==int(audit['reloaded']),'Changed compact archive count differs from the audit')
    pinned = {'stage':stage,'job':receipt['job'],'table':export,'rows':expected,
              'logical_bytes':int(metadata['numBytes']),'expiration_ms':int(metadata['expirationTime'])}
    save(ROOT/f'{label}-archive-input.json',pinned)
    final = ROOT/f'{label}.sqlite3'
    if final.exists():
        with sqlite3.connect(final) as db:
            check(db.execute(f'SELECT COUNT(*) FROM {kind}').fetchone()[0]==expected,
                  'Cached archive no longer reconciles')
        return
    working = ROOT/f'{label}.incomplete.sqlite3'
    csv.field_size_limit(32*2**20)

    def fetch(offset):
        n = min(PAGE,expected-offset)
        for _ in range(3):
            result = bq('--format=csv','head','--table','--start_row='+str(offset),'--max_rows='+str(n),export)
            if result.returncode==0:
                rows = csv.reader(io.StringIO(result.stdout))
                check(next(rows,None)==columns.split(','),'Unexpected archive columns')
                page=list(rows)
                if len(page)==n:
                    return offset,page
        raise RuntimeError(f'{kind}: expected {n} rows at {offset}')

    with sqlite3.connect(working) as db:
        db.execute('PRAGMA cache_size=-262144')
        db.execute(f'CREATE TABLE IF NOT EXISTS {kind} ({schema})')
        db.execute('CREATE TABLE IF NOT EXISTS pages (offset INTEGER PRIMARY KEY,n INTEGER NOT NULL)')
        done = {r[0] for r in db.execute('SELECT offset FROM pages')}
        offsets = [i for i in range(0,expected,PAGE) if i not in done]
        placeholders=','.join('?' for _ in columns.split(','))
        with ThreadPoolExecutor(max_workers=WORKERS) as pool:
            for start in range(0,len(offsets),WORKERS):
                for offset,page in pool.map(fetch,offsets[start:start+WORKERS]):
                    with db:
                        db.executemany(f'INSERT INTO {kind} VALUES ({placeholders})',page)
                        db.execute('INSERT INTO pages VALUES (?,?)',(offset,len(page)))
                print(f'{label}: {min((start+WORKERS)*PAGE,expected):,} / {expected:,} fetched',flush=True)
        if kind=='contests':
            db.execute('CREATE INDEX IF NOT EXISTS newest ON contests(y DESC,w,k)')
        check(db.execute('SELECT COALESCE(SUM(n),0) FROM pages').fetchone()[0]==
              db.execute(f'SELECT COUNT(*) FROM {kind}').fetchone()[0]==expected
              and db.execute('PRAGMA quick_check').fetchone()==('ok',),'Archive failed parity or SQLite integrity')
    working.replace(final)
    save(ROOT/f'{label}-archive-receipt.json',pinned|dict(bytes=final.stat().st_size,
                                                        method='tabledata reads without query jobs'))


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('table',choices=tuple(TABLES))
    parser.add_argument('--compact',action='store_true')
    args=parser.parse_args()
    archive(args.table,compact=args.compact)
