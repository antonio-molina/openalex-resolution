"""Publish the approved hold-only overlay on the validated 2014–2026 release."""
from collections import Counter
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess

from .active_hold_review import BASELINE, ROOT as REVIEW
from .extract import GIB, PROJECT, RATE, REGION, TIB, bq, check
from .institution_extract import IMPORTER, WORK
from .publish_2026 import absent, digest, log, now, query, read, show
from .publish_orcid_update import STORAGE_USD_PER_GIB, expect, verify_dataset
from .publish_profiles import check_artifact, entries
from .publish_replay import write_sql
from .publish_seed_promotions import FIELDS, metadata, schema_shape
from .scope_reconciliation import save

ROOT = Path('reports/publish-active-holds-2014-2026-v1')
DEST = 'openalex_resolution_sept26_active_holds_2014_2026_v1'
BUDGET = 150
OVERLAY = 'hold_release_overlay'
SCHEMA = [('profile_ref','STRING'),('previous_reason_code','STRING'),('held_bylines','INTEGER'),
          ('decision','STRING'),('final_explanation','STRING'),('review_evidence_json','STRING')]
APPROVED = {
    'review-reports.json':'89b3667dfe3fa44f6ac1f142893fe4fe922bb70f1acee9ce381a8123bd811535',
    'draft-sql/authorship_assignments.sql':'4c747655c761db7c86e6c3a637698217bda6da7b91b89b177ae4f16126acabcd',
    'draft-sql/group_profiles.sql':'e52ccf1cae1c80c14f335224d1a03917d24ee9748af7367330ec12ccde9a5802',
    'release-overlay.ndjson.gz':'6e218a870f6b8742ca3b6ad9fd6c4034c37eb9c5525f2b55a0d47c4a8263bf37',
}
RELEASE_CODES = "'release_retraction_index_only','release_compatible_name_variants'"


def overlay_signature(path, approved):
    seen = set()
    count = 0
    fingerprints = [0]*4
    reasons = Counter()
    with gzip.open(path,'rt',encoding='utf-8') as stream:
        for line in stream:
            row = json.loads(line)
            ref = row['profile_ref']
            decision = row['decision']
            bylines = row['held_bylines']
            values = [str(row[name]).encode() for name,_ in SCHEMA]
            check(ref not in seen and len(ref)==64 and type(bylines) is int and bylines>0
                  and decision in {'release_compatible_name_variants','release_retraction_index_only'}
                  and row['final_explanation'].strip(), 'Unexpected release overlay row')
            seen.add(ref)
            count += bylines
            reasons[(decision,row['previous_reason_code'])] += bylines
            serialized = b''.join(str(len(v)).encode()+b':'+v for v in values)
            row_hash = sha256(serialized).hexdigest()
            for i in range(len(fingerprints)):
                fingerprints[i] ^= int(row_hash[15*i:15*(i+1)],16)
    expected = {(r['decision'],r['previous_reason']):r['bylines'] for r in approved['reasons']
                if r['decision'].startswith('release_')}
    check(dict(profiles=len(seen),bylines=count)==approved['released'] and reasons==expected,
          'Overlay approval counts do not match')
    return dict(profiles=len(seen),bylines=count,**{f'h{i+1}':x for i,x in enumerate(fingerprints)})


def definitions(base, dest, baseline, approved):
    views = {name:f'SELECT * FROM `{base}.{name}`\n' for name,item in baseline.items() if item['type']=='VIEW'}
    temporary = approved['portable_release_overlay']['table'].replace(':','.',1)
    for name in ('authorship_assignments','group_profiles'):
        body = (REVIEW/'draft-sql'/f'{name}.sql').read_text()
        check(body.count(f'`{temporary}`')==1,'Unexpected reviewed overlay reference')
        views[name] = body.replace(f'`{temporary}`',f'`{dest}.{OVERLAY}`')
    body = baseline['author_profiles']['view']['query']
    check(body.count(f'`{base}.group_profiles`')==1,'Unexpected profile catalog source')
    views['author_profiles'] = body.replace(f'`{base}.group_profiles`',f'`{dest}.group_profiles`')+'\n'
    identity = 'FARM_FINGERPRINT(TO_JSON_STRING(STRUCT(work_id,source_updated_at,author_offset,profile_ref)))'
    hashes = f'BIT_XOR({identity}) AS identity_xor, SUM(CAST({identity} AS BIGNUMERIC)) AS identity_sum'
    signature = ','.join(f"CAST(BYTE_LENGTH(CAST({name} AS STRING)) AS STRING),':',CAST({name} AS STRING)" for name,_ in SCHEMA)
    selectors = ','.join(f"BIT_XOR(CAST(CONCAT('0x',SUBSTR(sig,{15*i+1},15)) AS INT64)) AS h{i+1}" for i in range(4))
    audit = dict(
        preflight_assignment_evidence=f"SELECT evidence FROM (\n{views['authorship_assignments']})\n",
        preflight_assignment_explanation=(
            'SELECT work_id,source_updated_at,author_offset,profile_ref,profile_state,reason_code,explanation FROM (\n'
            +views['authorship_assignments']+')\n'),
        audit_overlay=f'''SELECT COUNT(*) AS profiles,SUM(held_bylines) AS bylines,{selectors}
FROM (SELECT held_bylines,TO_HEX(SHA256(CONCAT({signature}))) AS sig FROM `{dest}.{OVERLAY}`)
''',
        audit_bylines=f'''SELECT COUNT(*) AS positions,
 COUNTIF(profile_state='grouped') AS grouped,COUNTIF(profile_state='grouped_on_hold') AS grouped_on_hold,
 COUNTIF(profile_state='provisional') AS provisional,COUNTIF(reason_code IN ({RELEASE_CODES})) AS released,
 COUNTIF(profile_ref IS NULL OR NULLIF(TRIM(explanation),'') IS NULL) AS invalid
FROM `{dest}.authorship_assignments`
''',
        audit_catalog=f'''SELECT COUNT(*) AS profiles,COUNTIF(p.profile_state='grouped_on_hold') AS held_profiles,
 COUNTIF(r.profile_ref IS NOT NULL AND p.profile_state='grouped') AS released_profiles,
 SUM(IF(r.profile_ref IS NOT NULL,p.authorships,0)) AS released_bylines
FROM `{dest}.author_profiles` p LEFT JOIN `{dest}.{OVERLAY}` r USING(profile_ref)
''',
        audit_redirects=f'SELECT COUNT(*) AS redirects FROM `{dest}.profile_redirects`\n',
    )
    for label,source in (('baseline',base),('published',dest)):
        audit[f'audit_identity_{label}'] = f'SELECT COUNT(*) AS positions,{hashes} FROM `{source}.authorship_assignments`\n'
    return views,audit


