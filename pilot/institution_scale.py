"""Run full-slice institution resolution in a capped, private BigQuery session."""
import argparse
import os
from pathlib import Path
import subprocess

from .extract import HEADER, PROJECT, REGION, SOURCE, check, run
from .institution_extract import (IMPORTER, PUBLISHED, PROFILE_DATASET, RETRACTIONS, WORK,
                                  evidence_snapshots, importer_where, literal)
from .institution_resolve import bounds, normalize
from .publish_2025 import save
from .publish_2026 import digest, read
from .sizes import collect

ROOT = Path('reports/institution-scale-2014-2026')
PILOT = Path('reports/institution-pilot-01')
SQL = Path(__file__).with_name('institution_scale_sql')
CONSOLIDATED = f'{PROJECT}.{PROFILE_DATASET}'
WORK_PREFIX = 'https://openalex.org/W'


def generated_sql(root):
    folder = root/'institution_scale_sql'
    folder.mkdir(exist_ok=True)
    predicate = importer_where(IMPORTER)
    scope = f"""CREATE TEMP TABLE scope_work AS
WITH scoped AS (
 SELECT w.work_id,w.source_updated_at,w.slice_end,w.dispositions,w.group_refs_hex,
 r.publication_date,r.authors_count,
 COUNT(r.id) OVER(PARTITION BY w.work_id) AS match_count,
 IFNULL(({predicate}),FALSE) AS eligible,
 IFNULL(r.type IN ('article','review') AND r.publication_date>='2014-01-01'
   AND r.primary_location.source.type!='repository' AND r.doi IS NOT NULL AND r.is_paratext IS FALSE,FALSE) AS article_review,
 IFNULL(r.type='retraction' AND r.doi IS NOT NULL,FALSE) AS retraction_notice,
 IFNULL(r.doi IN (SELECT original_paper_doi FROM `{RETRACTIONS}` WHERE original_paper_doi IS NOT NULL
       UNION DISTINCT SELECT retraction_doi FROM `{RETRACTIONS}` WHERE retraction_doi IS NOT NULL),FALSE) AS indexed_doi,
 IFNULL(r.is_retracted,FALSE) AS retracted
 FROM `{CONSOLIDATED}.work_versions` w
 LEFT JOIN `{WORK}` r ON r.id=w.work_id AND r.updated_date=w.source_updated_at
)
SELECT IF(REGEXP_CONTAINS(work_id,r'^https://openalex.org/W[0-9]+$'),
 SAFE_CAST(SUBSTR(work_id,{len(WORK_PREFIX)+1}) AS INT64),NULL) AS work_num,
 * EXCEPT(work_id)
FROM scoped
"""
    # All unqualified fields in the verbatim importer predicate belong to works_raw.
    path = folder/'11scope_temp.sql'
    if path.exists():
        check(path.read_text()==scope,'Importer predicate changed between attempts')
    else:
        path.write_text(scope)
    save(root/'scope-receipt.json',dict(importer_path=str(IMPORTER.resolve()),sha256=digest(IMPORTER),
                                       resolved_predicate=predicate,consolidated_release=CONSOLIDATED))
    public = read(PILOT/'public-orcid-affiliations.json')
    claims = []
    def sql_date(value):
        return f"DATE '{value.isoformat()}'" if value else 'CAST(NULL AS DATE)'
    for profile_ref,items in sorted(public.items()):
        for item in items:
            check(digest(Path(item['evidence_path']))==item['evidence_sha256'],'Archived public ORCID claim changed')
            if not item['institution_id']:
                continue
            start = bounds(item['start'])
            end = bounds(item['end'])
            claims.append(f"""STRUCT({literal(profile_ref)} AS profile_ref,
 {literal(item['institution_id'])} AS institution_id,{literal(normalize(item['organization']))} AS label,
 {str(item['owner_asserted']).upper()} AS owner_asserted,
 {str(item['organization_match_basis']=='orcid_ror').upper()} AS ror_asserted,
 {sql_date(start[1] if start else None)} AS latest_start,
 {sql_date(end[0] if end else None)} AS earliest_end)""")
    check(claims,'Approved public ORCID archive has no matched organization claims')
    orcid = folder/'23public_claims_temp.sql'
    orcid_sql = 'CREATE TEMP TABLE public_claims AS\nSELECT * FROM UNNEST([\n'+',\n'.join(claims)+'\n])\n'
    if orcid.exists():
        check(orcid.read_text()==orcid_sql,'Approved public ORCID inputs changed')
    else:
        orcid.write_text(orcid_sql)
    pilot = folder/'33pilot_check.sql'
    pack = []
    reasons = {'ror_in_raw_affiliation':'R','raw_link_and_catalog_name':'L','exact_unique_catalog_name':'E',
               'raw_name_and_dated_public_orcid':'O','profile_identity_on_hold':'H','sensitive_work_affiliation':'T',
               'raw_name_and_source_link_disagree':'D','competing_institution_candidates':'C',
               'insufficient_explicit_evidence':'U','missing_raw_affiliation':'M'}
    for work in read(PILOT/'decisions.json'):
        for item in work['claims']:
            raw = literal(item['raw']).replace(';',r'\u003b') if item['raw'] is not None else 'CAST(NULL AS STRING)'
            proposal = literal(item['proposal']) if item['proposal'] is not None else 'CAST(NULL AS STRING)'
            pack.append(f"""STRUCT({int(work['work_id'].split('/W')[-1])} AS work_num,
 {int(work['author_offset'])} AS author_offset,{raw} AS raw,{literal(reasons[item['reason']])} AS expected,
 {proposal} AS expected_id,{str(not item['raw_offsets'] and not item['linked_offsets']).upper()} AS implicit_missing)""")
    parity = """WITH pilot AS (SELECT * FROM UNNEST([\n"""+',\n'.join(pack)+"""\n]))
SELECT COUNT(*) AS pilot_claims,
 COUNTIF(IF(p.implicit_missing,d.work_num IS NOT NULL,
     d.work_num IS NULL OR d.reason IS DISTINCT FROM p.expected OR d.proposal IS DISTINCT FROM p.expected_id)) AS errors
FROM pilot p
LEFT JOIN affiliation_decisions d ON p.work_num=d.work_num AND p.author_offset=d.author_offset
 AND p.raw IS NOT DISTINCT FROM d.raw
"""
    if pilot.exists():
        check(pilot.read_text()==parity,'Pilot parity fixture changed')
    else:
        pilot.write_text(parity)
    return [path,orcid,pilot]


