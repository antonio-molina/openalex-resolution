"""Publish the exact reviewed cross-ID attachment overlay into a separate release."""
import argparse
import json
import os
from pathlib import Path
import subprocess

from .cross_id_scale import ROOT as REVIEW, inputs as reviewed_inputs
from .cross_id_history_extract import BASE
from .extract import GIB, PROJECT, RATE, REGION, TIB, bq, check
from .full_export import temporary_table
from .institution_extract import IMPORTER, WORK
from .publish_2026 import absent, digest, log, now, parse, query, read, show
from .publish_orcid_misalignment import expand_references
from .publish_orcid_update import STORAGE_USD_PER_GIB, expect, verify_dataset
from .publish_post_correction import view_schema
from .publish_profiles import check_artifact, entries
from .publish_replay import write_sql
from .publish_seed_promotions import FIELDS, metadata
from .scope_reconciliation import save

ROOT = Path('reports/publish-cross-id-2014-2026-v1')
SQL = Path(__file__).with_name('publish_cross_id_sql')
DEST = 'openalex_resolution_sept26_cross_id_2014_2026_v1'
APPROVED = {
    'summary.json': '4bd2c3a8dc25e517c6196cc9db7366e8aba50e8636a8ea126f0ae27fd3eb7899',
    'review-reports.json': 'f18d94d954ce6db6d84bac4b15648dfb786b649aaaa2720c392c4d46f47bdcf6',
    'archive-receipt.json': '6e75ca4a9e71fd4aac65d817216a235d5b89f777c3438e17899b68792022ef1e',
}
ATTACHMENTS = 9_118_718
LIMIT = 150
ANALYSIS = 19.5
STORAGE_RESERVE = 4.25
VIEWS_AFTER_STATS = ('group_profiles', 'provisional_index', 'provisional_profiles', 'profile_dispositions',
                     'authorship_assignments', 'provisional_authorships', 'unresolved_reasons',
                     'standalone_authorships', 'provisional_names', 'author_profiles')
EVIDENCE_VIEWS = {'authorship_assignments', 'provisional_authorships', 'standalone_authorships'}


def definitions(base, dest, baseline, pins, refs):
    views = {name: f'SELECT * FROM `{base}.{name}`' for name in baseline
             if name not in {*VIEWS_AFTER_STATS, 'release_manifest'}}
    catalog = baseline['author_profiles']['view']['query']
    for name in ('group_profiles', 'provisional_profiles'):
        prior = f'`{base}.{name}`'
        check(catalog.count(prior) == 1, 'Unexpected prior catalog label')
        catalog = catalog.replace(prior, f'`{dest}.{name}`')
    views['author_profiles'] = catalog
    queries = {}
    for path in sorted(SQL.glob('*.sql')):
        (queries if path.stem.startswith(('store_', 'audit_')) else views)[path.stem] = path.read_text()

    def fill(items):
        values = refs | dict(base=base, dest=dest)
        for name, sql in items.items():
            for key, ref in values.items():
                sql = sql.replace(f'__{key.upper()}__', ref)
            items[name] = sql.strip() + '\n'

    fill(views)
    fill(queries)
    views, queries = expand_references(views, queries, pins, dest)
    for name in EVIDENCE_VIEWS:
        for field in ('evidence', 'explanation'):
            queries[f'preflight_{name}_{field}'] = f'SELECT {field} FROM (\n{views[name]}\n)\n'
    order = [k for k in views if k not in VIEWS_AFTER_STATS] + list(VIEWS_AFTER_STATS)
    return {name: views[name] for name in order}, queries


