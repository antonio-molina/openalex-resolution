"""Test OpenAlex candidate retrieval with raw name and affiliation corroboration."""
import argparse
import csv
import os
from pathlib import Path
import re
import subprocess

from .extract import HEADER, PROJECT, REGION, check, run
from .full_export import temporary_table
from .institution_extract import IMPORTER, importer_where
from .missing_orcid_scale import ROOT as REVIEW
from .publish_2026 import digest, read, show
from .publish_missing_orcid import DEST, ROOT as RELEASE, release_inputs
from .publish_replay import write_sql
from .rules_only_scale import SQL as CORE
from .scope_reconciliation import save

ROOT = Path('reports/seed-affiliation-second-pass-01')
SQL = Path(__file__).with_name('seed_affiliation_sql')
TEMP = {'work_scope':'11work_scope_temp','raw_core':'13raw_core_temp','rule_positions':'15positions_temp'}
EVIDENCE_STAGES = ('22aff_evidence_temp','23anchor_evidence_temp','24name_pairs_temp','25compatible_names_temp',
                   '26hits_temp','27unique_temp','28duplicate_guards_temp','29delta_temp','30audit','31funnel',
                   '32annual','33final_audit','34review_sample_temp','35review_sample','36fingerprint')


def numeric_evidence_stages(parts):
    tables = [re.match(r'CREATE TEMP TABLE (\w+) AS',parts[name])[1] for name in EVIDENCE_STAGES
              if name.endswith('_temp')]
    table_pattern = re.compile(r'\b('+'|'.join(tables)+r')\b')
    evidence = parts['22aff_evidence_temp']
    lexical = "r'[\\p{L}\\p{Nl}\\p{No}]+') AS tokens"
    check(evidence.count(lexical)==1,'Unexpected raw affiliation token expression')
    evidence = evidence.replace(lexical,lexical+",\n        REGEXP_EXTRACT_ALL(REGEXP_REPLACE(NORMALIZE_AND_CASEFOLD(entry.raw,NFKC),\n"
                                "           r'[\\w.+-]+@[\\w.-]+',''),r'[\\p{L}\\p{N}]+') AS full_tokens")
    evidence = evidence.replace("SHA256(ARRAY_TO_STRING(tokens,' '))","SHA256(ARRAY_TO_STRING(full_tokens,' '))")
    for name in EVIDENCE_STAGES:
        sql = evidence if name=='22aff_evidence_temp' else parts[name]
        parts[str(int(name[:2])+20)+name[2:]] = table_pattern.sub(lambda m:m[1]+'_numeric',sql)


def inputs():
    source = release_inputs()
    objects = read(RELEASE/'output-schema.json')
    latest = {}
    for name in ('release_manifest','authorship_assignments','group_profiles','assignment_delta',
                 'unresolved_reason_index','unresolved_reasons','multiple_orcid_holds'):
        obj = show(f'{PROJECT}:{DEST}.{name}')
        check(all(obj.get(k)==v for k,v in objects[name].items()), f'Published metadata changed: {name}')
        latest[name] = {k:obj.get(k) for k in ('etag','schema','view','type','lastModifiedTime')}
    return dict(published_inputs=source,missing_orcid_release=latest)


def sources(root):
    sizes = read(REVIEW/'results/temp_sizes.json')
    refs = {}
    for name,stage in TEMP.items():
        ref = temporary_table(read(REVIEW/'results'/f'{stage}.json')['job'])
        obj = show(ref)
        check(obj['location']==REGION and all(obj.get(k)==v for k,v in sizes[stage].items()),
              f'First-pass source table changed: {stage}')
        refs[name] = ref.replace(':','.',1)
    save(root/'temporary-inputs.json',refs)
    return refs


