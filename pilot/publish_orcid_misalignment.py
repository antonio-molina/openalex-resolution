"""Publish approved public-evidence ORCID corrections and hold removals."""
from collections import Counter
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess

from .evidence import orcid
from .extract import GIB, PROJECT, RATE, REGION, TIB, bq, check
from .institution_extract import IMPORTER, WORK
from .publish_2026 import absent, digest, log, now, parse, query, read, show
from .publish_orcid_update import STORAGE_USD_PER_GIB, expect, verify_dataset
from .publish_profiles import check_artifact, entries
from .publish_replay import write_sql
from .publish_seed_promotions import FIELDS, metadata, schema_shape
from .scope_reconciliation import save

REVIEW = Path('reports/orcid-misalignment-01')
BASELINE = Path('reports/publish-active-holds-2014-2026-v1')
ROOT = Path('reports/publish-orcid-misalignment-2014-2026-v1')
SQL = Path(__file__).with_name('publish_orcid_misalignment_sql')
DEST = 'openalex_resolution_sept26_orcid_misalignment_2014_2026_v1'
BUDGET = 150
SUMMARY_HASH = 'f4134189da37429590540c9bc8502ecd5b7277eb69b6da5a44e8fe209fea33fb'
ORCID_INPUT = 'approved_orcid_corrections'
CORRECTIONS = 'orcid_corrections'
RELEASES = 'orcid_hold_releases'
CORRECT_SCHEMA = [(name,'INTEGER' if name in {'author_offset','owner_offset'} else 'STRING') for name in (
    'work_id','source_version','author_offset','owner_offset','wrong_raw_name','owner_raw_name','reported_orcid',
    'owner_profile_ref','profile_ref','profile_state','previous_reason_code','final_explanation','proof_json')]
RELEASE_SCHEMA = [('profile_ref','STRING'),('held_bylines','INTEGER'),('previous_reason_code','STRING'),
                  ('new_reason_code','STRING'),('final_explanation','STRING'),('proof_json','STRING')]


def compact(obj):
    return json.dumps(obj,ensure_ascii=False,separators=(',',':'),sort_keys=True)


def payload(archive,table,schema,approved):
    check(digest(REVIEW/archive)==approved['fingerprints'][archive],'Approved archive changed')
    path = ROOT/f'{table}.ndjson'
    temp = path.with_suffix('.partial.ndjson')
    keys = set()
    states = Counter()
    bylines = 0
    fingerprints = [0]*4
    with gzip.open(REVIEW/archive,'rt',encoding='utf-8') as raw,temp.open('w',encoding='utf-8') as out:
        for line in raw:
            record = json.loads(line)
            if table==ORCID_INPUT:
                before = record['published_assignment']
                key = (record['work_id'],record['source_updated_at'],record['author_offset'])
                check(key==(before['work_id'],before['ts'],int(before['author_offset']))
                      and before['profile_ref']!=record['owner_profile_ref']
                      and record['effective_orcid'] is None and not record['member_of_owner_profile']
                      and record['profile_disposition']=='preserve_current_profile_reference'
                      and record['owner_offset']!=record['author_offset'] and orcid(record['reported_orcid']),
                      'Approved correction altered a profile reference or byline')
                row = {name:record[name] for name,_ in schema if name in record}
                row.update(source_version=record['source_updated_at'],profile_ref=before['profile_ref'],
                           profile_state=before['profile_state'],previous_reason_code=before['reason_code'],
                           final_explanation=record['explanation'],proof_json=compact({
                               'rule_version':approved['rule_version'],'article':record['metadata'],
                               'doi':record['doi'],'sources':record['sources']}))
                states[before['profile_state']] += 1
                bylines += 1
            else:
                key = record['profile_ref']
                check(record['held_bylines']>0 and record['verified_positions']>0 and not record['residual']
                      and record['previous_reason_code'] in {'hold_grouped_attribution','hold_pending_indexed_doi_review'}
                      and record['new_reason_code']=='release_verified_coauthor_orcid_misalignment',
                      'Unapproved hold removal')
                row = {name:record[name] for name,_ in schema if name in record}
                row.update(final_explanation=record['explanation'],proof_json=compact({
                           'rule_version':approved['rule_version'],'owner_account':record['account'],
                           'owner_record':record['owner'],'verified_positions':record['verified_positions'],
                           'evaluated_safeguards':record['blockers']}))
                bylines += record['held_bylines']
            check(key not in keys and row['final_explanation'].strip(),'Duplicate key or empty final explanation')
            keys.add(key)
            fields = [str(row[name]).encode() for name,_ in schema]
            row_hash = sha256(b''.join(str(len(v)).encode()+b':'+v for v in fields)).hexdigest()
            for i in range(len(fingerprints)):
                fingerprints[i] ^= int(row_hash[15*i:15*(i+1)],16)
            out.write(compact(row)+'\n')
    if table==ORCID_INPUT:
        check(len(keys)==bylines==approved['confirmed_wrong_orcid_positions']
              and dict(states)==approved['corrected_positions_by_current_state'],'Correction counts changed')
    else:
        check(len(keys)==approved['proposed_hold_removal_profiles']
              and bylines==approved['proposed_hold_removal_bylines'],'Hold removal counts changed')
    if path.exists():
        check(digest(path)==digest(temp),'Prepared payload changed between attempts')
        temp.unlink()
    else:
        temp.replace(path)
    expected = dict(records=len(keys),bylines=bylines,**{f'h{i+1}':x for i,x in enumerate(fingerprints)})
    save(ROOT/f'{table}-fingerprint.json',expected)
    return path,expected


