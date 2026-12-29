"""Score directly supported subsets and build an unpublished established-profile overlay."""
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from itertools import combinations
import json
from multiprocessing import get_context
import os
from pathlib import Path
import sqlite3

os.environ.setdefault('OPENALEX_COMPETING_RUN', 'reports/established-subsets-01')

from .competing_profile_scale_score import Evidence as ArchivedEvidence, Unions, attach_archives
from .competing_profile_merge import guarded, key, work_pointer
from .extract import check
from .orcid_review import doi
from .publish_2026 import digest, read
from .scope_reconciliation import save

ROOT = Path(os.environ['OPENALEX_COMPETING_RUN'])
MAX_PROFILES = 64
MAX_SEARCH_STATES = 50_000
RULE = 'established_subset_name_affiliation_topic_v1'


class Evidence(ArchivedEvidence):
    @lru_cache(maxsize=20000)
    def internal_overlap(self, ref):
        rows = self.profile(ref)[1]
        dois = [d for row in rows if (d:=doi(row['doi']))]
        return len({row['work_id'] for row in rows})!=len(rows) or len(set(dois))!=len(dois)

    @lru_cache(maxsize=150000)
    def pair(self,left,right):
        if self.internal_overlap(left) or self.internal_overlap(right):
            return dict(state='held',reasons=['work_or_doi_overlap'])
        return super().pair(left,right)


class SearchLimit(Exception):
    pass


def maximum_cliques(refs, linked):
    """Return all largest subsets with a direct compatible link between every pair."""
    if len(refs) > MAX_PROFILES:
        raise SearchLimit
    neighbors = {ref:set() for ref in refs}
    for left,right in combinations(refs,2):
        if linked(left,right):
            neighbors[left].add(right)
            neighbors[right].add(left)
    largest = []
    size = 1
    visits = 0

    def search(group, available, excluded):
        nonlocal size, visits
        visits += 1
        if visits > MAX_SEARCH_STATES:
            raise SearchLimit
        if len(group)+len(available)<size:
            return
        if not available and not excluded:
            if len(group)>=2 and len(group)>=size:
                if len(group)>size:
                    largest.clear()
                    size = len(group)
                largest.append(tuple(sorted(group)))
            return
        pivot = min(available|excluded, key=lambda ref:(-len(available&neighbors[ref]),ref))
        for ref in sorted(available-neighbors[pivot]):
            search((*group,ref),available&neighbors[ref],excluded&neighbors[ref])
            available.remove(ref)
            excluded.add(ref)

    search((),set(refs),set())
    return sorted(largest)


def review_constraints():
    path = ROOT/'review-constraints.json'
    if not path.exists():
        return set()
    return {tuple(sorted(pair)) for record in read(path) for pair in record['separate_pairs']}


def review_standalones():
    path = ROOT/'review-constraints.json'
    return {record['kept_separate'] for record in read(path)} if path.exists() else set()


def allowed(left,right,separate,standalone):
    return (left,right) not in separate and left not in standalone and right not in standalone


def compare_case(evidence, refs, separate, standalone=frozenset()):
    if len(refs)>MAX_PROFILES:
        return 'candidate_search_limit', ()
    states = {(left,right):evidence.pair(left,right) for left,right in combinations(refs,2)
              if allowed(left,right,separate,standalone)}
    try:
        cliques = maximum_cliques(refs,lambda a,b:states.get((a,b),{}).get('state')=='compatible')
    except SearchLimit:
        return 'candidate_search_limit', ()
    if len(cliques)>1:
        return 'tied_maximum_subsets', ()
    if cliques:
        return ('complete_subset' if len(cliques[0])==len(refs) else 'supported_subset'), cliques[0]
    reasons = Counter(r for verdict in states.values() for r in verdict['reasons'])
    if any(not allowed(a,b,separate,standalone) for a,b in combinations(refs,2)):
        reasons['reviewed_separate'] += 1
    return min(reasons,key=lambda r:(-reasons[r],r)) if reasons else 'no_supported_subset', ()


