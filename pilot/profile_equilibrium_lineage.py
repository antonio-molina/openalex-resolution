"""Reconcile immutable per-round route archives into a reusable local lineage index."""
import argparse
import gzip
import json
from pathlib import Path
import sqlite3
import time

from .extract import check
from .profile_equilibrium import APPROVED, ROOT, round_path
from .publish_2026 import digest, read
from .scope_reconciliation import save


def decode(ref):
    provisional=ref.startswith('scitility-provisional:')
    key=bytes.fromhex(ref.rsplit(':',1)[-1])
    check(len(key)==32,'Unexpected persistent profile reference')
    return bytes([int(provisional)])+key


def routes(path,method,number):
    with gzip.open(path,'rt',encoding='utf-8') as stream:
        for line in stream:
            row=json.loads(line)
            if method in ('subgroup','cross_provisional','confirmed_draft'):
                target=row.get('established_ref') or row['provisional_survivor']
                old=row['previous_refs']
            elif method=='orcid' or row['accepted'] in (True,'true'):
                target=row['target']
                old=[row['previous_ref']]
            else:
                continue
            dst=decode(target)
            for ref in old:
                src=decode(ref)
                if src!=dst:
                    yield src,dst,number


def ready(number):
    root=round_path(number)
    if not (root/'snapshot.json').exists():
        return None
    if number==0:
        return APPROVED/'subgroup-draft.jsonl.gz'
    receipt=root/'draft-archive.json'
    if not receipt.exists():
        return None
    proof=read(receipt)
    snapshot=read(root/'snapshot.json')
    if snapshot['method'] in ('direct','established') and proof['rows'] and not proof.get('exact_timestamp_encoding'):
        return None
    return root/'draft.jsonl.gz' if proof['rows'] else Path('')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--follow',action='store_true')
    args=parser.parse_args()
    with sqlite3.connect(ROOT/'lineage.sqlite3',timeout=30) as db:
        db.execute('PRAGMA journal_mode=WAL')
        db.execute('PRAGMA synchronous=NORMAL')
        db.execute('PRAGMA cache_size=-262144')
        db.execute('CREATE TABLE IF NOT EXISTS routes (previous_ref BLOB PRIMARY KEY,target BLOB NOT NULL,round INTEGER NOT NULL) WITHOUT ROWID')
        db.execute('CREATE TABLE IF NOT EXISTS receipts (round INTEGER PRIMARY KEY,removed INTEGER NOT NULL,sha256 TEXT NOT NULL)')
        number=db.execute('SELECT IFNULL(MAX(round),-1)+1 FROM receipts').fetchone()[0]
        while True:
            source=ready(number)
            if source is None:
                if not args.follow or (ROOT/'stop.json').exists() and read(ROOT/'stop.json')['last_completed_round']<number:
                    break
                time.sleep(20)
                continue
            root=round_path(number)
            state=read(root/'snapshot.json')
            removed=state['removed_profiles']
            proof=read(APPROVED/'draft-archive.json' if number==0 else root/'draft-archive.json')
            with db:
                if removed:
                    check(digest(source)==proof['sha256'],'Archived proof changed before lineage import')
                    cursor=db.executemany('INSERT INTO routes(previous_ref,target,round) VALUES(?,?,?)',
                                          routes(source,state.get('method','confirmed_draft'),number))
                    check(cursor.rowcount==removed,'Lineage differs from the accepted route count')
                db.execute('INSERT INTO receipts VALUES(?,?,?)',(number,removed,proof.get('sha256','')))
            print(f'Round {number}: checked {removed:,} unique retired references',flush=True)
            number+=1
        latest=number-1
        if latest>=0:
            with db:
                backwards=db.execute(
                    'SELECT COUNT(*) FROM routes r JOIN routes t ON r.target=t.previous_ref WHERE t.round<=r.round').fetchone()[0]
                check(backwards==0,'A lineage route points to an already-retired reference')
                total=db.execute('SELECT SUM(removed) FROM receipts').fetchone()[0]
                check(total+read(round_path(latest)/'snapshot.json')['profiles']==124938689,'Lineage and profile census differ')
            save(ROOT/'lineage-audit.json',dict(latest_round=latest,retired_profile_references=total,
                backward_or_same_round_edges=backwards,format='first byte distinguishes provisional (1) from established (0), followed by 32 ID bytes'))
            print(f'Validated local lineage for {total:,} routes through round {latest}',flush=True)


if __name__=='__main__':
    main()
