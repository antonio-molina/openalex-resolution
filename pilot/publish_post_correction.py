"""Publish the reviewed rules-only merge and hold overlay as a separate release."""
import json
import os
from pathlib import Path
import subprocess

from .extract import GIB, PROJECT, RATE, REGION, TIB, bq, check
from .full_export import temporary_table
from .institution_extract import IMPORTER, WORK
from .post_correction import BASE, FOLLOWUP, ROOT as REVIEW
from .publish_2026 import absent, digest, log, now, parse, query, read, show
from .publish_orcid_misalignment import expand_references
from .publish_orcid_update import STORAGE_USD_PER_GIB, expect, verify_dataset
from .publish_profiles import check_artifact, entries
from .publish_replay import write_sql
from .publish_seed_promotions import FIELDS, metadata, schema_shape
from .scope_reconciliation import save

ROOT = Path('reports/publish-post-correction-2014-2026-v1')
SQL = Path(__file__).with_name('publish_post_correction_sql')
DEST = 'openalex_resolution_sept26_post_correction_2014_2026_v1'
BUDGET = 150
APPROVED = {
    'review-reports.json':'b28b08b39e8ea0b0806fb63010f535b1bb87ffe72319ea21537f9f098e0fa987',
    'draft-sql/authorship_assignments.sql':'5240e925048987b92c727d198c08807c7202d3f60b58198add467e5fd9783899',
    'draft-sql/profile_redirects.sql':'f5b75e7539b2b7ca2d5c5c839f7f60d515ddafbde520c0854ae1277f94073ee4',
}
TABLES = {'routes':('profile_merge_routes','prior_bylines'),
          'profiles':('profile_merge_totals','bylines'),'holds':('hold_release_overlay','held_bylines')}


def view_schema(fields,from_table):
    shape = schema_shape(fields)
    if not from_table:
        return shape

    def nullable(items):
        return [(name,kind,'NULLABLE' if mode=='REQUIRED' else mode,nullable(nested))
                for name,kind,mode,nested in items]

    return nullable(shape)