def prepare(root,end,rebuild):
    (root/'results').mkdir(mode=0o700,parents=True,exist_ok=True)
    folder = root/'seed_affiliation_sql'
    folder.mkdir(exist_ok=True)
    ledger = root/'cost-ledger.csv'
    if not ledger.exists():
        ledger.write_text(HEADER+'\n')
    release = read(RELEASE/'release.json')['manifest']
    check(digest(IMPORTER)==release['importer_sha256'],'Importer predicate changed since approved publication')
    check(subprocess.check_output(['gcloud','config','get-value','project'],text=True).strip()==PROJECT
          and subprocess.check_output(['gcloud','auth','list','--filter=status:ACTIVE',
                                       '--format=value(account)'],text=True).strip(),'Unexpected Cloud configuration')
    before = inputs()
    save(root/'inputs-before.json',before)
    prior = read(RELEASE/'cost-summary.json')['cumulative_estimated_usd']
    if rebuild:
        refs = {name:name for name in TEMP}
        parts = {stem:(CORE/f'{stem}.sql').read_text() for stem in
                 ('12work_check','13raw_core_temp','14raw_check','15positions_temp')}
        parts['11work_scope_temp'] = (CORE/'work_scope.template').read_text().replace(
            '__IMPORTER_WHERE__',importer_where(IMPORTER))
    else:
        refs = sources(root)
        parts = {}
    parts['10start'] = (CORE/'10start.sql').read_text()
    parts['00release_manifest'] = f'SELECT * FROM `{PROJECT}.{DEST}.release_manifest`\n'
    for source in SQL.glob('*.sql'):
        text = source.read_text()
        for name,value in refs.items():
            text = text.replace(f'__{name.upper()}__',value if rebuild else f'`{value}`')
        if '__IMPORTER_WHERE__' in text:
            text = text.replace('__IMPORTER_WHERE__',importer_where(IMPORTER))
        parts[source.stem] = text
    numeric_evidence_stages(parts)
    extra = tuple(refs.values()) if not rebuild else (f'{PROJECT}.scitility_sept26.all_retractions',)
    if rebuild:
        extra += (f'{PROJECT}.openalex_resolution_sept26_replay_2014_2026_v1.work_versions',)
    save(root/'run-settings.json',dict(rebuild=rebuild,baseline=DEST,prior_usd=prior,
                                     importer_sha256=release['importer_sha256']))
    projection = parts['53final_audit'].split('\nSELECT COUNT(*) AS positions',1)[0]
    consumer = root/'final_assignments.session.sql'
    final_sql = projection+'\nSELECT * EXCEPT(changed) FROM final_assignments\n'
    if consumer.exists():
        check(consumer.read_text()==final_sql,'Pinned final-explanation projection changed')
    else:
        consumer.write_text(final_sql)
    for stage,text in sorted(parts.items()):
        if int(stage[:2])>end:
            break
        path = write_sql(folder,stage,text)
        receipt = root/'results'/f'{stage}.json'
        if not receipt.exists():
            run(root,prior,path,extra_reads=extra)
        else:
            with ledger.open() as stream:
                matches = [r for r in csv.DictReader(stream) if r['purpose']==stage and r['status']=='done']
            check(matches and matches[-1]['sha256']==digest(path),f'Receipt SQL mismatch: {stage}')
        if stage=='00release_manifest':
            data=read(receipt)
            check(len(data)==1 and all(str(data[0][k])==str(v) for k,v in release.items() if k!='validated_at'),
                  'Published release marker changed')
        if stage in ('12work_check','14raw_check'):
            data=read(receipt)[0]
            check(int(data['works'])==release['works'] and int(data['positions'])==release['authorships']
                  and not int(data['errors']),'Raw corpus parity failed')
        if stage=='17inventory':
            data=read(receipt)[0]
            check(int(data['targets'])==release['missing_orcid_unresolved'],'Remaining cohort differs from the release')
        if stage in ('30audit','50audit'):
            data={k:int(v) for k,v in read(receipt)[0].items()}
            check(data['proposed']==data['unique_positions'] and not any(data[k] for k in
                  ('invalid_source','invalid_anchor','invalid_evidence')),'Proposed attachments failed integrity checks')
        if stage in ('33final_audit','53final_audit'):
            data={k:int(v) for k,v in read(receipt)[0].items()}
            audit = '30audit' if stage=='33final_audit' else '50audit'
            proposed=int(read(root/f'results/{audit}.json')[0]['proposed'])
            check(data==dict(positions=release['authorships'],changed=proposed,
                            unresolved=release['standalone_unresolved']-proposed,held=release['held_authorships'],
                            grouped=release['grouped_authorships']+proposed,missing=0),
                  'Final count, holds, or explanation coverage differs from the release and test proposals')
    if end>=99:
        check(inputs()==before,'Previously published inputs changed during the test')
        save(root/'inputs-after.json',before)


if __name__=='__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--end',type=int,default=99)
    parser.add_argument('--output',type=Path,default=ROOT)
    parser.add_argument('--rebuild',action='store_true')
    args=parser.parse_args()
    prepare(args.output,args.end,args.rebuild)
