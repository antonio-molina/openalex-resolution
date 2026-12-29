"""Resolve a full competing-cohort archive into a private, reversible overlay."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from functools import lru_cache
import hashlib
from itertools import combinations
import json
from multiprocessing import get_context
from pathlib import Path
import os
import sqlite3

from .competing_profile_broader import FAMILIES, RULE, build_topic_support
from .competing_profile_merge import guarded, known_accounts, pair_decision, witness
from .competing_profile_reports import REASONS, live_card
from .competing_profile_scale import ROOT
from .evidence import orcid
from .extract import check
from .orcid_review import doi
from .publish_2026 import read
from .scope_reconciliation import save
from .seed_affiliation_review_html import write_report


class Unions:
    def __init__(self):
        self.parents = {}
        self.sizes = {}

    def root(self, ref):
        while self.parents[ref] != ref:
            self.parents[ref] = self.parents[self.parents[ref]]
            ref = self.parents[ref]
        return ref

    def add(self, refs):
        for ref in refs:
            self.parents.setdefault(ref,ref)
            self.sizes.setdefault(ref,1)
        left = self.root(refs[0])
        for ref in refs[1:]:
            right = self.root(ref)
            if left==right:
                continue
            if self.sizes[left]<self.sizes[right]:
                left,right=right,left
            self.parents[right]=left
            self.sizes[left]+=self.sizes[right]

    def clusters(self):
        result=defaultdict(list)
        for ref in sorted(self.parents):
            result[self.root(ref)].append(ref)
        return result.values()


def position(work, k, profile_ref, state, reason, raw):
    focal=raw.get('focal_byline')
    if focal is not None:
        author=next(a for a in focal if a['k']==k)
        account,affiliations=author['account'],author['raw']
    else:
        account,affiliations=raw['raw_accounts'][k],raw['affiliations'][k]['raw']
    row={**raw,'work_id':f'https://openalex.org/W{work}','author_offset':k,'profile_ref':profile_ref,
         'profile_state':state,'reason_code':reason,'raw_name':raw['full_raw_names'][k],
         'raw_orcid':account,'affiliations':affiliations}
    row['_frozen_guarded']=guarded(row)
    return row


class Evidence:
    def __init__(self,db):
        self.db=db
        self.topic_support=build_topic_support(read(FAMILIES)['families'])
        self.reused_work_archive=any(row[1]=='previous_work_data' for row in db.execute('PRAGMA database_list'))

    @lru_cache(maxsize=50000)
    def work(self,w):
        data=self.db.execute('SELECT payload FROM work_data.works WHERE w=?',(w,)).fetchone()
        if data is None and self.reused_work_archive:
            data=self.db.execute('SELECT payload FROM previous_work_data.works WHERE w=?',(w,)).fetchone()
        check(data is not None,'Missing work from frozen local evidence')
        return json.loads(data[0])

    @lru_cache(maxsize=20000)
    def profile(self,ref):
        data=self.db.execute('SELECT payload FROM profile_data.profiles WHERE profile_ref=?',(ref,)).fetchone()
        check(data is not None,'Missing complete candidate profile')
        profile=json.loads(data[0])
        index={}
        for m in profile.pop('members'):
            w,k=m['w'],m['k']
            index[w,k]=position(w,k,ref,m['profile_state'],m['reason_code'],self.work(w))
        profile['profile_ref']=ref
        return profile,list(index.values()),index,known_accounts(profile,index.values())

    @lru_cache(maxsize=150000)
    def pair(self,left,right):
        _,a,_,oa=self.profile(left)
        _,b,_,ob=self.profile(right)
        return pair_decision(a,b,oa|ob,topic_support=self.topic_support)

    def winner(self,refs):
        # The release history was built 2026 first, followed by 2025 and earlier years.
        return min(refs,key=lambda ref:(not bool(self.profile(ref)[3]),
                       -int(self.profile(ref)[0].get('origin_slice_end') or 0),ref))


def input_rows(db):
    yield from db.execute('SELECT w,k,y,seed,original_ref,candidates FROM contest_data.contests ORDER BY y DESC,w,k')


def compare_candidates(evidence, raw):
    refs=[c['profile_ref'] for c in json.loads(raw)]
    check(len(refs)>=2 and refs==sorted(set(refs)),'Incomplete or duplicated frozen candidates')
    for left,right in combinations(refs,2):
        verdict=evidence.pair(left,right)
        if verdict['state']!='compatible':
            return refs,verdict['reasons'][0]
    return refs,''


def attach_archives(db):
    for alias,table in (('contest_data','contests'),('profile_data','profiles'),('work_data','works')):
        if table=='works' and (ROOT/'work-archive-predecessor.json').is_file():
            table='works-compact-delta'
            predecessor=read(ROOT/'work-archive-predecessor.json')
            archive=Path(predecessor['archive'])
            check(archive.stat().st_size==read(Path(predecessor['receipt']))['bytes'],'Previous compact archive changed')
            db.execute('ATTACH DATABASE ? AS previous_work_data',(archive.resolve().as_uri()+'?mode=ro',))
        elif table=='works' and (ROOT/'works-compact-archive-receipt.json').is_file():
            table='works-compact'
        check((ROOT/f'{table}-archive-receipt.json').is_file(),f'Missing validated {table} archive')
        db.execute(f'ATTACH DATABASE ? AS {alias}',(f'file:{(ROOT/f"{table}.sqlite3").resolve()}?mode=ro',))


def compare_year(year, shard=None):
    shard=shard or ROOT/'comparisons'/f'{year}.sqlite3'
    with sqlite3.connect(shard,uri=True) as db:
        attach_archives(db)
        db.execute('PRAGMA cache_size=-100000')
        db.execute("""CREATE TABLE IF NOT EXISTS scored
                      (w INTEGER,k INTEGER,reason TEXT NOT NULL,PRIMARY KEY(w,k)) WITHOUT ROWID""")
        expected=db.execute('SELECT COUNT(*) FROM contest_data.contests WHERE y=?',(year,)).fetchone()[0]
        evidence=Evidence(db)
        todo=db.execute("""SELECT c.w,c.k,c.candidates FROM contest_data.contests c
            LEFT JOIN scored s USING(w,k) WHERE c.y=? AND s.w IS NULL ORDER BY c.seed,c.w,c.k""",(year,))
        batch=[]
        for w,k,raw in todo:
            _,reason=compare_candidates(evidence,raw)
            batch.append((w,k,reason))
            if len(batch)==5000:
                with db:
                    db.executemany('INSERT INTO scored VALUES (?,?,?)',batch)
                batch.clear()
        with db:
            db.executemany('INSERT INTO scored VALUES (?,?,?)',batch)
        check(db.execute('SELECT COUNT(*) FROM scored').fetchone()[0]==expected,'Year comparison failed parity')
        print(f'{year}: compared {expected:,} complete competing sets',flush=True)
    Evidence.pair.cache_clear()
    Evidence.profile.cache_clear()
    Evidence.work.cache_clear()
    return year,shard


def compare_corpus(db):
    (ROOT/'comparisons').mkdir(exist_ok=True)
    years=[r[0] for r in db.execute('SELECT DISTINCT y FROM contest_data.contests ORDER BY y DESC')]
    check(all(2014<=year<=2026 for year in years),'Unexpected publication year')
    # Each year reads frozen evidence. Graph reconciliation happens once after every year.
    with ProcessPoolExecutor(max_workers=5,mp_context=get_context('spawn')) as pool:
        for year,shard in pool.map(compare_year,years):
            db.execute('ATTACH DATABASE ? AS year_scores',(str(shard),))
            with db:
                db.execute('INSERT INTO candidate_results SELECT * FROM year_scores.scored')
            db.execute('DETACH DATABASE year_scores')


def component_decisions(evidence, unions, proved_pairs=()):
    survivor, failed={},set()
    component_stats=Counter()
    for refs in unions.clusters():
        if any((a,b) not in proved_pairs and evidence.pair(a,b)['state']!='compatible'
               for a,b in combinations(refs,2)):
            failed.update(refs)
            component_stats['incomplete_component']+=1
        else:
            winner=evidence.winner(refs)
            survivor.update((r,winner) for r in refs)
            component_stats['merged_component']+=1
    return survivor,failed,component_stats


def draft(db, *, precalculated=False):
    evidence=Evidence(db)
    union=Unions()
    proved_pairs=set()
    stages=Counter()
    batch=[]
    if precalculated:
        for (raw,) in db.execute("""SELECT c.candidates FROM candidate_results r
            JOIN contest_data.contests c USING(w,k) WHERE r.reason=''"""):
            refs=[c['profile_ref'] for c in json.loads(raw)]
            union.add(refs)
            proved_pairs.update(combinations(refs,2))
        for reason,count in db.execute('SELECT reason,COUNT(*) FROM candidate_results GROUP BY reason'):
            stages[reason or 'all_candidate_pairs_compatible']=count
    else:
        for w,k,_,_,_,raw in input_rows(db):
            refs,failure=compare_candidates(evidence,raw)
            if not failure:
                union.add(refs)
                proved_pairs.update(combinations(refs,2))
            stages[failure or 'all_candidate_pairs_compatible']+=1
            batch.append((w,k,failure))
        with db:
            db.executemany('INSERT INTO candidate_results VALUES (?,?,?)',batch)

    resolved, failed, components=component_decisions(evidence,union,proved_pairs)
    print(f'Global reconciliation completed: {components["merged_component"]:,} supported profile unions',flush=True)
    candidates=defaultdict(list)
    for old,new in resolved.items():
        candidates[new].append(old)
    by_survivor={}
    for i,(new,refs) in enumerate(candidates.items(),1):
        existing=sum(len(evidence.profile(ref)[1]) for ref in refs)
        canonical=evidence.profile(new)[0]['canonical_name']
        account=next(iter(set().union(*(evidence.profile(ref)[3] for ref in refs))),None)
        db.execute('INSERT INTO surviving_profiles VALUES (?,?,?,?,?,0)',
                   (new,canonical,account,json.dumps(sorted(refs)),existing))
        for old in sorted(refs):
            if old==new:
                continue
            pair=evidence.pair(*sorted((old,new)))
            check(pair['state']=='compatible','A direct redirect lacks pair evidence')
            support=pair['evidence']
            db.execute('INSERT INTO redirects VALUES (?,?,?)',(old,new,json.dumps(support,ensure_ascii=False)))
            for row in evidence.profile(old)[1]:
                check(not guarded(row) and row['profile_state']=='grouped',
                      'Move would change a held or non-grouped existing position')
                explanation=(f'This byline retains its authorship on the merged profile. '
                    f'Works {support["left"]["work_id"]} and {support["right"]["work_id"]} corroborate '
                    f'compatible names, matching raw affiliation and {support["topic_explanation"]}.')
                write_overlay(db,row,old,new,'profile_fragment_merged',support,explanation)
        work_ids=set()
        dois=set()
        for ref in refs:
            for row in evidence.profile(ref)[1]:
                work_ids.add(row['work_id'])
                if d:=doi(row['doi']):
                    dois.add(d)
        by_survivor[new]=(work_ids,dois)
        if i%500==0:
            db.commit()
        if i%25000==0:
            print(f'Wrote lineage for {i:,} supported profile unions',flush=True)
    db.commit()

    eligible_sql="""SELECT c.w,c.k,c.y,c.seed,c.original_ref,c.candidates
          FROM contest_data.contests c JOIN candidate_results r USING(w,k)
          WHERE r.reason='' ORDER BY y DESC,seed,w,k"""
    queue=[]
    for i,(w,k,y,seed,old,raw) in enumerate(db.execute(eligible_sql),1):
        queue.append(route_one(evidence,w,k,seed,old,raw,resolved.get,by_survivor.__getitem__))
        if len(queue)>=10000:
            with db:
                db.executemany('INSERT INTO incoming_draft VALUES (?,?,?,?,?,?,?,?)',queue)
            queue.clear()
        if i%200000==0:
            print(f'Rechecked {i:,} incoming works against the global decisions',flush=True)
    with db:
        db.executemany('INSERT INTO incoming_draft VALUES (?,?,?,?,?,?,?,?)',queue)
    finalize_incoming(db, fast=False, evidence=evidence)

    return evidence, stages, components


def route_one(evidence,w,k,seed,old,raw,resolve,membership):
    cs=json.loads(raw)
    refs=[c['profile_ref'] for c in cs]
    new=resolve(refs[0])
    if new is None:
        return w,k,None,None,None,'component_missing_pairwise_corroboration',None,None
    check({resolve(r) for r in refs}=={new},'One contest has multiple survivors')
    row=position(w,k,old,'unresolved','context_competing_profiles',evidence.work(w))
    work_ids,dois=membership(new)
    d=doi(row['doi'])
    reported_account=orcid(row['raw_orcid'])
    guard=guarded(row) or row['work_id'] in work_ids or bool(d and d in dois) or bool(reported_account)
    peers=[]
    for candidate in cs:
        ptr=candidate['witness']
        peer=evidence.profile(candidate['profile_ref'])[2][ptr['w'],ptr['k']]
        recorded=ptr['ts'].replace(' UTC','+00:00')
        check(datetime.fromisoformat(recorded)==datetime.fromisoformat(peer['source_updated_at']),
              'Original lookup witness cannot be joined at its exact version')
        peers.append(peer)
    attach=None if guard else witness([row],peers,require_topic=False)
    if attach:
        merge=evidence.pair(refs[0],refs[1])['evidence']
        support=dict(attachment=attach,profile_merge=merge,openalex_author_number=seed)
        explanation=(f'The competing profiles were merged after works {merge["left"]["work_id"]} and '
            f'{merge["right"]["work_id"]} corroborated names, raw affiliation and '
            f'{merge["topic_explanation"]}. This byline also matches the name and raw affiliation '
            f'on {attach["right"]["work_id"]}, so the work is assigned to the surviving profile.')
        return w,k,new,d or None,old,'',json.dumps(support,ensure_ascii=False),explanation
    if reported_account:
        reason='incoming_has_usable_raw_orcid'
    else:
        reason='incoming_hold_or_duplicate_work' if guard else 'incoming_name_affiliation_witness_missing'
    return w,k,None,None,None,reason,None,None


def finalize_incoming(db, *, fast, evidence):
    with db:
        db.executescript("""
        CREATE TEMP TABLE duplicated_incoming AS
          SELECT w,k FROM incoming_draft
          WHERE profile_ref IS NOT NULL AND (
              EXISTS(SELECT 1 FROM incoming_draft j WHERE j.profile_ref=incoming_draft.profile_ref
                     AND j.w=incoming_draft.w AND j.k!=incoming_draft.k)
            OR (doi IS NOT NULL AND EXISTS(
                SELECT 1 FROM incoming_draft j WHERE j.profile_ref=incoming_draft.profile_ref
                  AND j.doi=incoming_draft.doi AND (j.w!=incoming_draft.w OR j.k!=incoming_draft.k))));
        UPDATE incoming_draft SET profile_ref=NULL,reason='duplicate_incoming_work_or_doi'
        WHERE (w,k) IN (SELECT w,k FROM duplicated_incoming);
        """)
        if fast:
            check(not db.execute("""SELECT 1 FROM incoming_draft d JOIN contest_data.contests c USING(w,k)
              WHERE d.reason='' AND (d.previous_ref!=c.original_ref OR d.profile_ref=d.previous_ref)
              LIMIT 1""").fetchone(),'Incoming assignment reference audit failed')
            db.execute("""INSERT INTO assignment_overlay
                SELECT d.w,d.k,json_extract(w.payload,'$.source_updated_at'),d.previous_ref,d.profile_ref,
                       'attach_after_profile_merge',d.evidence,d.explanation
                FROM incoming_draft d JOIN work_data.works w USING(w) WHERE d.reason=''""")
        else:
            incoming=db.execute("""SELECT w,k,profile_ref,previous_ref,evidence,explanation
                                   FROM incoming_draft WHERE reason=''""")
            for w,k,new,old,support,explanation in incoming:
                row=position(w,k,old,'unresolved','context_competing_profiles',evidence.work(w))
                write_overlay(db,row,old,new,'attach_after_profile_merge',json.loads(support),explanation)
        db.execute("""UPDATE surviving_profiles SET appended_positions=(
           SELECT COUNT(*) FROM incoming_draft d WHERE d.profile_ref=surviving_profiles.profile_ref AND d.reason='')""")


def write_overlay(db,row,old,new,reason,support,explanation):
    check(old!=new and not guarded(row) and explanation,'Invalid changed authorship')
    w=int(row['work_id'].rsplit('/W',1)[-1])
    db.execute('INSERT INTO assignment_overlay VALUES (?,?,?,?,?,?,?,?)',
               (w,row['author_offset'],row['source_updated_at'],old,new,reason,
                json.dumps(support,ensure_ascii=False),explanation))


def sample_reports(db,evidence,summary):
    db.create_function('review_order',2,lambda w,k:hashlib.sha256(f'{w}:{k}'.encode()).digest(),deterministic=True)
    reports=[]
    outcomes=[
        ('profile-additions',True,'Proposed additions to existing profiles'),
        ('new-profiles-and-rejections',False,'New profiles and declined proposals'),
    ]
    for file,accepted,title in outcomes:
        lookup=('LEFT JOIN incoming_draft d USING(w,k)' if accepted else
                'LEFT JOIN incoming_draft d USING(w,k) JOIN candidate_results r USING(w,k)')
        filter_sql="d.reason=''" if accepted else "COALESCE(d.reason,r.reason)!=''"
        rows=db.execute(f"""WITH outcome AS (
            SELECT c.*,d.profile_ref,d.evidence,d.explanation,
                   {'d.reason' if accepted else 'COALESCE(d.reason,r.reason)'} AS decision_reason
            FROM contest_data.contests c {lookup} WHERE {filter_sql}),
            ranked AS (SELECT *,ROW_NUMBER() OVER (
                  PARTITION BY y,decision_reason ORDER BY review_order(w,k),w,k) AS rank FROM outcome)
            SELECT w,k,y,seed,original_ref,candidates,profile_ref,evidence,explanation,decision_reason
            FROM ranked ORDER BY rank,y DESC,w,k LIMIT 100""")
        cards=[]
        for w,k,y,seed,old,raw,new,detail,explanation,reason in rows:
            cs=json.loads(raw)
            refs=[c['profile_ref'] for c in cs]
            profile_rows=[]
            for ref in refs[:5]:
                profile_rows.extend(dict(r,role='member') for r in evidence.profile(ref)[1])
            row=position(w,k,old,'unresolved','context_competing_profiles',evidence.work(w))
            profile_rows.append(dict(row,role='incoming'))
            display_refs=([new]+[r for r in refs if r!=new])[:5] if new else refs[:5]
            if new and new not in refs[:5]:
                profile_rows=[dict(r,role='member') for ref in display_refs for r in evidence.profile(ref)[1]]
                profile_rows.append(dict(row,role='incoming'))
            item=dict(case=dict(openalex_author_number=seed),
                      profiles=[dict(profile=evidence.profile(ref)[0]) for ref in display_refs])
            verdicts=[]
            for a,b in combinations(refs[:5],2):
                result=evidence.pair(a,b)
                verdicts.append(result)
            if not accepted:
                reason_text=REASONS.get(reason, {
                    'component_missing_pairwise_corroboration':
                    'Overlapping proposals would connect profiles without direct mutual corroboration',
                    'incoming_hold_or_duplicate_work':
                    'The resulting profile already contains this work or DOI, or the incoming position is protected',
                    'incoming_name_affiliation_witness_missing':
                    'The incoming name and raw affiliation lack a matching work from the original candidate lookup',
                    'duplicate_incoming_work_or_doi':
                    'More than one incoming byline or record would assign the same work or DOI to this profile',
                    'incoming_has_usable_raw_orcid':
                    'The original byline has a usable ORCID and needs the account-based resolution route',
                }.get(reason,reason))
                explanation=(f'This authorship retains its existing reference. '
                             f'{reason_text}. '
                             f'The candidate set contains {len(refs)} profiles.')
            d=dict(incoming_appended=accepted,incoming_final_ref=new or old,survivor=new,profile_pairs=verdicts,
                   redirects=[dict(old_ref=r,new_ref=new) for r in refs if accepted and r!=new],
                   explanation=explanation,incoming_evidence=json.loads(detail)['attachment'] if accepted else None)
            label=dict(bibliography={},source=None,profile_bindings={},verified_incoming_match=False,
                       assessment='No independent identity label was collected for this corpus decision.')
            cards.append(live_card(item,d,label,profile_rows,[]))
        total=summary['appended'] if accepted else summary['retained']
        report=write_report(ROOT/f'{file}.html',title,
             f'Full outcome count · {total:,}. Up to 100 examples across publication years, with up to five candidates per example. This draft created zero new profiles.',cards)
        reports.append(dict(path=report.name,examples=len(cards),outcomes=total,new_profiles=0))
    return dict(profile_additions=reports[0],new_profiles_and_rejections=reports[1])


SCHEMA = """
CREATE TABLE candidate_results(w INTEGER,k INTEGER,reason TEXT NOT NULL,PRIMARY KEY(w,k)) WITHOUT ROWID;
CREATE TABLE incoming_draft(w INTEGER,k INTEGER,profile_ref TEXT,doi TEXT,previous_ref TEXT,
                            reason TEXT NOT NULL,evidence TEXT,explanation TEXT,PRIMARY KEY(w,k)) WITHOUT ROWID;