def approved_inputs():
    for path, sha in APPROVED.items():
        check(digest(REVIEW / path) == sha, f'Reviewed artifact changed: {path}')
    draft = read(REVIEW / 'summary.json')
    archive = read(REVIEW / 'archive-receipt.json')
    check(draft['published'] is False and draft['after_draft']['accepted'] == ATTACHMENTS
          and archive['rows'] == ATTACHMENTS and draft['archive'] == archive
          and archive['sha256'] == digest(REVIEW / archive['path']), 'Reviewed draft or archive differs')
    check(not any(draft['integrity'][k] for k in ('protected_moves', 'invalid_recipient', 'retired_recipients', 'invalid_proof'))
          and draft['witnesses']['invalid'] == 0
          and read(REVIEW/'inputs-before.json') == read(REVIEW/'inputs-after.json'), 'Draft safety audit failed')
    release, refs, pins = reviewed_inputs()
    base = f"{PROJECT}.{release['release_id']}"
    baseline = read(BASE/'output-schema.json')
    check(release['state'] == 'validated' and release['release_id'] == draft['release']
          and release['importer_sha256'] == digest(IMPORTER), 'Published baseline or importer differs')
    pins.update({f"{base}.{table}": obj for table,obj in baseline.items()})
    check(WORK in pins, 'Raw source pin is absent')
    stage = '83final_transport_temp'
    job = read(REVIEW/'results'/f'{stage}.json')['job']
    transport = temporary_table(job).replace(':','.',1)
    check(job == archive['job'], 'Cloud transport job differs from the archived draft')
    stored = read(REVIEW/'temporary-storage.json')['tables'][stage]
    check(int(stored['numRows']) == ATTACHMENTS, 'Pinned transport row count differs')
    pins[transport] = stored
    refs['transport'] = transport
    return draft,archive,release,base,baseline,refs,pins