def stage_result(root,name):
    return read(root/'results'/f'{name}.json')


def check_scope(root,manifest):
    scope = stage_result(root,'12scope_check')[0]
    check(not int(scope['invalid']) and int(scope['works'])==int(scope['distinct_works'])==int(manifest['works'])
          and int(scope['positions'])==int(manifest['authorships']),'Scope or exact source keys failed reconciliation')


def scale(root,start,end):
    active = subprocess.check_output(['gcloud','auth','list','--filter=status:ACTIVE',
                                       '--format=value(account)'],text=True).strip()
    configured = subprocess.check_output(['gcloud','config','get-value','project'],text=True).strip()
    check(active and configured==PROJECT,'Unexpected active configuration')
    manifest = read(PUBLISHED/'release.json')['manifest']
    prior = read(PILOT/'audit.json')['estimate_cumulative_usd']
    evidence = evidence_snapshots()
    (root/'results').mkdir(exist_ok=True,parents=True)
    pins = root/'sources-before.json'
    if pins.exists():
        check(read(pins)==evidence,'Evidence source changed between attempts')
    else:
        save(pins,evidence)
    settings = root/'settings.json'
    config = dict(prior=prior,project=PROJECT,region=REGION,source=SOURCE,profile_catalog=CONSOLIDATED)
    if settings.exists():
        check(read(settings)==config,'Run parameters changed')
    else:
        save(settings,config)
    ledger = root/'cost-ledger.csv'
    if not ledger.exists():
        ledger.write_text(HEADER+'\n')
    for path in sorted([*SQL.glob('[0-9][0-9]*.sql'),*generated_sql(root)],key=lambda p:p.name):
        number = int(path.name[:2])
        if number>end:
            break
        if not (root/'results'/f'{path.stem}.json').exists():
            check(number>=start,f'Missing earlier stage {path.stem}')
            run(root,prior,path)
        if path.stem=='02release':
            data = stage_result(root,path.stem)
            check(len(data)==1 and all(str(manifest[k])==str(data[0][k]) for k in data[0])
                  and data[0]['source_modified_ms']==evidence['works']['lastModifiedTime']
                  and data[0]['state']=='validated','Consolidated release or raw source changed')
        if path.stem=='12scope_check':
            check_scope(root,manifest)
        if path.stem=='27evidence_check':
            n = {k:int(v) for k,v in stage_result(root,path.stem)[0].items()}
            check(not n['invalid'] and n['raw_inputs']==n['decided_raw']
                  and n['linked_inputs']==n['linked_mappings']==n['decided_linked']
                  and n['input_claims']==n['decisions'], 'Affiliation evidence coverage differs')
        if path.stem=='31archive_check':
            n = {k:int(v) for k,v in stage_result(root,path.stem)[0].items()}
            scope = stage_result(root,'12scope_check')[0]
            check(n['works']==n['distinct_works']==int(scope['eligible_works'])
                  and n['authorships']==int(scope['eligible_positions'])
                  and n['explicit_claims']==int(stage_result(root,'27evidence_check')[0]['decisions']),
                  'Packed decisions failed scope reconciliation')
        if path.stem=='33pilot_check':
            check(int(stage_result(root,path.stem)[0]['errors'])==0,'Scaled decisions differ on the pilot fixture')
        if path.stem=='35hold_guard':
            guard = stage_result(root,path.stem)[0]
            check(not int(guard['violations']) and not int(guard['missing_source_codes']),
                  'Protected affiliation claim or source author disposition did not reconcile')
        if path.stem=='36work_keys':
            key_check = stage_result(root,path.stem)[0]
            check(not int(key_check['errors']) and int(key_check['works'])==int(manifest['works']),
                  'Compact work keys do not round-trip to the published IDs')
        if path.stem=='37profile_check':
            check(not int(stage_result(root,path.stem)[0]['errors']),
                  'Profile affiliation rolls up to an invalid or held profile')
        if path.stem=='38release':
            check(stage_result(root,path.stem)==stage_result(root,'02release'),'Consolidated release manifest changed')
    if end>=38:
        after = evidence_snapshots()
        check(after==evidence,'Evidence source changed during full-scale resolution')
        save(root/'sources-after.json',after)


if __name__=='__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument('--root',type=Path,default=ROOT)
    parser.add_argument('--start',type=int,default=1)
    parser.add_argument('--end',type=int,default=99)
    parser.add_argument('--sizes',action='store_true')
    options = parser.parse_args()
    if options.sizes:
        collect(options.root)
    else:
        scale(options.root,options.start,options.end)