def score_year(year):
    path = ROOT/'comparisons'/f'{year}.sqlite3'
    with sqlite3.connect(path,uri=True) as db:
        attach_archives(db)
        db.execute('PRAGMA cache_size=-90000')
        db.execute("""CREATE TABLE IF NOT EXISTS scored
            (w INTEGER,k INTEGER,reason TEXT NOT NULL,subset TEXT NOT NULL,
             PRIMARY KEY(w,k)) WITHOUT ROWID""")
        evidence = Evidence(db)
        separate = review_constraints()
        standalone = review_standalones()
        expected = db.execute('SELECT COUNT(*) FROM contest_data.contests WHERE y=?',(year,)).fetchone()[0]
        rows = db.execute("""SELECT c.w,c.k,c.candidates FROM contest_data.contests c
            LEFT JOIN scored s USING(w,k) WHERE c.y=? AND s.w IS NULL ORDER BY c.seed,c.w,c.k""",(year,))
        batch = []
        for w,k,payload in rows:
            refs = [candidate['profile_ref'] for candidate in json.loads(payload)]
            check(refs==sorted(set(refs)) and len(refs)>=2,'Incomplete or duplicated frozen candidates')
            reason, subset = compare_case(evidence,refs,separate,standalone)
            batch.append((w,k,reason,json.dumps(subset,separators=(',',':'))))
            if len(batch)>=4000:
                with db:
                    db.executemany('INSERT INTO scored VALUES (?,?,?,?)',batch)
                batch.clear()
        with db:
            db.executemany('INSERT INTO scored VALUES (?,?,?,?)',batch)
        check(db.execute('SELECT COUNT(*) FROM scored').fetchone()[0]==expected,'Year comparison failed parity')
    Evidence.pair.cache_clear()
    ArchivedEvidence.pair.cache_clear()
    Evidence.internal_overlap.cache_clear()
    Evidence.profile.cache_clear()
    Evidence.work.cache_clear()
    print(f'{year}: scored {expected:,} candidate sets',flush=True)
    return path


def select_components(evidence, subsets, separate, standalone=frozenset()):
    """Reconcile overlapping proposals without ever accepting a transitive-only link."""
    graph = Unions()
    for subset in subsets:
        graph.add(subset)
    counts = Counter()
    accepted = []
    for component in graph.clusters():
        counts['components'] += 1
        refs = component
        while len(refs)>=2:
            try:
                cliques = maximum_cliques(refs,lambda a,b:allowed(a,b,separate,standalone)
                                         and evidence.pair(a,b)['state']=='compatible')
            except SearchLimit:
                counts['component_search_limits'] += 1
                break
            if not cliques:
                break
            occurrences = Counter(ref for clique in cliques for ref in clique)
            unique = [clique for clique in cliques if all(occurrences[ref]==1 for ref in clique)]
            contested = {ref for clique in cliques if clique not in unique for ref in clique}
            if contested:
                counts['components_with_tied_subsets'] += 1
                counts['profiles_with_tied_subsets'] += len(contested)
            accepted.extend(unique)
            removed = set(occurrences)
            refs = [ref for ref in refs if ref not in removed]
    return accepted, dict(counts)


def overlay(db):
    evidence = Evidence(db)
    separate = review_constraints()
    subsets = (json.loads(row[0]) for row in db.execute("SELECT DISTINCT subset FROM candidate_results WHERE subset!='[]'"))
    standalone = review_standalones()
    groups, stats = select_components(evidence,subsets,separate,standalone)
    db.executescript("""
      CREATE TABLE redirects(old_ref TEXT PRIMARY KEY, new_ref TEXT NOT NULL,evidence_json TEXT NOT NULL);
      CREATE TABLE assignments(work_id TEXT,source_updated_at TEXT,author_offset INTEGER,previous_ref TEXT,
                               profile_ref TEXT,profile_state TEXT,reason_code TEXT,evidence_json TEXT NOT NULL,
                               PRIMARY KEY(work_id,source_updated_at,author_offset)) WITHOUT ROWID;
      CREATE TABLE groups(profile_ref TEXT PRIMARY KEY,members TEXT NOT NULL,positions INTEGER,works INTEGER);
    """)
    for group in groups:
        winner = evidence.winner(group)
        direct = {(a,b):evidence.pair(a,b) for a,b in combinations(group,2)}
        check(all(pair['state']=='compatible' for pair in direct.values())
              and not direct.keys()&separate and not standalone.intersection(group),'Group has an unsupported direct comparison')
        profiles = {r:evidence.profile(r) for r in group}
        members = [row for r in group for row in profiles[r][1]]
        dois = [d for row in members if (d:=doi(row['doi']))]
        check(len({key(row) for row in members})==len({row['work_id'] for row in members})==len(members)
              and len(dois)==len(set(dois)) and not any(guarded(row) for row in members)
              and len(set().union(*(p[3] for p in profiles.values())))<=1,
              'A duplicate, held assignment, or conflicting ORCID entered a merge')
        db.execute('INSERT INTO groups VALUES (?,?,?,?)',(winner,json.dumps(group),len(members),len(members)))
        for ref in group:
            if ref==winner:
                continue
            pair = direct[tuple(sorted((ref,winner)))]
            explanation = ('Your paper was already assigned to a profile that was merged into this one. '
                           'Works in the two profiles show compatible author names, matching raw affiliations '
                           'and corroborating research topics.')
            detail = dict(rule=RULE,explanation=explanation,previous_profile_ref=ref,
                          profile_ref=winner,comparison=pair['evidence'])
            payload = json.dumps(detail,ensure_ascii=False)
            db.execute('INSERT INTO redirects VALUES (?,?,?)',(ref,winner,payload))
            db.executemany('INSERT INTO assignments VALUES (?,?,?,?,?,?,?,?)',
                           ((*key(row),ref,winner,row['profile_state'],RULE,payload) for row in profiles[ref][1]))
    check(db.execute('''SELECT COUNT(*) FROM redirects r LEFT JOIN redirects t ON r.new_ref=t.old_ref
                        WHERE r.old_ref=r.new_ref OR t.old_ref IS NOT NULL''').fetchone()[0]==0,
          'New redirects must point directly to active survivors')
    check(db.execute('''SELECT COUNT(*) FROM assignments a LEFT JOIN redirects r ON a.previous_ref=r.old_ref
                        WHERE a.profile_state!='grouped' OR r.new_ref IS NULL OR a.profile_ref!=r.new_ref
                           OR NOT json_valid(a.evidence_json)''').fetchone()[0]==0,
          'Assignment overlay failed redirect, hold or explanation parity')
    aliases = ROOT/'aliases.sqlite3'
    check((ROOT/'aliases-archive-receipt.json').is_file(),'Missing published alias audit archive')
    db.execute('ATTACH DATABASE ? AS alias_data',(aliases.resolve().as_uri()+'?mode=ro',))
    check(db.execute("""SELECT COUNT(*) FROM alias_data.aliases a
        LEFT JOIN redirects r ON a.previous_ref=r.old_ref
        LEFT JOIN groups g ON a.previous_ref=g.profile_ref
        WHERE r.old_ref IS NOT NULL OR g.profile_ref IS NOT NULL""").fetchone()[0]==0,
          'An active candidate reference is already an alias')
    db.execute("""CREATE TABLE alias_updates(previous_ref TEXT PRIMARY KEY, previous_target TEXT NOT NULL,
                                             new_ref TEXT NOT NULL)""")
    db.execute("""INSERT INTO alias_updates
        SELECT a.previous_ref,a.profile_ref,r.new_ref
        FROM alias_data.aliases a JOIN redirects r ON a.profile_ref=r.old_ref""")
    check(db.execute("""SELECT COUNT(*) FROM alias_updates a
        LEFT JOIN redirects r ON a.new_ref=r.old_ref
        WHERE r.old_ref IS NOT NULL OR a.previous_ref=a.new_ref""").fetchone()[0]==0,
          'Repointing affected aliases introduced a chained or circular redirect')
    return stats | {'existing_alias_targets_updated':db.execute('SELECT COUNT(*) FROM alias_updates').fetchone()[0]}


