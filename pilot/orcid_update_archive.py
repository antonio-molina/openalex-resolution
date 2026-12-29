"""Archive the audited ORCID-only author overlay in a private, resumable SQLite file."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import sqlite3

from .extract import GIB, RATE, TIB, bq, check
from .evidence import orcid
from .full_export import temporary_table
from .orcid_update import PREVIOUS
from .publish_2026 import read
from .rules_only_audit import collect_sizes
from .rules_only_scale import RELEASE
from .scope_reconciliation import save

PAGE = 20000
WORKERS = 8
COLUMNS = ('work_num','source_updated_at','author_offset','publication_year','doi','orcid','raw_name',
           'canonical_name','previous_profile_ref','previous_profile_state','profile_ref','is_new',
           'reason_code','name_operation')
REASONS = {
    'existing_exact_orcid_name','existing_orcid_compatible_name','new_orcid_exact_name','new_orcid_compatible_name',
}
NAME_OPERATIONS = {'normalized_full_name','same_normalized_name_tokens','initials_or_omitted_tokens'}
FINAL_QUERY = '''
SELECT a.work_num, 'https://openalex.org/W'||a.work_num AS work_id, a.source_updated_at,
       a.author_offset,a.publication_year,a.doi,UPPER(HEX(a.profile_ref)) AS profile_ref,
       p.canonical_name,
       SUBSTR(p.orcid,1,4)||'-'||SUBSTR(p.orcid,5,4)||'-'||SUBSTR(p.orcid,9,4)||'-'||SUBSTR(p.orcid,13,4) AS orcid,
       a.raw_name,a.reason_code,a.name_operation,
       'This work lists '||a.raw_name||' with ORCID '||
       SUBSTR(p.orcid,1,4)||'-'||SUBSTR(p.orcid,5,4)||'-'||SUBSTR(p.orcid,9,4)||'-'||SUBSTR(p.orcid,13,4)||
       '. Other works on the profile for '||p.canonical_name||' report the same ORCID. '||
       CASE a.name_operation
         WHEN 'normalized_full_name' THEN 'The full name agrees with the profile name.'
         WHEN 'same_normalized_name_tokens' THEN 'The names have the same normalized name tokens.'
         ELSE 'The names agree after matching initials or allowing omitted name parts.'
       END AS explanation
FROM assignments a JOIN profiles p USING(profile_ref)
'''


def verify_cloud(root):
    results = root/'results'
    prior = read(Path('reports/rules-only-2014-2026-01/summary.json'))
    reference = {int(y['year']):sum(int(x['positions']) for x in y['states']
                 if x['state']=='exact_rule_supported') for y in prior['annual']}
    reproduced = {int(r['y']):int(r['positions']) for r in read(results/'26prior_exact_counts.json')}
    check({year:n for year,n in reference.items() if n}==reproduced and sum(reference.values())==714989,
          'Prior exact proposals did not reconcile by year')
    check(all(int(x['positions'])==int(x['unique_positions']) for x in read(results/'26prior_exact_counts.json')),
          'Prior exact proposals had duplicate keys')
    audit = {k:int(v) for k,v in read(results/'37audit.json')[0].items()}
    zero = {'invalid_previous_state','missing_explanation_evidence','bad_groups','split_accounts',
            'new_ref_collisions','wrong_exact_references','guard_violations'}
    check(all(audit[k]==0 for k in zero),'The ORCID overlay failed its cloud audit')
    check(audit['exported']==audit['proposed']==audit['unique_positions']==audit['distinct_previous_refs']
          ==audit['newly_clustered_positions']+audit['existing_profile_attachments'],'Delta counts do not reconcile')
    final = {k:int(v) for k,v in read(results/'40final_explanation_audit.json')[0].items()}
    baseline = read(RELEASE/'release.json')['manifest']
    check(final['positions']==baseline['authorships'] and final['changed_positions']==audit['exported']
          and not final['missing_explanations'] and not final['missing_assignment_data'],
          'The final assignment contract does not cover every authored position')
    audit.update(final)
    check(read(root/'inputs-before.json')==read(root/'inputs-after.json'),'Pinned BigQuery inputs changed')
    return audit


def archive(root,audit):
    job_id = read(root/'results/36delta_rows_temp.json')['job']
    table = temporary_table(job_id)
    n = audit['exported']
    complete = root/'review.sqlite3'
    working = root/'review.incomplete.sqlite3'
    if complete.exists():
        receipt = read(root/'archive-receipt.json')
        with complete.open('rb') as stream:
            check(receipt['job']==job_id and receipt['sha256']==hashlib.file_digest(stream,'sha256').hexdigest(),
                  'Completed archive differs from its manifest')
        return receipt

    def fetch(offset):
        length=min(PAGE,n-offset)
        for _ in range(3):
            result=bq('--format=csv','head','--table','--start_row='+str(offset),'--max_rows='+str(length),table)
            if result.returncode==0:
                break
        check(result.returncode==0,f'Cannot read result page at offset {offset}')
        reader=csv.reader(io.StringIO(result.stdout))
        check(tuple(next(reader,()))==COLUMNS,'Unexpected export fields')
        assignments,profiles=[],{}
        for (work,ts,slot,year,doi_,account,name,canonical,old,state,ref,new,reason,variant) in reader:
            new=new.casefold()
            check(state=='unresolved' and old!=ref and reason in REASONS and variant in NAME_OPERATIONS
                  and orcid(account)==account and doi_ and name and canonical and ts and new in ('true','false'),
                  'Invalid final decision or missing evidence')
            pkey=bytes.fromhex(ref)
            assignment=(int(work),ts,int(slot),int(year),doi_,name,bytes.fromhex(old),pkey,reason,variant)
            assignments.append(assignment)
            profile=(pkey,account,canonical,int(new=='true'))
            check(profiles.setdefault(pkey,profile)==profile,'Inconsistent profile evidence within a page')
        check(len(assignments)==length,f'Incomplete export page at offset {offset}')
        return offset,assignments,list(profiles.values())

    with sqlite3.connect(working) as db:
        db.execute('PRAGMA foreign_keys=ON')
        db.execute('CREATE TABLE IF NOT EXISTS metadata (property TEXT PRIMARY KEY,value TEXT NOT NULL)')
        db.execute('CREATE TABLE IF NOT EXISTS pages (offset INTEGER PRIMARY KEY, positions INTEGER NOT NULL)')
        db.execute('''CREATE TABLE IF NOT EXISTS profiles (
            profile_ref BLOB PRIMARY KEY CHECK(length(profile_ref)=32), orcid TEXT NOT NULL,
            canonical_name TEXT NOT NULL,is_new INTEGER NOT NULL CHECK(is_new IN (0,1))
        ) WITHOUT ROWID''')
        db.execute('''CREATE TABLE IF NOT EXISTS assignments (
            work_num INTEGER NOT NULL,source_updated_at TEXT NOT NULL,author_offset INTEGER NOT NULL,
            publication_year INTEGER NOT NULL,doi TEXT NOT NULL,raw_name TEXT NOT NULL,
            previous_profile_ref BLOB NOT NULL CHECK(length(previous_profile_ref)=32),
            profile_ref BLOB NOT NULL REFERENCES profiles(profile_ref),
            reason_code TEXT NOT NULL,name_operation TEXT NOT NULL,
            PRIMARY KEY(work_num,source_updated_at,author_offset)
        ) WITHOUT ROWID''')
        db.execute('CREATE VIEW IF NOT EXISTS final_assignments AS '+FINAL_QUERY)
        db.execute('''CREATE VIEW IF NOT EXISTS profile_updates AS
            SELECT UPPER(HEX(p.profile_ref)) AS profile_ref,p.canonical_name,p.orcid,p.is_new,
                   COUNT(*) AS added_authorships,MIN(a.publication_year) AS first_added_year,
                   MAX(a.publication_year) AS last_added_year
            FROM profiles p JOIN assignments a USING(profile_ref)
            GROUP BY p.profile_ref,p.canonical_name,p.orcid,p.is_new''')
        db.execute('''CREATE VIEW IF NOT EXISTS private_reference_lineage AS
            SELECT UPPER(HEX(previous_profile_ref)) AS prior_standalone_ref,
                   UPPER(HEX(profile_ref)) AS current_profile_ref,work_num,source_updated_at,author_offset
            FROM assignments''')
        db.execute("INSERT OR IGNORE INTO metadata VALUES ('export_job',?)",(job_id,))
        check(db.execute("SELECT value FROM metadata WHERE property='export_job'").fetchone()==(job_id,),
              'Partial database belongs to another export')
        db.commit()
        done={x[0] for x in db.execute('SELECT offset FROM pages')}
        offsets=[i for i in range(0,n,PAGE) if i not in done]
        with ThreadPoolExecutor(max_workers=WORKERS) as pool:
            for start in range(0,len(offsets),WORKERS):
                for offset,positions,profiles in pool.map(fetch,offsets[start:start+WORKERS]):
                    with db:
                        db.executemany('INSERT OR IGNORE INTO profiles VALUES (?,?,?,?)',profiles)
                        db.executemany('INSERT INTO assignments VALUES (?,?,?,?,?,?,?,?,?,?)',positions)
                        db.execute('INSERT INTO pages VALUES (?,?)',(offset,len(positions)))
                    print(f'Archived {offset:,}–{offset+len(positions)-1:,}',flush=True)
        check(db.execute('SELECT COUNT(*),COUNT(DISTINCT previous_profile_ref) FROM assignments').fetchone()==(n,n),
              'Local archive lost or duplicated assignment identities')
        new,existing = db.execute('SELECT COUNT(*) FILTER(WHERE is_new=1),COUNT(*) FILTER(WHERE is_new=0) FROM profiles').fetchone()
        check((new,existing)==(audit['new_profiles'],audit['existing_profiles_touched']),
              'Local group totals differ from the cloud audit')
        check(db.execute('SELECT COUNT(*) FROM final_assignments WHERE explanation IS NULL OR LENGTH(explanation)=0').fetchone()==(0,),
              'An archived assignment is missing its final explanation')
        check(db.execute('PRAGMA foreign_key_check').fetchone() is None
              and db.execute('PRAGMA quick_check').fetchone()==('ok',),'Local archive integrity failed')
        cloud = {(int(r['y']),r['reason']):int(r['positions'])
                 for r in read(root/'results/34counts.json')}
        local = {(y,r):n for y,r,n in db.execute('SELECT publication_year,reason_code,COUNT(*) FROM assignments GROUP BY 1,2')}
        check(cloud==local,'Local archive disagrees with audited year and explanation counts')
        db.commit()
    with working.open('rb') as stream:
        checksum=hashlib.file_digest(stream,'sha256').hexdigest()
    working.replace(complete)
    receipt=dict(job=job_id,rows=n,new_profiles=new,existing_profiles_touched=existing,bytes=complete.stat().st_size,
                 sha256=checksum,method='session tabledata reads, no export query jobs')
    save(root/'archive-receipt.json',receipt)
    return receipt


def summarize(root,audit,receipt):
    with (root/'cost-ledger.csv').open() as stream:
        rows=list(csv.DictReader(stream))
    jobs=[r for r in rows if r['status'] in {'done','error'} and r['billed']]
    check({r['job'] for r in rows if r['status']=='submitted'}=={r['job'] for r in jobs},
          'Unreconciled BigQuery jobs')
    billed=sum(int(r['billed']) for r in jobs)
    cost=billed*RATE/TIB
    sizes=read(root/'results/temp_sizes.json')
    storage=sum(int(t['numBytes'])/GIB*max(0,int(t['expirationTime'])-int(t['creationTime']))
                /(30*86400*1000)*0.10 for t in sizes.values())
    old=read(PREVIOUS)['cumulative_estimated_usd']
    scope=read(RELEASE/'release.json')['manifest']
    moved=audit['exported']
    receipts=Counter()
    for r in read(root/'results/35recheck_dispositions.json'):
        receipts[r['result']]+=int(r['positions'])
    check(sum(receipts.values())==714989,'Exact proposal disposition counts do not reconcile')
    total=old+cost+storage
    ret=dict(audit=audit,archive=receipt,exact_recheck=dict(receipts),authorships=scope['authorships'],
         projected_grouped_authorships=scope['grouped_authorships']+moved,
         projected_grouped_profiles=scope['grouped_profiles']+audit['new_profiles'],
         projected_unresolved_standalone=scope['standalone_unresolved']-moved,
         preserved_held_standalone=scope['standalone_held'],billed_bytes=billed,bigquery_jobs=len(jobs),
         analysis_usd=cost,temporary_storage_upper_usd=storage,incremental_estimated_usd=cost+storage,
         cumulative_estimated_usd=total,remaining_usd=300-total,publisher_requests=0,vertex_ai_calls=0)
    save(root/'summary.json',ret)
    print(json.dumps(ret,indent=2),flush=True)


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory',type=Path)
    args=parser.parse_args()
    checked=verify_cloud(args.directory)
    collect_sizes(args.directory)
    saved=archive(args.directory,checked)
    summarize(args.directory,checked,saved)
