"""Assemble the private profile catalog and reconcile it to the published evidence."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import sqlite3

from .consolidate_profiles import ROOT, published, release_fingerprint, result, verify_pins, verify_shards
from .extract import check
from .history_audit import costs
from .profile_bundle import (
    BUNDLE, PROFILE_SCHEMA, PROFILE_STAGE, WORK_STAGE, connect_review, occurrence_ref, readonly,
)
from .publish_2025 import save
from .publish_2026 import digest, read

VIEWS = """
CREATE VIEW standalone_authorships AS
 SELECT w.work_id,w.source_updated_at,o.author_offset,w.slice_end,d.disposition,
 CASE WHEN EXISTS (
   SELECT 1 FROM multiple_orcid_holds h WHERE h.work_id=w.work_id
    AND h.source_updated_at=w.source_updated_at AND h.author_offset=o.author_offset
 ) THEN 'held' ELSE d.state END AS profile_state
 FROM work_versions w
 CROSS JOIN author_offsets o ON o.author_offset<LENGTH(w.dispositions)
 JOIN disposition_codes d ON d.code=SUBSTR(w.dispositions,o.author_offset+1,1)
 WHERE d.state!='grouped';

CREATE VIEW authorship_assignments AS
 SELECT m.work_id,w.source_updated_at,m.author_offset,m.slice_end,d.disposition,p.profile_state,m.profile_ref
 FROM group_memberships m JOIN work_versions w USING(work_id)
 JOIN disposition_codes d ON d.code=m.code JOIN group_profiles p USING(profile_ref)
 UNION ALL
 SELECT work_id,source_updated_at,author_offset,slice_end,disposition,profile_state,
 occurrence_ref(work_id,source_updated_at,author_offset)
 FROM standalone_authorships;

CREATE VIEW author_profiles AS
 SELECT profile_ref,canonical_name,orcid,profile_state,origin_slice_end,works,authorships,
 first_year,last_year,by_year_json,aliases_json,
 NULL AS standalone_work_id,NULL AS standalone_source_updated_at,NULL AS standalone_author_offset,
 NULL AS standalone_disposition
 FROM group_profiles
 UNION ALL
 SELECT occurrence_ref(work_id,source_updated_at,author_offset),NULL,NULL,profile_state,slice_end,
 1,1,CASE WHEN slice_end>=2025 THEN slice_end END,CASE WHEN slice_end>=2025 THEN slice_end END,
 NULL,NULL,work_id,source_updated_at,author_offset,disposition
 FROM standalone_authorships;