def main():
    (ROOT/'comparisons').mkdir(exist_ok=True)
    draft = ROOT/'draft.sqlite3'
    check(not draft.exists(),'Draft already built')
    working = ROOT/'draft.incomplete.sqlite3'
    source_paths = [Path(__file__),Path(__file__).with_name('competing_profile_scale_score.py'),
                    Path(__file__).with_name('competing_profile_merge.py'),
                    Path(__file__).with_name('compatible_names.py'),
                    Path(__file__).with_name('competing_topic_families.json'),
                    Path(__file__).with_name('competing_profile_broader.py'),
                    *sorted(ROOT.glob('*-archive-receipt.json')),
                    *ROOT.glob('review-constraints.json')]
    save(ROOT/'score-inputs.json',{str(path):digest(path) for path in source_paths})
    with sqlite3.connect(working,uri=True) as db:
        attach_archives(db)
        years = [r[0] for r in db.execute('SELECT DISTINCT y FROM contest_data.contests ORDER BY y DESC')]
        check(all(2014<=year<=2026 for year in years),'Unexpected publication year')
        # Year shards are independently resumable under the frozen input hashes.
        # Only the unpublished assembled overlay is rebuilt after interruption.
        db.executescript("""
            DROP TABLE IF EXISTS candidate_results;
            DROP TABLE IF EXISTS assignments;
            DROP TABLE IF EXISTS groups;
            DROP TABLE IF EXISTS redirects;
            DROP TABLE IF EXISTS alias_updates;
            CREATE TABLE candidate_results(w INTEGER,k INTEGER,reason TEXT,subset TEXT,
                                           PRIMARY KEY(w,k)) WITHOUT ROWID;
        """)
        with ProcessPoolExecutor(max_workers=6,mp_context=get_context('spawn')) as pool:
            for path in pool.map(score_year,years):
                db.execute('ATTACH DATABASE ? AS shard',(str(path),))
                with db:
                    db.execute('INSERT INTO candidate_results SELECT * FROM shard.scored')
                db.execute('DETACH DATABASE shard')
        check(db.execute('SELECT COUNT(*) FROM candidate_results').fetchone()
              ==db.execute('SELECT COUNT(*) FROM contest_data.contests').fetchone(),'Score coverage incomplete')
        with db:
            db.execute('CREATE INDEX candidate_outcomes ON candidate_results(reason)')
            stats = overlay(db)
        check(db.execute('PRAGMA quick_check').fetchone()==('ok',),'Draft integrity check failed')
    working.replace(draft)
    save(ROOT/'graph-audit.json',stats)


if __name__ == '__main__':
    os.umask(0o077)
    main()