def publish(delta_only=False):
    if (ROOT / 'release.json').exists():
        check(read(ROOT / 'release.json')['manifest']['state'] == 'validated', 'Unrecognized release marker')
        return
    check(subprocess.check_output(['gcloud','config','get-value','project'],text=True).strip() == PROJECT
          and subprocess.check_output(['gcloud','auth','list','--filter=status:ACTIVE',
                                       '--format=value(account)'],text=True).strip(), 'Unexpected Cloud configuration')
    draft, archive, release, base, baseline, refs, pins = approved_inputs()
    dest, target = f'{PROJECT}.{DEST}', f'{PROJECT}:{DEST}'
    prior = draft['cost']['cumulative_estimated_usd']
    check(prior+ANALYSIS+STORAGE_RESERVE <= LIMIT, 'Publication budget envelope is insufficient')
    views,queries = definitions(base,dest,baseline,pins,refs)
    before = metadata(pins)
    (ROOT / 'results').mkdir(mode=0o700,parents=True,exist_ok=True)
    (ROOT / 'sql').mkdir(exist_ok=True)
    (ROOT / 'publication-ledger.jsonl').touch(exist_ok=True)
    save(ROOT/'inputs-before.json',before)
    save(ROOT/'budget-plan.json',dict(prior_estimated_usd=prior, limit_usd=LIMIT,
         maximum_analysis_usd=ANALYSIS, maximum_first_month_storage_usd=STORAGE_RESERVE))
    sql = {name:write_sql(ROOT/'sql',name,text) for name,text in (views|queries).items()}
    ledger = entries(ROOT)
    check({x['job'] for x in ledger if x['event'].endswith('_submitted')} ==
          {x['job'] for x in ledger if x['event'].endswith('_actual')}, 'A publication job needs reconciliation')

    def run(name, *, dry=False, store=None):
        receipt = ROOT/'results'/f'{name}.json'
        history = entries(ROOT)
        success = [x for x in history if x['event']=='query_actual' and x['stage']==name and not x['error']]
        if receipt.exists() and not dry:
            check(len(success)==1 and any(x['event']=='query_plan' and x['stage']==name and
                                         x['query_hash']==digest(sql[name]) for x in history),'Saved job differs from ledger')
            return read(receipt)
        if store and success:
            config = parse(bq('show','-j',success[0]['job']))['configuration']['query']
            expected = dict(projectId=PROJECT,datasetId=DEST,tableId=store)
            check(len(success)==1 and config['destinationTable']==expected and
                  config['query'].strip()==sql[name].read_text().strip(),'Unrecognized completed snapshot write')
            data = dict(job=success[0]['job'],table=expected)
            save(receipt,data)
            return data
        if store:
            absent(f'{target}.{store}')
        return query(ROOT,name,sql[name],dry_only=dry,destination=DEST,prior=prior,extra_reads=pins,
                     write_table=store,analysis_limit=ANALYSIS,cumulative_limit=LIMIT,reserve=STORAGE_RESERVE)

    if not any(x['event']=='dataset_created' and x['dataset']==target for x in ledger):
        run('store_attachment_delta',dry=True)
        absent(target)
        command = bq('mk','--dataset',
                     '--description=Reviewed 2014–2026 cross-ID authorship attachments. Read release_manifest for validation state.',
                     target)
        check(command.returncode==0,(command.stderr or command.stdout)[-500:])
        log(ROOT,event='dataset_created',dataset=target,location=REGION)
    dataset = verify_dataset(target,destination=DEST)
    check(not dataset.get('defaultTableExpirationMs'),'Publication dataset has an expiration default')

    objects = {}
    def store(name):
        run('store_'+name,store=name)
        obj = show(f'{target}.{name}')
        check(obj['type']=='TABLE' and obj['location']==REGION and not obj.get('expirationTime'),
              'Snapshot table has unexpected type or storage')
        objects[name] = obj
        check(sum(int(o['numBytes']) for o in objects.values())/GIB*STORAGE_USD_PER_GIB<STORAGE_RESERVE,
              'Publication storage budget exceeded')
        return obj

    check(int(store('attachment_delta')['numRows'])==ATTACHMENTS, 'Copied attachment count differs')
    expect(run('audit_delta'), dict(positions=ATTACHMENTS,unique_positions=ATTACHMENTS,invalid=0,
           transport_bytes=archive['transport_bytes'],fingerprint=archive['fingerprint']), 'Approved attachment payload')
    if delta_only:
        return
    store('affected_membership')
    store('affected_profile_stats')
    membership = run('audit_membership')
    expect(membership,dict(positions=ATTACHMENTS,moved=ATTACHMENTS,invalid=0,invalid_profiles=0),'Affected membership')
    depleted = int(membership[0]['depleted'])

    created = {x['stage']:x for x in entries(ROOT) if x['event']=='view_created'}
    for name,text in views.items():
        ref = f'{target}.{name}'
        if name not in created:
            absent(ref)
            if name in EVIDENCE_VIEWS:
                for field in ('evidence','explanation'):
                    run(f'preflight_{name}_{field}',dry=True)
            else:
                run(name,dry=True)
            outcome = bq('mk','--use_legacy_sql=false','--view='+text.strip(),ref)
            check(outcome.returncode==0,(outcome.stderr or outcome.stdout)[-500:])
            log(ROOT,event='view_created',stage=name,query_hash=digest(sql[name]))
        else:
            check(created[name]['query_hash']==digest(sql[name]),'Published view SQL differs from receipt')
        obj = show(ref)
        check(obj['type']=='VIEW' and obj['location']==REGION and obj['view']['query'].strip()==text.strip(),
              f'Published view differs: {name}')
        if name in baseline:
            table = baseline[name]['type']=='TABLE'
            check(view_schema(obj['schema']['fields'],table)==view_schema(baseline[name]['schema']['fields'],table),
                  f'Published view schema differs: {name}')
        objects[name] = obj

    final = draft['after_draft']
    counts = dict(positions=final['total'],grouped=final['established']-final['held'],
                  provisional=final['provisional'],held=final['held'])
    actual = run('audit_published_positions')
    expect(actual,counts,'Published assignments')
    check(actual==run('audit_expected_positions'),'Published positions differ from the reviewed assignment overlay')
    expect(run('audit_explanations'),dict(moved=ATTACHMENTS,empty_explanations=0),'Final explanations')
    expect(run('audit_final_evidence'),dict(moved=ATTACHMENTS,invalid=0),'Final evidence')
    expect(run('audit_catalog'),dict(profiles=release['established_profiles']+release['provisional_profiles']-depleted,
        positions=final['total'],grouped_profiles=release['established_profiles']-release['held_profiles'],
        held_profiles=release['held_profiles'],provisional_profiles=release['provisional_profiles']-depleted,
        provisional_bylines=final['provisional'],held_bylines=final['held'],invalid=0),'Profile catalog')
    redirects = run('audit_redirects')
    expect(redirects,dict(redirects=release['profile_redirects'],invalid=0),'Preserved redirect registry')
    expect(run('audit_orcid'),dict(corrections=release['orcid_corrections']),'Preserved ORCID corrections')
    after = metadata(pins)
    check(before==after,'Source or prior release changed during publication')
    save(ROOT/'inputs-after.json',after)

    manifest = dict(release,release_id=DEST,baseline_release=release['release_id'],validated_at=now(),
        reviewed_draft_sha256=APPROVED['summary.json'],route_archive_sha256=archive['sha256'],
        established_bylines=final['established'],provisional_profiles=release['provisional_profiles']-depleted,
        provisional_bylines=final['provisional'],pending_missing_orcid_bylines=final['pending_missing'],
        depleted_provisional_profiles=depleted,retired_provisional_profiles=0,promoted_profiles=0,promoted_bylines=0,
        merged_profile_groups=0,moved_bylines=ATTACHMENTS,newly_grouped_bylines=ATTACHMENTS,new_redirects=0,
        released_holds=0,released_hold_profiles=0,baseline_hold_overlay_sha256=release['hold_overlay_sha256'],
        vertex_ai_calls=0)
    marker = ROOT/'release_manifest.ndjson'
    if marker.exists():
        manifest['validated_at'] = read(marker)['validated_at']
        check(manifest==read(marker),'Readiness manifest changed')
    else:
        marker.write_text(json.dumps(manifest)+'\n')
    schema = [(k,'TIMESTAMP' if k=='validated_at' else 'INTEGER' if isinstance(v,int) else 'STRING') for k,v in manifest.items()]
    check_artifact(ROOT,'release_manifest',marker,schema,1,entries(ROOT),destination=DEST)
    objects['release_manifest'] = show(f'{target}.release_manifest')
    save(ROOT/'output-schema.json',{name:{k:obj[k] for k in FIELDS if k in obj} for name,obj in objects.items()})
    billed = sum(x['billed_bytes'] for x in entries(ROOT) if x['event']=='query_actual')
    logical = sum(int(obj['numBytes']) for obj in objects.values() if obj['type']=='TABLE')
    storage = logical/GIB*STORAGE_USD_PER_GIB
    analysis = billed*RATE/TIB
    cumulative = prior+analysis+storage
    check(cumulative<=LIMIT,'Publication budget exceeded')
    save(ROOT/'cost-summary.json',dict(billed_bytes=billed,analysis_usd=analysis,batch_load_usd=0,logical_bytes=logical,
         monthly_storage_estimate_usd=storage,incremental_estimated_usd=analysis+storage,cumulative_estimated_usd=cumulative,
         remaining_usd=LIMIT-cumulative,limit_usd=LIMIT,rate_usd_tib=RATE,
         storage_usd_per_gib_month=STORAGE_USD_PER_GIB,vertex_ai_calls=0))
    save(ROOT/'byline-summary.json',counts|dict(moved=ATTACHMENTS,pending_missing_orcid=final['pending_missing'],
         depleted_provisional_profiles=depleted,redirects_to_depleted_profiles=int(redirects[0]['redirect_targets_with_disposition'])))
    save(ROOT/'release.json',dict(dataset=target,region=REGION,manifest=manifest))


if __name__=='__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--delta-only',action='store_true')
    publish(parser.parse_args().delta_only)
