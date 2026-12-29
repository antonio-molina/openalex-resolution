"""Archive the audited draft privately and reconcile its costs."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import sqlite3

from .extract import GIB, RATE, TIB, bq, check
from .full_export import temporary_table
from .missing_orcid_scale import RELEASE, ROOT
from .publish_2026 import digest, read
from .rules_only_audit import collect_sizes
from .scope_reconciliation import save

COLUMNS = ('w','k','source_updated_at','publication_year','previous_profile_ref','profile_ref','existing_group',
           'normalized_name','peer_w','peer_k','peer_source_updated_at','rule','collaborators_json',
           'affiliation_offset','peer_affiliation_offset','openalex_candidate_hint','reason_code','explanation')
NUMBER_COLUMNS = ('w','k','publication_year','peer_w','peer_k','affiliation_offset','peer_affiliation_offset')
BOOLEANS = ('existing_group','openalex_candidate_hint')
PAGE = 20000
WORKERS = 12


def archive(root):
    count = int(read(root/'results/33audit.json')[0]['changes'])
    job = read(root/'results/36export_temp.json')['job']
    table = temporary_table(job)
    expected = {key:int(value) for key,value in read(root/'results/37archive_check.json')[0].items()}
    output = root/'review.sqlite3'
    if output.exists():
        receipt = read(root/'archive-receipt.json')
        check(receipt['sha256']==digest(output) and receipt['job']==job and receipt['fingerprint']==expected,
              'Review archive differs from the cloud audit')
        return receipt
    partial = root/'review.append.sqlite3'
    initial_checkpoint = root/'review.incomplete.sqlite3'

    def fetch(offset):
        length = min(PAGE,count-offset)
        for _ in range(3):
            result = bq('--format=csv','head','--table','--start_row='+str(offset),'--max_rows='+str(length),table)
            if result.returncode==0:
                break
        check(result.returncode==0,f'Cannot read result page at offset {offset}')
        reader = csv.reader(io.StringIO(result.stdout))
        check(tuple(next(reader,()))==COLUMNS,'Unexpected review export fields')
        page = []
        for raw in reader:
            row = dict(zip(COLUMNS,raw,strict=True))
            for col in NUMBER_COLUMNS:
                row[col] = int(row[col])
            for col in BOOLEANS:
                check(row[col].casefold() in ('true','false'),'Unexpected export boolean')
                row[col] = int(row[col].casefold()=='true')
            check(row['source_updated_at'].endswith('Z') and row['peer_source_updated_at'].endswith('Z')
                  and row['explanation'] and isinstance(json.loads(row['collaborators_json']),list),
                  'Incomplete review evidence')
            page.append(tuple(row.values()))
        check(len(page)==length,f'Truncated result at offset {offset}')
        return offset,page

    with sqlite3.connect(partial,uri=True) as db:
        db.execute('PRAGMA cache_size=-1048576')
        fields = ','.join(f'{name} {"INTEGER" if name in NUMBER_COLUMNS+BOOLEANS else "TEXT"} NOT NULL'
                          for name in COLUMNS)
        db.execute(f'CREATE TABLE IF NOT EXISTS assignments ({fields})')
        db.execute('CREATE TABLE IF NOT EXISTS pages (offset INTEGER PRIMARY KEY)')
        db.execute('CREATE TABLE IF NOT EXISTS metadata (job TEXT PRIMARY KEY)')
        db.execute('INSERT OR IGNORE INTO metadata(job) VALUES (?)',(job,))
        check(db.execute('SELECT job FROM metadata').fetchall()==[(job,)],'Partial archive is from another session')
        db.commit()
        if initial_checkpoint.exists() and not db.execute('SELECT EXISTS(SELECT 1 FROM pages)').fetchone()[0]:
            db.execute('ATTACH DATABASE ? AS checkpoint',(initial_checkpoint.resolve().as_uri()+'?mode=ro',))
            check(db.execute('SELECT job FROM checkpoint.metadata').fetchall()==[(job,)],
                  'The earlier checkpoint belongs to a different export job')
            with db:
                db.execute('INSERT INTO assignments SELECT * FROM checkpoint.assignments')
                db.execute('INSERT INTO pages SELECT * FROM checkpoint.pages')
            db.execute('DETACH DATABASE checkpoint')
        done = {r[0] for r in db.execute('SELECT offset FROM pages')}
        offsets = [i for i in range(0,count,PAGE) if i not in done]
        with ThreadPoolExecutor(max_workers=WORKERS) as pool:
            query = 'INSERT INTO assignments VALUES ('+','.join(['?']*len(COLUMNS))+')'
            for start in range(0,len(offsets),WORKERS):
                for offset,page in pool.map(fetch,offsets[start:start+WORKERS]):
                    with db:
                        db.executemany(query,page)
                        db.execute('INSERT INTO pages VALUES (?)',(offset,))
                print(f'Archived {min(count,(len(done)+start+WORKERS)*PAGE):,} of {count:,} changed authorships',
                      flush=True)
        hashes = [0]*4
        n = 0
        for row in db.execute('SELECT w,k,source_updated_at,profile_ref,peer_w,peer_k,peer_source_updated_at,reason_code '
                              'FROM assignments'):
            signature = hashlib.sha256('|'.join(map(str,row)).encode()).hexdigest()
            for index in range(4):
                hashes[index] ^= int(signature[index*15:(index+1)*15],16)
            n += 1
        check(dict(n=n,**{f'h{i+1}':v for i,v in enumerate(hashes)})==expected,
              'Archived occurrence fingerprints differ from BigQuery')
        db.execute('CREATE UNIQUE INDEX IF NOT EXISTS occurrence_key ON assignments(w,k,source_updated_at)')
        db.execute('CREATE INDEX IF NOT EXISTS by_profile ON assignments(profile_ref)')
        final = ','.join(name for name in COLUMNS if name!='previous_profile_ref')
        db.execute(f'CREATE VIEW IF NOT EXISTS final_assignments AS SELECT {final} FROM assignments')
        db.execute('CREATE VIEW IF NOT EXISTS profile_updates AS '
                   'SELECT profile_ref,existing_group,COUNT(*) AS added_authorships, '
                   'MIN(publication_year) AS first_added_year,MAX(publication_year) AS last_added_year '
                   'FROM assignments GROUP BY profile_ref,existing_group')
        db.execute('CREATE VIEW IF NOT EXISTS private_reference_lineage AS '
                   'SELECT w,k,source_updated_at,previous_profile_ref,profile_ref FROM assignments')
        check(db.execute('PRAGMA quick_check').fetchone()==('ok',),'SQLite integrity check failed')
        db.commit()
    partial.replace(output)
    receipt = dict(sha256=digest(output),bytes=output.stat().st_size,job=job,rows=count,fingerprint=expected)
    save(root/'archive-receipt.json',receipt)
    return receipt


def summarize(root, receipt):
    release = read(RELEASE/'release.json')['manifest']
    balances = read(RELEASE/'cost-summary.json')
    audit = {k:int(v) for k,v in read(root/'results/33audit.json')[0].items()}
    decisions = read(root/'results/35final_explanation_audit.json')
    unresolved = sum(int(r['positions']) for r in decisions if r['profile_state']=='unresolved')
    check(audit['changes']==sum(int(r['changed']) for r in decisions)
          and unresolved==release['standalone_unresolved']-audit['changes'],
          'The final grouping balance did not reconcile')
    check(read(root/'inputs-before.json')==read(root/'inputs-after.json'),'Inputs did not reconcile')
    with (root/'cost-ledger.csv').open() as stream:
        ledger = list(csv.DictReader(stream))
    jobs = [r for r in ledger if r['status'] in {'done','error'} and r['billed']]
    check({r['job'] for r in ledger if r['status']=='submitted'}=={r['job'] for r in jobs},
          'Unreconciled BigQuery jobs')
    billed = sum(int(r['billed']) for r in jobs)
    cost = billed*RATE/TIB
    sizes = read(root/'results/temp_sizes.json')
    storage = sum(int(t['numBytes'])/GIB*max(0,int(t['expirationTime'])-int(t['creationTime']))
                  /(30*86400*1000)*0.10 for t in sizes.values())
    spent = balances['cumulative_estimated_usd']+cost+storage
    inventory = {r['gate']:int(r['positions']) for r in read(root/'results/18inventory.json') if r['role']=='target'}
    summary = dict(works=release['works'],authorships=release['authorships'],audit=audit,archive=receipt,
                   target_inventory=inventory,missing_orcid_targets=sum(inventory.values()),
                   projected_grouped_profiles=release['grouped_profiles']+audit['new_profiles'],
                   projected_grouped_authorships=release['grouped_authorships']+audit['changes'],
                   projected_unresolved_standalone=unresolved,held_authorships=release['held_authorships'],
                   billed_bytes=billed,bigquery_jobs=len(jobs),analysis_usd=cost,temporary_storage_upper_usd=storage,
                   incremental_estimated_usd=cost+storage,cumulative_estimated_usd=spent,
                   remaining_usd=300-spent,vertex_ai_calls=0,publisher_requests=0)
    save(root/'summary.json',summary)
    return summary


if __name__=='__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=ROOT)
    args = parser.parse_args()
    if not (args.output/'results/temp_sizes.json').exists():
        collect_sizes(args.output)
    print(json.dumps(summarize(args.output,archive(args.output)),indent=2))