def definitions(base,dest,baseline):
    substitute = lambda sql:sql.replace('__BASE__',base).replace('__DEST__',dest).replace('__RAW__',WORK)
    views = {name:f'SELECT * FROM `{base}.{name}`\n' for name,item in baseline.items() if item['type']=='VIEW'}
    projection = (SQL/'assignment_projection.sql').read_text()
    for name in ('authorship_assignments','provisional_authorships','standalone_authorships'):
        views[name] = substitute(projection.replace('__ASSIGNMENTS__',name))
    views['group_profiles'] = substitute((SQL/'group_profiles.sql').read_text())
    catalog = baseline['author_profiles']['view']['query']
    check(catalog.count(f'`{base}.group_profiles`')==1,'Unexpected group catalog link')
    views['author_profiles'] = catalog.replace(f'`{base}.group_profiles`',f'`{dest}.group_profiles`')+'\n'
    audit = {p.stem:substitute(p.read_text()) for p in SQL.glob('audit_*.sql')}
    audit['store_orcid_corrections'] = substitute((SQL/'orcid_corrections.sql').read_text())
    for name,schema in ((ORCID_INPUT,CORRECT_SCHEMA),(RELEASES,RELEASE_SCHEMA)):
        signature = ','.join(f"CAST(BYTE_LENGTH(CAST({k} AS STRING)) AS STRING),':',CAST({k} AS STRING)" for k,_ in schema)
        selectors = ','.join(f"BIT_XOR(CAST(CONCAT('0x',SUBSTR(sig,{15*i+1},15)) AS INT64)) AS h{i+1}" for i in range(4))
        bylines = 'held_bylines' if name==RELEASES else '1'
        audit[f'audit_{name}_payload'] = f'''SELECT COUNT(*) AS records,SUM(n) AS bylines,{selectors}
FROM (SELECT {bylines} AS n,TO_HEX(SHA256(CONCAT({signature}))) AS sig FROM `{dest}.{name}`)
'''
    for name in ('authorship_assignments','provisional_authorships','standalone_authorships'):
        for field in ('evidence','explanation'):
            audit[f'preflight_{name}_{field}'] = f'SELECT {field} FROM (\n{views[name]})\n'
    identity = 'FARM_FINGERPRINT(TO_JSON_STRING(STRUCT(work_id,source_updated_at,author_offset,profile_ref)))'
    audit['audit_identity'] = f'''SELECT COUNT(*) AS positions,BIT_XOR({identity}) AS identity_xor,
 SUM(CAST({identity} AS BIGNUMERIC)) AS identity_sum FROM `{dest}.authorship_assignments`
'''
    audit['audit_redirects'] = f'SELECT COUNT(*) AS redirects FROM `{dest}.profile_redirects`\n'
    return views,audit