CREATE INDEX draft_work ON incoming_draft(profile_ref,w);
CREATE INDEX draft_doi ON incoming_draft(profile_ref,doi);
CREATE TABLE redirects(previous_ref TEXT PRIMARY KEY,profile_ref TEXT NOT NULL,support TEXT NOT NULL);
CREATE TABLE surviving_profiles(profile_ref TEXT PRIMARY KEY,canonical_name TEXT NOT NULL,account TEXT,
     previous_group_references TEXT NOT NULL,existing_positions INTEGER NOT NULL,appended_positions INTEGER NOT NULL);
CREATE TABLE assignment_overlay(w INTEGER,k INTEGER,source_updated_at TEXT NOT NULL,previous_ref TEXT NOT NULL,
     profile_ref TEXT NOT NULL,reason_code TEXT NOT NULL,evidence TEXT NOT NULL,explanation TEXT NOT NULL,
     PRIMARY KEY(w,k)) WITHOUT ROWID;
CREATE TABLE metadata(key TEXT PRIMARY KEY,value TEXT NOT NULL);
"""


def score(*, resume_routes=False):
    final=ROOT/'draft.sqlite3'
    check(not final.exists(),'An audited draft already exists')
    working=ROOT/'draft.incomplete.sqlite3'
    with sqlite3.connect(working,uri=True) as db:
        expected_version=1 if resume_routes else 0
        check(db.execute('PRAGMA user_version').fetchone()==(expected_version,),
              'Existing partial scoring needs reconciliation')
        db.executescript('PRAGMA main.journal_mode=WAL; PRAGMA main.synchronous=NORMAL; '
                         'PRAGMA main.user_version=1; PRAGMA cache_size=-262144;'+('' if resume_routes else SCHEMA))
        attach_archives(db)
        if resume_routes:
            from .competing_profile_scale_route import resume
            evidence,stages,components=resume(db)
        else:
            compare_corpus(db)
            evidence, stages, components=draft(db,precalculated=True)
        contests=int(read(ROOT/'results/12contests_audit.json')[0]['contests'])
        check(sum(stages.values())==contests,'Corpus scoring did not cover the frozen candidate cohort')
        check(not db.execute("""SELECT 1 FROM redirects a JOIN redirects b ON a.profile_ref=b.previous_ref
                                LIMIT 1""").fetchone(),'Redirect chain or cycle')
        reasons=dict(db.execute('SELECT reason_code,COUNT(*) FROM assignment_overlay GROUP BY reason_code'))
        appended=reasons.get('attach_after_profile_merge',0)
        relocated=reasons.get('profile_fragment_merged',0)
        redirects=db.execute('SELECT COUNT(*) FROM redirects').fetchone()[0]
        profile_count,appended_check=db.execute(
            'SELECT COUNT(*),COALESCE(SUM(appended_positions),0) FROM surviving_profiles').fetchone()
        check(appended==appended_check and profile_count==components['merged_component'],
              'Surviving profile membership totals differ from the assignment overlay')
        check(db.execute('PRAGMA quick_check').fetchone()==('ok',),'Draft SQLite integrity failed')
        pinned=ROOT/'baseline-release.json'
        manifest=read(pinned if pinned.exists() else ROOT.parent/'publish-missing-orcid-2014-2026-v1/release.json')['manifest']
        summary=dict(state='corpus_scored_unpublished',rule=RULE,eligible_works=manifest['works'],
           eligible_authorships=manifest['authorships'],contests=contests,appended=appended,
           retained=contests-appended,relocated=relocated,redirects=redirects,held_baseline=manifest['held_authorships'],
           grouped_after=int(manifest['grouped_authorships'])+appended,
           unresolved_after=int(manifest['standalone_unresolved'])-appended,
           assignment_overlay_rows=appended+relocated,
           surviving_merged_profiles=profile_count,
           new_profiles=0,vertex_ai_calls=0,component_counts=dict(components),comparison_counts=dict(stages),
           final_incoming_reasons=dict(db.execute('SELECT reason,COUNT(*) FROM incoming_draft GROUP BY reason')))
        review=sample_reports(db,evidence,summary)
        db.execute('INSERT INTO metadata VALUES (?,?)',('summary',json.dumps(summary,sort_keys=True)))
        db.commit()
        check(db.execute('PRAGMA main.wal_checkpoint(TRUNCATE)').fetchone()[0]==0,'Draft checkpoint failed')
    db.close()
    with working.open('rb') as stream:
        fingerprint=hashlib.file_digest(stream,'sha256').hexdigest()
    working.replace(final)
    save(ROOT/'summary.json',summary|dict(draft_sha256=fingerprint))
    save(ROOT/'review-reports.json',review)
    print(summary,flush=True)


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--resume-routes',action='store_true')
    parser.add_argument('--precompute-year',type=int,choices=range(2014,2027))
    args=parser.parse_args()
    if args.precompute_year is None:
        score(resume_routes=args.resume_routes)
    else:
        year=args.precompute_year
        folder=ROOT/'parallel-comparisons'
        folder.mkdir(exist_ok=True)
        destination=ROOT/'comparisons'/f'{year}.sqlite3'
        destination.parent.mkdir(exist_ok=True)
        if not destination.exists():
            _,shard=compare_year(year,folder/destination.name)
            try:
                os.link(shard,destination)
            except FileExistsError:
                pass
