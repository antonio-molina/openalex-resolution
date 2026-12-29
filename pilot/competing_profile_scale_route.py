"""Parallel preparation of incoming decisions against a completed profile graph."""
from collections import Counter
from functools import lru_cache
import argparse
import json
import os
import sqlite3

from .competing_profile_scale import ROOT
from .competing_profile_scale_score import Evidence, Unions, attach_archives, finalize_incoming, route_one
from .extract import check
from .orcid_review import doi

ROUTES=ROOT/'incoming-routes'
COLUMNS='w,k,profile_ref,doi,previous_ref,reason,evidence,explanation'
SCHEMA="""CREATE TABLE IF NOT EXISTS routed(w INTEGER,k INTEGER,profile_ref TEXT,doi TEXT,previous_ref TEXT,
              reason TEXT NOT NULL,evidence TEXT,explanation TEXT,PRIMARY KEY(w,k)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS completed(expected INTEGER NOT NULL);"""


def calculate_year(year):
    ROUTES.mkdir(exist_ok=True)
    with sqlite3.connect(ROUTES/f'{year}.sqlite3',uri=True) as db:
        db.executescript(SCHEMA)
        attach_archives(db)
        db.execute('ATTACH DATABASE ? AS frozen',(
            f'file:{(ROOT/"draft.incomplete.sqlite3").resolve()}?mode=ro',))
        resolved=dict(db.execute('SELECT previous_ref,profile_ref FROM frozen.redirects'))
        survivors={r for (r,) in db.execute('SELECT profile_ref FROM frozen.surviving_profiles')}
        check(survivors and set(resolved.values())<=survivors,'Incomplete surviving profile graph')
        resolved.update((r,r) for r in survivors)
        evidence=Evidence(db)

        @lru_cache(maxsize=18000)
        def membership(ref):
            keys=set()
            dois=set()
            (refs,)=db.execute('SELECT previous_group_references FROM frozen.surviving_profiles WHERE profile_ref=?',
                               (ref,)).fetchone()
            for original in json.loads(refs):
                for row in evidence.profile(original)[1]:
                    keys.add(row['work_id'])
                    if d:=doi(row['doi']):
                        dois.add(d)
            return keys,dois

        sql="""SELECT c.w,c.k,c.seed,c.original_ref,c.candidates
        FROM contest_data.contests c JOIN frozen.candidate_results r USING(w,k)
        LEFT JOIN frozen.incoming_draft d USING(w,k) LEFT JOIN routed p USING(w,k)
        WHERE c.y=? AND r.reason='' AND d.w IS NULL AND p.w IS NULL ORDER BY c.seed,c.w,c.k"""
        pending=[]
        for w,k,seed,old,raw in db.execute(sql,(year,)):
            pending.append(route_one(evidence,w,k,seed,old,raw,resolved.get,membership))
            if len(pending)==5000:
                with db:
                    db.executemany('INSERT INTO routed VALUES (?,?,?,?,?,?,?,?)',pending)
                pending.clear()
        with db:
            db.executemany('INSERT INTO routed VALUES (?,?,?,?,?,?,?,?)',pending)
            rows=db.execute('SELECT COUNT(*) FROM routed').fetchone()[0]
            check(not db.execute('SELECT 1 FROM completed').fetchone(),'This year already completed')
            db.execute('INSERT INTO completed VALUES (?)',(rows,))
        print(f'{year}: prepared {rows:,} incoming decisions',flush=True)


def resume(db):
    stages=Counter({reason or 'all_candidate_pairs_compatible':n for reason,n in
                    db.execute('SELECT reason,COUNT(*) FROM candidate_results GROUP BY reason')})
    graph=Unions()
    for (raw,) in db.execute("""SELECT c.candidates FROM candidate_results r
            JOIN contest_data.contests c USING(w,k) WHERE r.reason=''"""):
        graph.add([c['profile_ref'] for c in json.loads(raw)])
    merged=db.execute('SELECT COUNT(*) FROM surviving_profiles').fetchone()[0]
    components=Counter(merged_component=merged,incomplete_component=len(graph.clusters())-merged)
    for year in range(2026,2013,-1):
        path=ROUTES/f'{year}.sqlite3'
        if not path.exists():
            continue
        db.execute('ATTACH DATABASE ? AS partial',(f'file:{path.resolve()}?mode=ro',))
        check(db.execute('SELECT expected FROM partial.completed').fetchone() is not None,'Incomplete route shard')
        check(not db.execute("""SELECT 1 FROM incoming_draft i JOIN partial.routed r USING(w,k)
             WHERE i.reason!=r.reason OR i.profile_ref IS NOT r.profile_ref OR i.evidence IS NOT r.evidence
                   OR i.explanation IS NOT r.explanation LIMIT 1""").fetchone(),'Parallel routing replay disagreed')
        with db:
            db.execute(f'INSERT OR IGNORE INTO incoming_draft({COLUMNS}) SELECT {COLUMNS} FROM partial.routed')
        db.execute('DETACH DATABASE partial')
    expected=stages['all_candidate_pairs_compatible']
    check(db.execute('SELECT COUNT(*) FROM incoming_draft').fetchone()[0]==expected and
          not db.execute("""SELECT 1 FROM incoming_draft d LEFT JOIN candidate_results r USING(w,k)
                            WHERE r.reason IS NULL OR r.reason!='' LIMIT 1""").fetchone(),
          'Incoming decisions do not reconcile to the complete local cohort')
    evidence=Evidence(db)
    finalize_incoming(db,fast=True,evidence=evidence)
    return evidence,stages,components


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('year',type=int,choices=range(2014,2027))
    calculate_year(parser.parse_args().year)