def definitions(base,dest,baseline,review,refs,*,established_first=False):
    views = {name:f'SELECT * FROM `{base}.{name}`\n' for name,item in baseline.items() if item['type']=='VIEW'}
    for name in ('approved_orcid_corrections','orcid_hold_releases'):
        views[name] = f'SELECT * FROM `{base}.{name}`\n'
    for name in ('authorship_assignments','profile_redirects'):
        body = (REVIEW/'draft-sql'/f'{name}.sql').read_text()
        for key,(target,_) in TABLES.items():
            body = body.replace(review['draft_tables'][key]['table'].replace(':','.',1),f'{dest}.{target}')
        views[name] = body
    for name in ('group_profiles','author_profiles','provisional_redirects','orcid_corrections'):
        views[name] = (SQL/f'{name}.sql').read_text()
    for name in ('provisional_index','provisional_profiles','provisional_authorships','standalone_authorships'):
        views[name] = f'''SELECT a.* FROM `{base}.{name}` a
 WHERE NOT EXISTS (SELECT 1 FROM `{dest}.profile_merge_routes` r WHERE r.previous_ref=a.profile_ref)
'''
    views['unresolved_reasons'] = f'SELECT work_id,source_updated_at,author_offset,reason_code FROM `{dest}.provisional_authorships`\n'
    views['established_attachments'] = f'''SELECT a.* REPLACE(COALESCE(r.survivor,a.profile_ref) AS profile_ref)
FROM `{base}.established_attachments` a LEFT JOIN `{dest}.profile_merge_routes` r ON r.previous_ref=a.profile_ref
'''
    # The catalog and unresolved reason views require their new dependencies first.
    views = dict(sorted(views.items(),key=lambda item:item[0] in {'author_profiles','unresolved_reasons'}))
    audit = {p.stem:p.read_text() for p in SQL.glob('*.sql') if p.stem.startswith(('store_','audit_'))}
    for key,(target,counter) in TABLES.items():
        source = review['draft_tables'][key]['table'].replace(':','.',1)
        audit[f'store_{target}'] = f'SELECT * FROM `{source}`\n'
        audit[f'audit_{key}_snapshot'] = f'''SELECT COUNT(*) AS records,COALESCE(SUM({counter}),0) AS bylines,
 BIT_XOR(FARM_FINGERPRINT(TO_JSON_STRING(t))) AS xor_hash,
 SUM(CAST(FARM_FINGERPRINT(TO_JSON_STRING(t)) AS BIGNUMERIC)) AS sum_hash FROM `{dest}.{target}` t
'''
    identity = 'FARM_FINGERPRINT(TO_JSON_STRING(STRUCT(work_id,source_updated_at,author_offset,profile_ref)))'
    columns = f'COUNT(*) AS positions,BIT_XOR({identity}) AS identity_xor,SUM(CAST({identity} AS BIGNUMERIC)) AS identity_sum'
    audit['audit_published_keys'] = f'SELECT {columns} FROM `{dest}.authorship_assignments`\n'
    audit['audit_expected_keys'] = f'''SELECT {columns} FROM (
 SELECT CONCAT('https://openalex.org/W',CAST(a.w AS STRING)) AS work_id,a.ts AS source_updated_at,
 a.k AS author_offset,COALESCE(r.survivor,a.profile_ref) AS profile_ref
 FROM `__POSITIONS__` a LEFT JOIN `{dest}.profile_merge_routes` r ON r.previous_ref=a.profile_ref
)\n'''
    audit['audit_natalia'] = f'''SELECT r.survivor,p.authorships,p.orcid,r.rule
FROM `{dest}.profile_merge_routes` r JOIN `{dest}.merged_profiles` p ON p.profile_ref=r.survivor
WHERE r.previous_ref='F0437438C57D7DD03DF00EAEBB1D037DFF39686270E7FB6BEF46BD37C6058961'\n'''
    for name in ('authorship_assignments','provisional_authorships','standalone_authorships'):
        for field in ('evidence','explanation'):
            audit[f'preflight_{name}_{field}'] = f'SELECT {field} FROM (\n{views[name]})\n'
    if established_first:
        overlay = views['authorship_assignments'].replace('END AS explanation)\n',
                'END AS explanation),\n r.previous_ref IS NOT NULL AS changed_in_this_pass\n')
        check('AS changed_in_this_pass' in overlay,'Could not instrument the approved view')
        metrics = audit['audit_bylines'].replace(
            "COUNTIF(reason_code IN ('same_effective_orcid','same_seed_affiliation_or_coauthor')) AS moved,\n"
            " COUNTIF(reason_code='release_after_effective_orcid_recheck') AS release_only,",
            'COUNTIF(changed_in_this_pass) AS moved,')
        audit['audit_bylines'] = metrics.replace('FROM `__DEST__.authorship_assignments`','FROM (\n'+overlay+')')
        del audit['audit_natalia'],audit['audit_natalia_fragments']
    def replace(text):
        for key,value in dict(base=base,dest=dest,**refs).items():
            text = text.replace('__'+key.upper()+'__',value)
        return text
    return ({k:replace(v) for k,v in views.items()},{k:replace(v) for k,v in audit.items()})