def publish():
    check(not (ROOT/'release.json').exists(),'Publication is already complete')
    check(subprocess.check_output(['gcloud','config','get-value','project'],text=True).strip()==PROJECT
          and subprocess.check_output(['gcloud','auth','list','--filter=status:ACTIVE',
                                       '--format=value(account)'],text=True).strip(),'Unexpected Cloud configuration')
    check(all(digest(REVIEW/file)==value for file,value in APPROVED.items()),'Approved review artifact changed')
    approved = read(REVIEW/'review-reports.json')
    source_inputs = read(REVIEW/'inputs-after.json')
    check(approved['state']=='audited_unpublished' and approved['byline_states']['invalid']==0
          and source_inputs==read(REVIEW/'inputs-before.json'),'Reviewed draft lacks its input or output audit')
    base = read(BASELINE/'release.json')['manifest']
    check(base['state']=='validated' and base['release_id']==approved['baseline']
          and digest(IMPORTER)==base['importer_sha256'],'Importer or validated baseline changed')
    base_ref,dest,target = f"{PROJECT}.{base['release_id']}",f'{PROJECT}.{DEST}',f'{PROJECT}:{DEST}'
    archive = REVIEW/'release-overlay.ndjson.gz'
    expected_overlay = overlay_signature(archive,approved)
    baseline = read(BASELINE/'output-schema.json')
    pins = {f'{base_ref}.{name}':item for name,item in baseline.items()} | {WORK:source_inputs[WORK]}
    before = metadata(pins)
    check(all(all(before[ref][key]==value for key,value in info.items())
              for ref,info in source_inputs.items() if ref in before),'Published review input has changed')
    (ROOT/'results').mkdir(mode=0o700,parents=True,exist_ok=True)
    (ROOT/'sql').mkdir(exist_ok=True)
    (ROOT/'publication-ledger.jsonl').touch(exist_ok=True)
    if (ROOT/'inputs-before.json').exists():
        check(read(ROOT/'inputs-before.json')==before,'Baseline changed since publication started')
    else:
        save(ROOT/'inputs-before.json',before)
    save(ROOT/'overlay-fingerprint.json',expected_overlay)
    views,audit = definitions(base_ref,dest,baseline,approved)
    sql = {name:write_sql(ROOT/'sql',name,body) for name,body in (views|audit).items()}
    ledger = entries(ROOT)
    check({(x['job'],x['event'].removesuffix('_submitted')) for x in ledger if x['event'].endswith('_submitted')}==
          {(x['job'],x['event'].removesuffix('_actual')) for x in ledger if x['event'].endswith('_actual')},
          'An outstanding publication job needs reconciliation')
    if not any(x['event']=='dataset_created' and x['dataset']==target for x in ledger):
        absent(target)
        made = bq('mk','--dataset','--description=Reviewed OpenAlex 2014–2026 attribution hold removals.',target)
        check(made.returncode==0,(made.stderr or made.stdout)[-500:])
        log(ROOT,event='dataset_created',dataset=target,location=REGION)
    dataset = verify_dataset(target,destination=DEST)
    check(not dataset.get('defaultTableExpirationMs'),'Publication dataset has a table expiration default')
    check_artifact(ROOT,OVERLAY,archive,SCHEMA,expected_overlay['profiles'],entries(ROOT),destination=DEST)
    objects = {OVERLAY:show(f'{target}.{OVERLAY}')}
    prior = approved['cost']['cumulative_estimated_usd']

    def run(name,dry=False):
        receipt = ROOT/'results'/f'{name}.json'
        if receipt.exists() and not dry:
            history = entries(ROOT)
            check(any(x['event']=='query_actual' and x['stage']==name and not x['error'] for x in history)
                  and any(x['event']=='query_plan' and x['stage']==name and x['query_hash']==digest(sql[name])
                          for x in history),'Saved audit does not match the query ledger')
            return read(receipt)
        return query(ROOT,name,sql[name],dry_only=dry,destination=DEST,prior=prior,extra_reads=pins,
                     analysis_limit=18,cumulative_limit=BUDGET)

    expect(run('audit_overlay'),expected_overlay,'Approved overlay fingerprint')
    view_history = {x['stage']:x for x in entries(ROOT) if x['event']=='view_created'}
    for name,body in views.items():
        ref = f'{target}.{name}'
        if name not in view_history:
            absent(ref)
            if name=='authorship_assignments':
                run('preflight_assignment_explanation',dry=True)
                run('preflight_assignment_evidence',dry=True)
            else:
                run(name,dry=True)
            result = bq('mk','--use_legacy_sql=false','--view='+body.strip(),ref)
            check(result.returncode==0,(result.stderr or result.stdout)[-500:])
            log(ROOT,event='view_created',stage=name,query_hash=digest(sql[name]))
        else:
            check(view_history[name]['query_hash']==digest(sql[name]),'Published view SQL differs from its receipt')
        obj = show(ref)
        check(obj['type']=='VIEW' and obj['location']==REGION and not obj['view']['useLegacySql']
              and obj['view']['query'].strip()==body.strip()
              and schema_shape(obj['schema']['fields'])==schema_shape(baseline[name]['schema']['fields']),
              f'Unexpected view definition or schema: {name}')
        objects[name] = obj

    expect(run('audit_bylines'),approved['byline_states'],'Reviewed byline states and final explanations')
    check(run('audit_identity_baseline')==run('audit_identity_published'),'Work version, byline offset or profile reference changed')
    expect(run('audit_catalog'),dict(profiles=base['established_profiles']+base['provisional_profiles'],
           held_profiles=approved['retained']['profiles'],released_profiles=approved['released']['profiles'],
           released_bylines=approved['released']['bylines']),'Published profile holds and catalog')
    expect(run('audit_redirects'),dict(redirects=base['profile_redirects']),'Published redirect count')
    after = metadata(pins)
    check(before==after,'Source or prior release changed during publication')
    save(ROOT/'inputs-after.json',after)

    manifest = dict(base,release_id=DEST,baseline_release=base['release_id'],validated_at=now(),
                    reviewed_draft_sha256=APPROVED['review-reports.json'],
                    released_holds=approved['released']['bylines'],released_hold_profiles=approved['released']['profiles'],
                    existing_assigned_holds=approved['retained']['bylines'],held_profiles=approved['retained']['profiles'],
                    hold_overlay_sha256=APPROVED['release-overlay.ndjson.gz'],vertex_ai_calls=0)
    marker = ROOT/'release_manifest.ndjson'
    if marker.exists():
        manifest['validated_at']=read(marker)['validated_at']
        check(manifest==read(marker),'Readiness manifest changed')
    else:
        marker.write_text(json.dumps(manifest)+'\n')
    manifest_schema = [(k,'TIMESTAMP' if k=='validated_at' else 'INTEGER' if isinstance(v,int) else 'STRING')
                       for k,v in manifest.items()]
    check_artifact(ROOT,'release_manifest',marker,manifest_schema,1,entries(ROOT),destination=DEST)
    objects['release_manifest']=show(f'{target}.release_manifest')
    save(ROOT/'output-schema.json',{name:{k:obj[k] for k in FIELDS if k in obj} for name,obj in objects.items()})
    billed = sum(x['billed_bytes'] for x in entries(ROOT) if x['event']=='query_actual')
    logical = sum(int(obj['numBytes']) for obj in objects.values() if obj['type']=='TABLE')
    storage = logical/GIB*STORAGE_USD_PER_GIB
    analysis = billed*RATE/TIB
    cumulative = prior+analysis+storage
    check(cumulative<BUDGET,'Fresh budget exceeded')
    cost = dict(billed_bytes=billed,analysis_usd=analysis,batch_load_usd=0,logical_bytes=logical,
                monthly_storage_estimate_usd=storage,incremental_estimated_usd=analysis+storage,
                cumulative_estimated_usd=cumulative,remaining_usd=BUDGET-cumulative,limit_usd=BUDGET,
                rate_usd_tib=RATE,storage_usd_per_gib_month=STORAGE_USD_PER_GIB,vertex_ai_calls=0)
    save(ROOT/'cost-summary.json',cost)
    save(ROOT/'byline-summary.json',approved['byline_states'])
    save(ROOT/'release.json',dict(dataset=target,region=REGION,manifest=manifest))


if __name__=='__main__':
    os.umask(0o077)
    publish()