def expand_references(views,audit,pins,dest):
    # BigQuery's nested view limit applies to both the published views and audit CTEs.
    registry = {}
    for path in ROOT.parent.glob('**/output-schema.json'):
        for obj in read(path).values():
            ref = obj.get('tableReference',{})
            if all(key in ref for key in ('projectId','datasetId','tableId')):
                registry['.'.join(ref[key] for key in ('projectId','datasetId','tableId'))] = obj
    registry.update(pins)
    refs = re.compile(r'(?i)\b(FROM|JOIN)\s+`([^`]+)`')
    passthrough = re.compile(r'SELECT\s+\*\s+FROM\s+`([^`]+)`',re.I)

    def expand(body,depth):
        def relation(match):
            keyword,ref = match.groups()
            original = ref
            while True:
                obj = registry.get(ref,{})
                definition = obj.get('view',{}).get('query','').strip()
                if definition:
                    pins[ref] = obj
                alias = passthrough.fullmatch(definition)
                if not alias:
                    break
                ref = alias[1]
            if depth and definition:
                return f'{keyword} (\n{expand(definition,depth-1)}\n)'
            if ref!=original:
                return f'{keyword} `{ref}`'
            return match[0]
        return refs.sub(relation,body)

    views = {name:expand(body,3) for name,body in views.items()}
    kept = {'store_orcid_corrections','audit_corrections',f'audit_{ORCID_INPUT}_payload',f'audit_{RELEASES}_payload'}
    audit = {name:body if name in kept else expand(body,3) for name,body in audit.items()}
    for body in (*views.values(),*audit.values()):
        for _,ref in refs.findall(body):
            if not ref.startswith(dest+'.') and ref not in pins:
                check(ref in registry,f'Unpinned baseline view dependency: {ref}')
                pins[ref] = registry[ref]
    return views,audit