def publish(*,established_first=False):
    check(not (ROOT/'release.json').exists(),'Publication is already complete')
    check(subprocess.check_output(['gcloud','config','get-value','project'],text=True).strip()==PROJECT
          and subprocess.check_output(['gcloud','auth','list','--filter=status:ACTIVE',
                                       '--format=value(account)'],text=True).strip(),'Unexpected Cloud configuration')
    check(all(digest(REVIEW/file)==value for file,value in APPROVED.items()),'Approved review artifact changed')
    review = read(REVIEW/'review-reports.json')
    draft_pins = read(REVIEW/'inputs-after.json')
    check(not review['published'] and review['holds']['proposed_clear_bylines']==(0 if established_first else 99)
          and not review['byline_states']['invalid']
          and read(REVIEW/'inputs-before.json')==draft_pins,'Unverified approved review')
    check(not any(review['merges'][k] for k in ('protected_moves','multi_account_clusters','missing_proof','redirect_chain_error')),
          'Reviewed draft has unaddressed merge safeguards')
    base = read(BASE/'release.json')['manifest']
    check(base['state']=='validated' and base['release_id']==review['baseline'] and digest(IMPORTER)==base['importer_sha256'],
          'Importer or validated baseline changed')
    base_ref,dest,target = f"{PROJECT}.{base['release_id']}",f'{PROJECT}.{DEST}',f'{PROJECT}:{DEST}'
    baseline = read(BASE/'output-schema.json')
    baseline_pins = read(BASE/'inputs-after.json') | {f'{base_ref}.{name}':item for name,item in baseline.items()}
    pins = dict(baseline_pins)
    position_stage = '12corpus_temp' if established_first else '11positions_temp'
    refs = dict(positions=temporary_table(read(REVIEW/'results'/f'{position_stage}.json')['job']).replace(':','.',1),
                scope=next(row['table'].replace(':','.',1) for row in read(FOLLOWUP/'temporary-tables.json')
                           if row['stage']=='11work_scope_temp'),
                names=next(ref for ref in draft_pins if ref.endswith('_scale_raw_names')))
    pins[refs['positions']] = read(REVIEW/'temporary-storage.json')['tables'][position_stage]
    for ref in (refs['scope'],refs['names']):
        pins[ref] = draft_pins[ref]
    for row in review['draft_tables'].values():
        ref = row['table'].replace(':','.',1)
        pins[ref] = dict(numRows=str(row['rows']),numBytes=str(row['bytes']),expirationTime=str(row['expiration_ms']))
    views,audit = definitions(base_ref,dest,baseline,review,refs,established_first=established_first)
    views,audit = expand_references(views,audit,pins,dest)
    before = metadata(pins)
    check(all(all(before[ref][key]==value for key,value in expected.items())
              for ref,expected in draft_pins.items() if ref in before),'Published review input has changed')
    (ROOT/'results').mkdir(mode=0o700,parents=True,exist_ok=True)
    (ROOT/'sql').mkdir(exist_ok=True)
    (ROOT/'publication-ledger.jsonl').touch(exist_ok=True)
    save(ROOT/'inputs-before.json',before)
    sql = {name:write_sql(ROOT/'sql',name,body) for name,body in (views|audit).items()}
    ledger = entries(ROOT)
    check({(x['job'],x['event'].removesuffix('_submitted')) for x in ledger if x['event'].endswith('_submitted')}==
          {(x['job'],x['event'].removesuffix('_actual')) for x in ledger if x['event'].endswith('_actual')},
          'A publication job needs reconciliation')
    prior = review['cost']['cumulative_estimated_usd']
    analysis_limit = 5.25 if established_first else 16
    reserve = 1.50 if established_first else 4
    if established_first:
        check(prior+analysis_limit+reserve<=BUDGET,'Publication planning envelope exceeds the remaining budget')
        save(ROOT/'budget-plan.json',dict(prior_estimated_usd=prior,limit_usd=BUDGET,
             maximum_analysis_usd=analysis_limit,maximum_first_month_storage_usd=reserve,
             unallocated_usd=BUDGET-prior-analysis_limit-reserve))
    if not any(x['event']=='dataset_created' and x['dataset']==target for x in ledger):
        absent(target)
        description = ('Reviewed OpenAlex 2014–2026 established-first profile attachments and merges.' if established_first else
                       'Reviewed OpenAlex 2014–2026 rules-only profile merges and hold removals after ORCID correction.')
        made = bq('mk','--dataset','--description='+description,target)
        check(made.returncode==0,(made.stderr or made.stdout)[-500:])
        log(ROOT,event='dataset_created',dataset=target,location=REGION)
    dataset = verify_dataset(target,destination=DEST)
    check(not dataset.get('defaultTableExpirationMs'),'Publication dataset has a table expiration default')

    def run(name,dry=False,store=None):
        receipt = ROOT/'results'/f'{name}.json'
        history = entries(ROOT)
        successful = [x for x in history if x['event']=='query_actual' and x['stage']==name and not x['error']]
        if receipt.exists() and not dry:
            check(len(successful)==1 and any(x['event']=='query_plan' and x['stage']==name and x['query_hash']==digest(sql[name])
                                            for x in history),'Saved job differs from the ledger')
            return read(receipt)
        if store and successful:
            info = parse(bq('show','-j',successful[0]['job']))
            config = info['configuration']['query']
            expected = dict(projectId=PROJECT,datasetId=DEST,tableId=store)
            check(len(successful)==1 and config['destinationTable']==expected
                  and config['query'].strip()==sql[name].read_text().strip(),'Unrecognized completed snapshot write')
            data = dict(job=successful[0]['job'],table=expected)
            save(receipt,data)
            return data
        if store:
            absent(f'{target}.{store}')
        return query(ROOT,name,sql[name],dry_only=dry,destination=DEST,prior=prior,extra_reads=pins,
                     write_table=store,analysis_limit=analysis_limit,cumulative_limit=BUDGET,reserve=reserve)

    objects = {}
    def store(name,size):
        run(f'store_{name}',store=name)
        obj = show(f'{target}.{name}')
        check(obj['type']=='TABLE' and obj['location']==REGION and not obj.get('expirationTime')
              and int(obj['numRows'])==size,'Materialized draft count or metadata differs')
        objects[name] = obj
        check(sum(int(o['numBytes']) for o in objects.values() if o['type']=='TABLE')/GIB*STORAGE_USD_PER_GIB<reserve,
              'Release storage exceeded its budget allocation')

    for key,(name,_) in TABLES.items():
        approved = review['draft_tables'][key]
        store(name,approved['rows'])
        source = before[approved['table'].replace(':','.',1)]
        check(schema_shape(objects[name]['schema']['fields'])==schema_shape(source['schema']['fields']),
              'Materialized draft schema differs')
        result = run(f'audit_{key}_snapshot')
        check(result==[dict(records=str(approved['rows']),bylines=str(approved['bylines']),
              xor_hash=approved['xor_hash'],sum_hash=approved['sum_hash'])],'Approved overlay fingerprint differs')
    merge,holds,states = review['merges'],review['holds'],review['byline_states']
    store('merged_profile_history',review['draft_tables']['profiles']['bylines'])
    store('merged_profiles',merge['accepted_clusters'])
    expect(run('audit_merged_catalog'),dict(profiles=merge['accepted_clusters'],bylines=review['draft_tables']['profiles']['bylines'],
           invalid=0,promoted=merge['new_established_profiles']),'Rebuilt profile membership counts')
    check(schema_shape(objects['merged_profiles']['schema']['fields'])==schema_shape(baseline['group_profiles']['schema']['fields']),
          'Rebuilt profile schema differs')

    created = {x['stage']:x for x in entries(ROOT) if x['event']=='view_created'}
    for name,body in views.items():
        ref = f'{target}.{name}'
        if name not in created:
            absent(ref)
            if 'preflight_'+name+'_evidence' in sql:
                for field in ('evidence','explanation'):
                    run('preflight_'+name+'_'+field,dry=True)
            else:
                run(name,dry=True)
            result = bq('mk','--use_legacy_sql=false','--view='+body.strip(),ref)
            check(result.returncode==0,(result.stderr or result.stdout)[-500:])
            log(ROOT,event='view_created',stage=name,query_hash=digest(sql[name]))
        else:
            check(created[name]['query_hash']==digest(sql[name]),'Published view SQL differs from receipt')
        obj = show(ref)
        from_table = baseline[name]['type']=='TABLE'
        check(obj['type']=='VIEW' and obj['location']==REGION and not obj['view']['useLegacySql']
              and obj['view']['query'].strip()==body.strip()
              and view_schema(obj['schema']['fields'],from_table)==view_schema(baseline[name]['schema']['fields'],from_table),
              f'Unexpected view definition or schema: {name}')
        objects[name] = obj

    expect(run('audit_bylines'),states,'Draft corpus states and final explanations')
    check(run('audit_published_keys')==run('audit_expected_keys'),'A byline key or target differs from the reviewed routes')
    counts = review['profile_counts']
    expect(run('audit_profiles'),dict(profiles=counts['established']+counts['provisional'],
           held=counts['held'],grouped=counts['established']-counts['held'],provisional=counts['provisional'],
           bylines=states['positions'],invalid=0),'Profile catalog parity')
    expect(run('audit_redirects'),dict(redirects=review['redirects']['projected_redirects'],circular=0),'Published redirects')
    expect(run('audit_orcid'),dict(corrections=base['orcid_corrections'],invalid=0),'Preserved raw and effective ORCIDs')
    if not established_first:
        named = run('audit_natalia_fragments')
        check(len(named)==1,'Named reviewed profile is missing from approved totals')
        details = named[0]
        check(len(details['works'])==int(details['reviewed_bylines'])
              and len(details['retired'])+1==int(details['input_profiles'])
              and any(row['previous_ref']=='F0437438C57D7DD03DF00EAEBB1D037DFF39686270E7FB6BEF46BD37C6058961'
                      for row in details['retired'])
              and all(row['rule']=='same_effective_orcid' and json.loads(row['proof_json'])['account']=='0000000290611256'
                      for row in details['retired']),'Named reviewed profile has an unexpected fragment')
        check(run('audit_natalia')==[dict(survivor='18DEAFF495A0E06027B1F23C36225E15D5AA34B7B6B1D7694C03806F7AE8ECE1',
               authorships=details['reviewed_bylines'],orcid='0000-0002-9061-1256',rule='same_effective_orcid')],
              'Named review differs from the published catalog')
    after = metadata(pins)
    check(before==after,'Source or prior release changed during publication')
    save(ROOT/'inputs-after.json',after)

    manifest = dict(base,release_id=DEST,baseline_release=base['release_id'],validated_at=now(),
                    reviewed_draft_sha256=APPROVED['review-reports.json'],released_holds=holds['proposed_clear_bylines'],
                    released_hold_profiles=holds['proposed_clear_profiles'],existing_assigned_holds=states['held'],
                    held_profiles=counts['held'],established_profiles=counts['established'],
                    established_bylines=states['grouped']+states['held'],provisional_profiles=counts['provisional'],
                    provisional_bylines=states['provisional'],profile_redirects=review['redirects']['projected_redirects'],
                    merged_profile_groups=merge['accepted_clusters'],moved_bylines=merge['moved_bylines'],
                    newly_grouped_bylines=merge['newly_grouped_bylines'],new_redirects=merge['redirects_added'],
                    baseline_hold_overlay_sha256=base['hold_overlay_sha256'],hold_overlay_sha256=review['hold_archive']['sha256'],
                    vertex_ai_calls=0)
    marker = ROOT/'release_manifest.ndjson'
    if marker.exists():
        manifest['validated_at']=read(marker)['validated_at']
        check(manifest==read(marker),'Readiness manifest changed')
    else:
        marker.write_text(json.dumps(manifest)+'\n')
    schema = [(k,'TIMESTAMP' if k=='validated_at' else 'INTEGER' if isinstance(v,int) else 'STRING') for k,v in manifest.items()]
    check_artifact(ROOT,'release_manifest',marker,schema,1,entries(ROOT),destination=DEST)
    objects['release_manifest']=show(f'{target}.release_manifest')
    save(ROOT/'output-schema.json',{name:{k:obj[k] for k in FIELDS if k in obj} for name,obj in objects.items()})
    billed = sum(x['billed_bytes'] for x in entries(ROOT) if x['event']=='query_actual')
    logical = sum(int(obj['numBytes']) for obj in objects.values() if obj['type']=='TABLE')
    storage = logical/GIB*STORAGE_USD_PER_GIB
    analysis = billed*RATE/TIB
    cumulative = prior+analysis+storage
    check(cumulative<BUDGET,'Fresh budget exceeded')
    save(ROOT/'cost-summary.json',dict(billed_bytes=billed,analysis_usd=analysis,batch_load_usd=0,logical_bytes=logical,
         monthly_storage_estimate_usd=storage,incremental_estimated_usd=analysis+storage,cumulative_estimated_usd=cumulative,
         remaining_usd=BUDGET-cumulative,limit_usd=BUDGET,rate_usd_tib=RATE,storage_usd_per_gib_month=STORAGE_USD_PER_GIB,
         vertex_ai_calls=0))
    save(ROOT/'byline-summary.json',states)
    save(ROOT/'release.json',dict(dataset=target,region=REGION,manifest=manifest))


if __name__=='__main__':
    os.umask(0o077)
    publish()
