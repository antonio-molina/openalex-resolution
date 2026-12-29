"""Extract a bounded institution pilot from importer-eligible published positions."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess

from .extract import PROJECT, REGION, SOURCE, check
from .profile_bundle import BUNDLE, readonly
from .publish_2025 import cloud_snapshot, save
from .publish_2026 import digest, query, read, show
from .publish_profiles_payload import DEST as PROFILE_DATASET

ROOT = Path('reports/institution-pilot-01')
CATALOG = Path('reports/profile-consolidation-2014-2026')
PUBLISHED = Path('reports/publish-profiles-2014-2026-v1')
ORCID_ARCHIVE = Path('reports/validation-01/orcid')
IMPORTER = Path('../openalex-importer/src/main/resources/structure_raw_data_in_bq/structure_works.sql')
RETRACTIONS = f'{PROJECT}.scitility_sept26.all_retractions'
WORK = f'{PROJECT}.{SOURCE}.works_raw'
STRATA = {
    'early': "profile_state='grouped' AND last_year<=2019",
    'middle': "profile_state='grouped' AND first_year>=2020 AND last_year<=2024",
    'cross_year': "profile_state='grouped' AND historical_authorships>0 AND authorships_2026>0",
    'held': "profile_state='grouped_on_hold'",
}


def literal(value):
    return json.dumps(value,ensure_ascii=False)


def work_keys(rows):
    return sorted({(x['work_id'],x['source_updated_at']) for x in rows})


def position_keys(rows):
    return sorted({(x['work_id'],x['source_updated_at'],x['author_offset']) for x in rows})


def keys_sql(keys):
    return ',\n '.join(
        f'STRUCT({literal(w)} AS work_id,TIMESTAMP {literal(ts)} AS source_updated_at'
        +(f', {extra[0]} AS author_offset' if extra else '')+')'
        for w,ts,*extra in keys
    )


def sample(root):
    approved = read(CATALOG/'audit.json')['review_catalog']
    archive = CATALOG/BUNDLE
    check(archive.stat().st_size==approved['bytes'] and digest(archive)==approved['sha256'],
          'Approved consolidated catalog changed')
    check(read(PUBLISHED/'release.json')['manifest']['catalog_sha256']==approved['sha256'],
          'Published manifest differs from the review catalog')
    accounts = sorted(p.name.split('.')[0] for p in (ORCID_ARCHIVE/'records').glob('*.employments.json'))
    rows, profiles = [], []
    with sqlite3.connect(readonly(archive),uri=True) as db:
        db.row_factory = sqlite3.Row
        pairs = [(r,'archived_public_employment') for r in db.execute(
            'SELECT * FROM group_profiles WHERE orcid IN ('+','.join('?'*len(accounts))+') ORDER BY profile_ref',accounts)]
        refs = {r['profile_ref'] for r,_ in pairs}
        for label,sql in STRATA.items():
            candidates = db.execute(f'SELECT * FROM group_profiles WHERE works BETWEEN 2 AND 8 AND ({sql}) '
                                    'ORDER BY profile_ref LIMIT 12')
            chosen = [r for r in candidates if r['profile_ref'] not in refs][:4]
            check(len(chosen)==4,'Pilot stratum unavailable')
            pairs.extend((r,label) for r in chosen)
            refs.update(r['profile_ref'] for r in chosen)
        for group,label in pairs:
            members = db.execute('''SELECT w.work_id,w.source_updated_at,m.author_offset,m.slice_end,m.code,d.disposition
                FROM group_memberships m JOIN work_versions w USING(work_id)
                JOIN disposition_codes d ON d.code=m.code WHERE m.profile_ref=?
                ORDER BY m.slice_end,m.work_id''',(group['profile_ref'],)).fetchall()
            check(len(members)==group['works'],'Sample group membership mismatch')
            slots = {i*(len(members)-1)//5 for i in range(6)} if label=='archived_public_employment' and len(members)>8 else set(range(len(members)))
            profiles.append(dict(profile_ref=group['profile_ref'],canonical_name=group['canonical_name'],
                                 orcid=group['orcid'],state=group['profile_state'],stratum=label,
                                 known_works=len(members),sampled_positions=len(slots)))
            rows.extend(dict(r,profile_ref=group['profile_ref'],state=group['profile_state'],stratum=label)
                        for i,r in enumerate(members) if i in slots)
        # Select one unresolved control from up to eight sampled works with an unresolved byline.
        controls = []
        for work,ts in work_keys(rows):
            packed = db.execute('SELECT dispositions,slice_end FROM work_versions WHERE work_id=?',(work,)).fetchone()
            for offset,code in enumerate(packed[0]):
                if code=='U':
                    controls.append(dict(work_id=work,source_updated_at=ts,author_offset=offset,slice_end=packed[1],
                                         code=code,disposition='unresolved_no_orcid',profile_ref=None,
                                         state='unresolved',stratum='unresolved_control'))
                    break
            if len(controls)==8:
                break
        rows.extend(controls)
    check(len(rows)==len(position_keys(rows)) and len(rows)<=180 and len(controls)==8,'Sample bounds or uniqueness failed')
    save(root/'sample.json',dict(profiles=profiles,rows=rows))
    print(f'Selected {len(profiles)} profiles and {len(rows)} positions including {len(controls)} standalone controls.',flush=True)


def importer_where(path):
    sql = path.read_text()
    predicate = sql.split('\nWHERE ',1)[1].strip().removesuffix(';')
    for key,value in {'<PROJECT_ID>':PROJECT,'<SCITILITY_DATASET>':'scitility_sept26',
                      '<ALL_RETRACTIONS_TABLE_NAME>':'all_retractions'}.items():
        predicate = predicate.replace(key,value)
    check(not re.search(r'<[A-Z_]+>',predicate) and ';' not in predicate and predicate.count(RETRACTIONS)==2,
          'Unrecognized importer eligibility configuration')
    return predicate


def evidence_snapshots():
    refs = dict(works=f'{PROJECT}:{SOURCE}.works_raw',institutions=f'{PROJECT}:{SOURCE}.institutions_raw',
                retractions=f'{PROJECT}:scitility_sept26.all_retractions',release=f'{PROJECT}:{PROFILE_DATASET}.release_manifest')
    snapshot = {}
    for kind,ref in refs.items():
        m = show(ref)
        check(m['location']==REGION,'Evidence source is not in the agreed region')
        snapshot[kind] = {k:m[k] for k in ('tableReference','location','type','lastModifiedTime','numRows','schema')}
    return snapshot


def run(root, stage, sql):
    dest = root/'sql'/f'{stage}.sql'
    if dest.exists():
        check(dest.read_text()==sql,'Pilot SQL changed')
    else:
        dest.write_text(sql)
    existing = root/'results'/f'{stage}.json'
    if existing.exists():
        return read(existing)
    prior = read(PUBLISHED/'audit.json')['estimated_cumulative_with_first_month_usd']
    return query(root,stage,dest,prior=prior,extra_reads=(RETRACTIONS,f'{PROJECT}.{SOURCE}.institutions_raw',
                                                       f'{PROJECT}.{PROFILE_DATASET}.release_manifest'))


def extract(root):
    active = subprocess.check_output(['gcloud','auth','list','--filter=status:ACTIVE',
                                       '--format=value(account)'],text=True).strip()
    configured = subprocess.check_output(['gcloud','config','get-value','project'],text=True).strip()
    check(active and configured==PROJECT,'Unexpected active configuration')
    root.mkdir(exist_ok=True,parents=True)
    (root/'sql').mkdir(exist_ok=True)
    (root/'results').mkdir(exist_ok=True)
    (root/'publication-ledger.jsonl').touch()
    if not (root/'sample.json').exists():
        sample(root)
    frozen = read(root/'sample.json')
    before = evidence_snapshots()
    if (root/'sources-before.json').exists():
        check(read(root/'sources-before.json')==before,'Evidence source changed between extractions')
    else:
        save(root/'sources-before.json',before)
    manifest = run(root,'release_pin',
                   f'SELECT release_id,state,source_modified_ms,catalog_sha256 FROM `{PROJECT}.{PROFILE_DATASET}.release_manifest`\n')
    pin = read(PUBLISHED/'release.json')['manifest']
    check(len(manifest)==1 and all(str(pin[k])==str(manifest[0][k]) for k in
                                 ('release_id','state','source_modified_ms','catalog_sha256'))
          and manifest[0]['source_modified_ms']==before['works']['lastModifiedTime'],'Published profile or raw snapshot changed')
    where = importer_where(IMPORTER)
    save(root/'importer-scope.json',dict(path=str(IMPORTER.resolve()),sha256=digest(IMPORTER),
                                       resolved_predicate=where))
    selected = keys_sql(work_keys(frozen['rows']))
    rows = run(root,'eligibility',f"""WITH wanted AS (SELECT * FROM UNNEST([{selected}])),
 eligible AS (
  SELECT w.id,w.updated_date,w.publication_date,w.type,w.is_retracted,
  IFNULL(w.type IN ('article','review') AND w.publication_date>='2014-01-01'
    AND w.primary_location.source.type!='repository' AND w.doi IS NOT NULL AND w.is_paratext IS FALSE,FALSE) AS article_review,
  IFNULL(w.type='retraction' AND w.doi IS NOT NULL,FALSE) AS retraction_notice,
  IFNULL(w.doi IN (SELECT original_paper_doi FROM `{RETRACTIONS}` WHERE original_paper_doi IS NOT NULL
       UNION DISTINCT SELECT retraction_doi FROM `{RETRACTIONS}` WHERE retraction_doi IS NOT NULL),FALSE) AS indexed_retraction_doi
  FROM `{WORK}` w JOIN wanted k ON w.id=k.work_id AND w.updated_date=k.source_updated_at
  WHERE {where}
 )
 SELECT k.work_id,FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ',k.source_updated_at,'UTC') AS source_updated_at,
   e.publication_date,e.type,e.is_retracted,e.article_review,e.retraction_notice,e.indexed_retraction_doi,
   COUNT(e.id) OVER(PARTITION BY k.work_id,k.source_updated_at) AS eligible_versions
 FROM wanted k LEFT JOIN eligible e ON e.id=k.work_id AND e.updated_date=k.source_updated_at
 ORDER BY k.work_id,k.source_updated_at
 """)
    check(len(rows)==len(work_keys(frozen['rows'])) and all(int(r['eligible_versions']) in (0,1) for r in rows),
          'Work version scope could not be reconciled uniquely')
    eligible = {(r['work_id'],r['source_updated_at']) for r in rows if int(r['eligible_versions'])==1}
    in_scope = [r for r in frozen['rows'] if (r['work_id'],r['source_updated_at']) in eligible]
    check(in_scope,'No sampled positions meet importer eligibility')
    keys = keys_sql(position_keys(in_scope))
    prefix = f"""WITH wanted AS (SELECT * FROM UNNEST([{keys}]))
 SELECT k.work_id,FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ',k.source_updated_at,'UTC') AS source_updated_at,
 k.author_offset,TRUE AS found,
 """
    suffix = f"""
 FROM `{WORK}` w JOIN wanted k ON w.id=k.work_id AND w.updated_date=k.source_updated_at
 CROSS JOIN UNNEST(w.authorships.list) a WITH OFFSET author_idx
 WHERE author_idx=k.author_offset ORDER BY work_id,source_updated_at,author_offset
 """
    projections = {
        'raw_strings':"""ARRAY(SELECT AS STRUCT idx,x.element AS raw
            FROM UNNEST(a.element.raw_affiliation_strings.list) x WITH OFFSET idx) AS strings""",
        'linked_strings':"""ARRAY(SELECT AS STRUCT idx,x.element.raw_affiliation_string AS raw
            FROM UNNEST(a.element.affiliations.list) x WITH OFFSET idx) AS strings""",
        'linked_ids':"""ARRAY(SELECT AS STRUCT idx,ARRAY(SELECT i.element FROM UNNEST(x.element.institution_ids.list) i
            WHERE i.element IS NOT NULL) AS ids
            FROM UNNEST(a.element.affiliations.list) x WITH OFFSET idx) AS links""",
    }
    for stage,projection in projections.items():
        extracted = run(root,stage,prefix+projection+suffix)
        check(position_keys([dict(r,author_offset=int(r['author_offset'])) for r in extracted])==position_keys(in_scope)
              and len(extracted)==len(in_scope) and all(r['found'] in (True,'true') for r in extracted),
              'Authorship projection differs from the selected version and offsets')
    after = evidence_snapshots()
    check(before==after,'Evidence sources changed during extraction')
    save(root/'sources-after.json',after)
    print(f'Extracted {len(in_scope)} in-scope byline positions from {len(eligible)} exact work versions.',flush=True)


if __name__=='__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument('--root',type=Path,default=ROOT)
    extract(parser.parse_args().root)