"""


def receipts(root):
    releases = published(root)
    verify_pins(root,releases)
    verify_shards(root)
    check(release_fingerprint(read(root/'releases-before.json'))
          ==release_fingerprint(read(root/'releases-after.json'))
          and result(root,'01metadata')==result(root,'39metadata')
          and result(root,'02releases')==result(root,'39releases'),'Published inputs changed')
    summary = result(root,'21profile_check')[0]
    groups = int(summary['profiles'])
    members = int(summary['authorships'])
    check(int(summary['errors'])==0 and groups==int(summary['exported_profiles'])
          and members==int(summary['released_group_memberships']),'Cloud group checks failed')
    lineage = {int(r['origin_slice_end']):r for r in result(root,'27lineage')}
    new_group_field = {2024:'proposed_historical_groups',2025:'proposed_2025_groups',2026:'proposed_groups'}
    check(all(int(lineage[y]['profiles'])==r[new_group_field[y]] for y,r in releases.items()),
          'Consolidated lineage differs from published origins')
    check(sum(int(r['profiles']) for r in lineage.values())==groups,'Profile origin count mismatch')
    local = read(root/'assignment-copy-receipt.json')
    profile_export = read(root/'profile-export-receipt.json')
    check(profile_export['profiles']==groups
          and profile_export['job']==result(root,'26final_profiles_temp')['job']
          and profile_export['verified_shards']==len(result(root,'28profile_shards')),
          'Local approved profile receipt differs from the cloud audit')
    expected_members = {(int(r['slice_end']),r['code']):int(r['memberships'])
                        for r in result(root,'29membership_check')}
    check({(r['slice_end'],r['code']):r['count'] for r in local['memberships']}==expected_members
          and sum(expected_members.values())==members,'Local group membership totals differ from cloud outputs')
    annual = result(root,'24year_summary')
    works = sum(int(r['works']) for r in annual)
    authorships = sum(int(r['authorships']) for r in annual)
    check(works==local['works'] and authorships==local['authorships']
          and works==sum(r['works'] for r in releases.values())
          and authorships==sum(r['authorships'] for r in releases.values())
          and {int(r['publication_year']) for r in annual}==set(range(2014,2027)),
          'Local historical coverage differs from the published scope')
    for row in result(root,'23reference_parity'):
        check(occurrence_ref('https://openalex.org/W1',row['timestamp'],int(row['author_offset']))==row['ref'],
              'Local standalone reference differs from the published BigQuery format')
    holds = {k:int(v) for k,v in result(root,'25hold_check')[0].items()}
    check(not holds['errors'] and holds['held_cases']==4 and holds['held_endpoints']==8,
          'Published hold checks failed')
    held_profiles = sum(int(r['held_profiles']) for r in lineage.values())
    check(held_profiles==holds['flagged_profiles']+holds['newly_explicit_case_group_holds'],
          'Group hold states failed reconciliation')
    statuses = Counter()
    for by_slice in local['statuses'].values():
        statuses.update(by_slice)
    unresolved = sum(n for k,n in statuses.items() if k.startswith('unresolved_'))
    held = sum(n for k,n in statuses.items() if k.startswith('hold_'))
    check(unresolved+held+members==authorships,'Standalone and grouped positions do not reconcile')
    return dict(**costs(root),works=works,authorships=authorships,grouped_profiles=groups,grouped_authorships=members,
                held_group_profiles=held_profiles,standalone_authorships=unresolved+held,
                unresolved_authorships=unresolved,held_authorships=held,
                consolidated_profile_refs=groups+unresolved+held,statuses=dict(statuses),
                lineage=lineage,annual=annual,hold_counts=holds)


def assemble(root):
    audit = receipts(root)
    path = root/WORK_STAGE
    final = root/BUNDLE
    check(path.exists() and not final.exists(),'Missing prepared assignments or completed bundle already exists')
    with sqlite3.connect(path,uri=True) as db:
        db.execute('PRAGMA cache_size=-1572864')
        db.execute('ATTACH DATABASE ? AS profiles',(readonly(root/PROFILE_STAGE),))
        db.execute(PROFILE_SCHEMA)
        copied = db.execute('INSERT INTO group_profiles SELECT * FROM profiles.group_profiles').rowcount
        check(copied==audit['grouped_profiles'],'Archived profile table lost records')
        db.commit()
        db.execute('DETACH DATABASE profiles')
        db.execute('CREATE UNIQUE INDEX group_profiles_ref ON group_profiles(profile_ref)')
        db.execute('CREATE UNIQUE INDEX group_memberships_work_position ON group_memberships(work_id,author_offset)')
        db.execute('''CREATE TABLE case_profile_holds AS
                   SELECT m.profile_ref,h.case_id,h.side
                   FROM multiple_orcid_holds h JOIN group_memberships m USING(work_id,author_offset)
                   JOIN work_versions w USING(work_id,source_updated_at) WHERE w.slice_end=2026''')
        db.execute('CREATE INDEX case_profile_ref ON case_profile_holds(profile_ref)')
        membership_errors = db.execute('''
           WITH m AS (
             SELECT profile_ref,COUNT(*) n,SUM(slice_end=2024) yh,SUM(slice_end=2025) y25,SUM(slice_end=2026) y26
             FROM group_memberships GROUP BY profile_ref
           )
           SELECT COUNT(*) FROM group_profiles p LEFT JOIN m USING(profile_ref)
           WHERE m.n IS NOT p.authorships OR p.works!=p.authorships OR m.yh IS NOT p.historical_authorships
             OR m.y25 IS NOT p.authorships_2025 OR m.y26 IS NOT p.authorships_2026
           ''').fetchone()[0]
        check(not membership_errors,'Assigned work membership differs from the consolidated profiles')
        held_groups, hold_errors = db.execute('''
           SELECT SUM(profile_state='grouped_on_hold'),SUM((profile_state='grouped_on_hold')!=(
              EXISTS (SELECT 1 FROM profile_hold_events h WHERE h.profile_ref=p.profile_ref)
              OR EXISTS (SELECT 1 FROM case_profile_holds h WHERE h.profile_ref=p.profile_ref)
           )) FROM group_profiles p
           ''').fetchone()
        check(not hold_errors and held_groups==audit['held_group_profiles']
              and db.execute('SELECT COUNT(*) FROM case_profile_holds').fetchone()[0]
              ==audit['hold_counts']['grouped_case_endpoints'],'Local case or group hold mismatch')
        check(db.execute('''SELECT COUNT(*) FROM multiple_orcid_holds h JOIN work_versions w
                   USING(work_id,source_updated_at) WHERE w.slice_end=2026 AND h.author_offset>=0
                   AND h.author_offset<LENGTH(w.dispositions)''').fetchone()[0]
              ==audit['hold_counts']['held_endpoints'],'Case endpoints no longer match their published positions')
        case_overrides = db.execute('''
           SELECT COUNT(*) FROM (
            SELECT DISTINCT h.work_id,h.source_updated_at,h.author_offset
            FROM multiple_orcid_holds h JOIN work_versions w USING(work_id,source_updated_at)
            JOIN disposition_codes d ON d.code=SUBSTR(w.dispositions,h.author_offset+1,1)
            WHERE d.state='unresolved'
           )''').fetchone()[0]
        audit['standalone_case_overrides'] = case_overrides
        db.execute('CREATE TABLE review_metadata(property TEXT PRIMARY KEY,value TEXT NOT NULL) WITHOUT ROWID')
        db.executemany('INSERT INTO review_metadata VALUES (?,?)',(
            ('status','private_review'),('released_inputs',json.dumps(published(root))),
            ('format','openalex-profile-review-v1'),('scope','2014–2026'),
        ))
        db.executescript(VIEWS)
        check(db.execute('PRAGMA quick_check').fetchone()==('ok',),'Catalog SQLite integrity failed')
        db.commit()
    with connect_review(path) as db:
        work = db.execute("SELECT work_id,LENGTH(dispositions) FROM work_versions WHERE "
                          "INSTR(dispositions,'P')>0 AND INSTR(dispositions,'U')>0 LIMIT 1").fetchone()
        positions = db.execute('SELECT profile_ref,profile_state FROM authorship_assignments WHERE work_id=?',
                               (work[0],)).fetchall()
        check(len(positions)==work[1] and any(r['profile_state']=='unresolved' for r in positions)
              and all(len(r['profile_ref'])==64 for r in positions),'Mixed byline lookup failed')
        empty = db.execute('SELECT work_id FROM work_versions WHERE dispositions=\'\' LIMIT 1').fetchone()[0]
        check(db.execute('SELECT COUNT(*) FROM authorship_assignments WHERE work_id=?',(empty,)).fetchone()[0]==0,
              'Empty byline acquires an authorship')
    path.replace(final)
    audit['review_catalog'] = dict(path=final.name,bytes=final.stat().st_size,sha256=digest(final))
    save(root/'audit.json',audit)
    print(f"Verified {audit['grouped_profiles']:,} group profiles and "
          f"{audit['standalone_authorships']:,} standalone authorships",flush=True)


if __name__=='__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument('--root',type=Path,default=ROOT)
    assemble(parser.parse_args().root)