def publish():
    check(not (ROOT/'release.json').exists(),'Publication is already complete')
    check(subprocess.check_output(['gcloud','config','get-value','project'],text=True).strip()==PROJECT
          and subprocess.check_output(['gcloud','auth','list','--filter=status:ACTIVE',
                                       '--format=value(account)'],text=True).strip(),'Unexpected Cloud configuration')
    check(digest(REVIEW/'summary.json')==SUMMARY_HASH,'Approved review summary changed')
    approved = read(REVIEW/'summary.json')
    check(not approved['published'] and approved['confirmed_wrong_orcid_positions']==14039
          and approved['proposed_hold_removal_bylines']==44075 and approved['proposed_hold_removal_profiles']==7632,
          'Wrong review approval counts')
    base = read(BASELINE/'release.json')['manifest']
    check(base['state']=='validated' and base['held_profiles']==approved['active_held_profiles']
          and digest(IMPORTER)==base['importer_sha256'],'Importer or validated baseline changed')
    base_ref,dest,target = f"{PROJECT}.{base['release_id']}",f'{PROJECT}.{DEST}',f'{PROJECT}:{DEST}'
    baseline = read(BASELINE/'output-schema.json')
    pins = read(BASELINE/'inputs-after.json') | {f'{base_ref}.{name}':item for name,item in baseline.items()}
    views,audit = definitions(base_ref,dest,baseline)
    views,audit = expand_references(views,audit,pins,dest)
    before = metadata(pins)
    (ROOT/'results').mkdir(mode=0o700,parents=True,exist_ok=True)
    (ROOT/'sql').mkdir(exist_ok=True)
    (ROOT/'publication-ledger.jsonl').touch(exist_ok=True)
    if (ROOT/'inputs-before.initial.json').exists():
        check(all(before.get(k)==v for k,v in read(ROOT/'inputs-before.initial.json').items()),
              'Original baseline metadata changed during publication')
    save(ROOT/'inputs-before.json',before)
    sql = {name:write_sql(ROOT/'sql',name,body) for name,body in (views|audit).items()}
    ledger = entries(ROOT)
    check({(x['job'],x['event'].removesuffix('_submitted')) for x in ledger if x['event'].endswith('_submitted')}==
          {(x['job'],x['event'].removesuffix('_actual')) for x in ledger if x['event'].endswith('_actual')},
          'An outstanding publication job needs reconciliation')
    payloads = {name:(schema,*payload(archive,name,schema,approved)) for name,schema,archive in (
        (ORCID_INPUT,CORRECT_SCHEMA,'orcid-evidence-corrections.ndjson.gz'),
        (RELEASES,RELEASE_SCHEMA,'proposed-hold-removals.ndjson.gz'))}
    if not any(x['event']=='dataset_created' and x['dataset']==target for x in ledger):
        absent(target)
        made = bq('mk','--dataset','--description=Reviewed OpenAlex 2014–2026 author-position ORCID corrections and hold removals.',target)
        check(made.returncode==0,(made.stderr or made.stdout)[-500:])
        log(ROOT,event='dataset_created',dataset=target,location=REGION)
    dataset = verify_dataset(target,destination=DEST)
    check(not dataset.get('defaultTableExpirationMs'),'Publication dataset has a table expiration default')
    prior = approved['costs']['cumulative_estimate_usd']

    def run(name,dry=False,store=None):
        receipt = ROOT/'results'/f'{name}.json'
        history = entries(ROOT)
        successful = [x for x in history if x['event']=='query_actual' and x['stage']==name and not x['error']]
        if receipt.exists() and not dry:
            check(len(successful)==1 and any(x['event']=='query_plan' and x['stage']==name and x['query_hash']==digest(sql[name])
                                            for x in history),'Saved audit does not match the query ledger')
            return read(receipt)
        if store and successful:
            expected = dict(projectId=PROJECT,datasetId=DEST,tableId=store)
            info = parse(bq('show','-j',successful[0]['job']))
            config = info['configuration']['query']
            check(len(successful)==1 and config['destinationTable']==expected
                  and config['query'].strip()==sql[name].read_text().strip(),'Unrecognized completed correction write')
            data = dict(job=successful[0]['job'],table=expected)
            save(receipt,data)
            return data
        if store:
            absent(f'{target}.{store}')
        return query(ROOT,name,sql[name],dry_only=dry,destination=DEST,prior=prior,extra_reads=pins,
                     write_table=store,analysis_limit=18,cumulative_limit=BUDGET)

    objects = {}
    for name,(schema,path,expected) in payloads.items():
        check_artifact(ROOT,name,path,schema,expected['records'],entries(ROOT),destination=DEST)
        objects[name] = show(f'{target}.{name}')
        expect(run(f'audit_{name}_payload'),expected,'Approved payload fingerprint')
    run('store_orcid_corrections',store=CORRECTIONS)
    corrected = approved['confirmed_wrong_orcid_positions']
    objects[CORRECTIONS] = show(f'{target}.{CORRECTIONS}')
    check(objects[CORRECTIONS]['type']=='TABLE' and objects[CORRECTIONS]['location']==REGION
          and not objects[CORRECTIONS].get('expirationTime') and int(objects[CORRECTIONS]['numRows'])==corrected,
          'Exact source ORCIDs did not match the approved corrections')
    expect(run('audit_corrections'),dict(positions=corrected,unique_positions=corrected,bad_orcid=0,mismatches=0,
           **approved['corrected_positions_by_current_state']),'Exact corrected positions and source ORCIDs')
    released = approved['proposed_hold_removal_bylines']
    released_profiles = approved['proposed_hold_removal_profiles']
    expect(run('audit_holds'),dict(profiles=released_profiles,bylines=released,mismatches=0,explicit_case_profiles=0),
           'Hold removal eligibility')
    expect(run('audit_explicit_cases'),dict(explicit_case_positions=0),'Explicit held case positions')

    view_history = {x['stage']:x for x in entries(ROOT) if x['event']=='view_created'}
    for name,body in views.items():
        ref = f'{target}.{name}'
        if name not in view_history:
            absent(ref)
            if 'preflight_'+name+'_evidence' in sql:
                run('preflight_'+name+'_evidence',dry=True)
                run('preflight_'+name+'_explanation',dry=True)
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

    held_bylines = base['existing_assigned_holds']-released
    held_profiles = base['held_profiles']-released_profiles
    bylines = dict(positions=base['authorships'],grouped=base['established_bylines']-held_bylines,
                   grouped_on_hold=held_bylines,provisional=base['provisional_bylines'],
                   released=released,corrected=corrected,invalid=0)
    expect(run('audit_bylines'),bylines,'Final byline states and explanations')
    check(run('audit_identity')==read(BASELINE/'results/audit_identity_published.json'),
          'Work version, byline offset or profile reference changed')
    expect(run('audit_catalog'),dict(profiles=base['established_profiles']+base['provisional_profiles'],
           held_profiles=held_profiles,released_profiles=released_profiles,released_bylines=released),
           'Published profile holds and catalog')
    expect(run('audit_redirects'),dict(redirects=base['profile_redirects']),'Published redirect count')
    after = metadata(pins)
    check(before==after,'Source or prior release changed during publication')
    save(ROOT/'inputs-after.json',after)

    manifest = dict(base,release_id=DEST,baseline_release=base['release_id'],validated_at=now(),
                    reviewed_draft_sha256=SUMMARY_HASH,released_holds=released,released_hold_profiles=released_profiles,
                    existing_assigned_holds=held_bylines,held_profiles=held_profiles,orcid_corrections=corrected,
                    hold_overlay_sha256=approved['fingerprints']['proposed-hold-removals.ndjson.gz'],
                    orcid_overlay_sha256=approved['fingerprints']['orcid-evidence-corrections.ndjson.gz'],
                    vertex_ai_calls=0)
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
    save(ROOT/'byline-summary.json',bylines)
    save(ROOT/'release.json',dict(dataset=target,region=REGION,manifest=manifest))


if __name__=='__main__':
    os.umask(0o077)
    publish()
