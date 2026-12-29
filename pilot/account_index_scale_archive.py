"""Resumable archive of the audited session-only routes."""
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
import io
import os
import sqlite3

from .account_index_scale import ROOT
from .extract import bq, check
from .full_export import temporary_table
from .publish_2026 import read
from .scope_reconciliation import save

PAGE = 20000
COLUMNS = ('account','source','target','target_state','bylines','target_bylines','name_operation',
           'lw','lk','lts','rw','rk','rts')


def fetch(table, offset, count):
    for _ in range(3):
        data=bq('--format=csv','head','--table','--start_row='+str(offset),'--max_rows='+str(count),table)
        if data.returncode==0:
            reader=csv.reader(io.StringIO(data.stdout))
            check(tuple(next(reader,()))==COLUMNS,'Unexpected route table schema')
            rows=list(reader)
            if len(rows)==count:
                return offset,rows
    raise RuntimeError(f'Could not archive complete route page at offset {offset}')


def main():
    job=read(ROOT/'results/27routes_temp.json')['job']
    summary=read(ROOT/'results/29route_audit.json')[0]
    expected=int(summary['routes'])
    partial=ROOT/'draft-routes.incomplete.sqlite3'
    dest=ROOT/'draft-routes.sqlite3'
    if dest.exists():
        receipt=read(ROOT/'archive-receipt.json')
        with dest.open('rb') as f:
            check(receipt['job']==job and hashlib.file_digest(f,'sha256').hexdigest()==receipt['sha256'],
                  'Wrong archived route file')
        return
    table=temporary_table(job)
    with sqlite3.connect(partial) as db:
        db.execute('CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY,value TEXT NOT NULL)')
        db.execute('''CREATE TABLE IF NOT EXISTS routes (
              account TEXT NOT NULL,source TEXT PRIMARY KEY,target TEXT NOT NULL,target_state TEXT NOT NULL,
              bylines INTEGER NOT NULL,target_bylines INTEGER NOT NULL,name_operation TEXT NOT NULL,
              lw INTEGER NOT NULL,lk INTEGER NOT NULL,lts TEXT NOT NULL,
              rw INTEGER NOT NULL,rk INTEGER NOT NULL,rts TEXT NOT NULL) WITHOUT ROWID''')
        db.execute('CREATE TABLE IF NOT EXISTS pages (begin INTEGER PRIMARY KEY,rows INTEGER NOT NULL)')
        db.execute('INSERT OR IGNORE INTO metadata VALUES (?,?)',('job',job))
        check(db.execute("SELECT value FROM metadata WHERE key='job'").fetchone()==(job,),'Unrelated partial archive')
        db.commit()
        done={r[0] for r in db.execute('SELECT begin FROM pages')}
        offsets=[i for i in range(0,expected,PAGE) if i not in done]
        with ThreadPoolExecutor(max_workers=8) as pool:
            for start in range(0,len(offsets),8):
                selected=offsets[start:start+8]
                for offset,rows in pool.map(lambda i:fetch(table,i,min(PAGE,expected-i)),selected):
                    with db:
                        db.executemany('INSERT INTO routes VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)',rows)
                        db.execute('INSERT INTO pages VALUES (?,?)',(offset,len(rows)))
                print(f'Archived {min(start+len(selected),len(offsets))}/{len(offsets)} pending pages',flush=True)
        totals=db.execute("""SELECT COUNT(*),SUM(bylines),SUM(CASE WHEN target_state='grouped' THEN bylines ELSE 0 END)
                             FROM routes""").fetchone()
        check(totals==(expected,int(summary['moved']),int(summary['established_moves'])),
              'Local archive differs from BigQuery totals')
        check(db.execute('PRAGMA quick_check').fetchone()==('ok',),'Route archive integrity check failed')
    with partial.open('rb') as f:
        digest=hashlib.file_digest(f,'sha256').hexdigest()
    save(ROOT/'archive-receipt.json',dict(job=job,rows=expected,moved_bylines=totals[1],
                                         established_bylines=totals[2],bytes=partial.stat().st_size,sha256=digest,
                                         method='BigQuery tabledata reads; no query jobs'))
    partial.replace(dest)


if __name__=='__main__':
    os.umask(0o077)
    main()
