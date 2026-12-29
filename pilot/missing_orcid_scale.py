"""Prepare and audit a session-local missing-ORCID assignment overlay."""
import argparse
import csv
import os
from pathlib import Path
import subprocess

from .extract import HEADER, PROJECT, check, run
from .institution_extract import IMPORTER, importer_where
from .publish_2026 import digest, read, show
from .publish_orcid_update import DEST, ROOT as RELEASE
from .rules_only_scale import SQL as INHERITED, pin
from .scope_reconciliation import save

SQL = Path(__file__).with_name('missing_orcid_scale_sql')
ROOT = Path('reports/missing-orcid-scale-2014-2026-01')


def inputs():
    objects = read(RELEASE/'output-schema.json')
    result = {}
    for name in ('release_manifest','authorship_assignments','group_profiles','multiple_orcid_holds','assignment_delta_exact'):
        obj = show(f'{PROJECT}:{DEST}.{name}')
        check(all(obj.get(key)==value for key,value in objects[name].items()), f'Published metadata changed: {name}')
        result[name] = {k:obj.get(k) for k in ('etag','schema','view','type','lastModifiedTime')}
    return dict(pinned_inputs=pin(),published_orcid=result)


def prepare(root,end):
    (root/'results').mkdir(mode=0o700,parents=True,exist_ok=True)
    folder = root/'missing_orcid_scale_sql'
    folder.mkdir(exist_ok=True)
    ledger = root/'cost-ledger.csv'
    if not ledger.exists():
        ledger.write_text(HEADER+'\n')
    release = read(RELEASE/'release.json')['manifest']
    check(digest(IMPORTER)==release['importer_sha256'], 'Importer file changed since published replay')
    check(subprocess.check_output(['gcloud','config','get-value','project'],text=True).strip()==PROJECT
          and subprocess.check_output(['gcloud','auth','list','--filter=status:ACTIVE',
                                       '--format=value(account)'],text=True).strip(), 'Unexpected Cloud configuration')
    before = inputs()
    save(root/'inputs-before.json',before)
    prior = read(RELEASE/'cost-summary.json')['cumulative_estimated_usd']
    scope = folder/'11work_scope_temp.sql'
    content = (INHERITED/'work_scope.template').read_text().replace('__IMPORTER_WHERE__',importer_where(IMPORTER))
    if scope.exists():
        check(scope.read_text()==content,'Pinned exact scope SQL changed')
    else:
        scope.write_text(content)
    final = folder/'35final_explanation_audit.sql'
    statement = (SQL/'final_assignments.template').read_text() + '''
SELECT profile_state,reason_code,COUNT(*) AS positions,COUNTIF(changed) AS changed,
       COUNTIF(explanation IS NULL OR TRIM(explanation)='' OR profile_ref IS NULL OR reason_code IS NULL) AS missing
FROM final_assignments GROUP BY profile_state,reason_code ORDER BY profile_state,reason_code
'''
    if final.exists():
        check(final.read_text()==statement,'Pinned final explanation projection changed')
    else:
        final.write_text(statement)
    consumer = root/'final_assignments.session.sql'
    content = (SQL/'final_assignments.template').read_text() + 'SELECT * EXCEPT(changed) FROM final_assignments\n'
    if consumer.exists():
        check(consumer.read_text()==content,'Pinned final assignment view changed')
    else:
        consumer.write_text(content)
    inherited = ('10start','12work_check','13raw_core_temp','14raw_check','15positions_temp','16accounts_temp')
    sources = [scope,final,*[INHERITED/f'{name}.sql' for name in inherited],*SQL.glob('*.sql')]
    for source in sorted(sources,key=lambda p:p.name):
        if int(source.name[:2])>end:
            break
        path = folder/source.name
        if source!=path:
            if path.exists():
                check(path.read_bytes()==source.read_bytes(),f'Pinned SQL changed: {path.name}')
            else:
                path.write_bytes(source.read_bytes())
        key = path.stem
        receipt = root/'results'/f'{key}.json'
        if not receipt.exists():
            run(root,prior,path)
        else:
            with ledger.open() as stream:
                finished=[r for r in csv.DictReader(stream) if r['purpose']==key and r['status']=='done']
            check(finished and finished[-1]['sha256']==digest(path),f'Receipt SQL mismatch: {key}')
        if key=='00release_manifest':
            actual = read(receipt)
            check(len(actual)==1 and all(str(actual[0][k])==str(v) for k,v in release.items()
                  if k!='validated_at'),'Release marker changed')
        if key in ('12work_check','14raw_check'):
            r=read(receipt)[0]
            check(int(r['works'])==int(r.get('distinct_works',release['works']))==release['works']
                  and int(r['positions'])==release['authorships'] and not int(r['errors']),'Raw parity failed')
        if key=='33audit':
            a = {k:int(v) for k,v in read(receipt)[0].items()}
            check(a['changes']==a['unique_positions']==a['expected_changes']
                  and not any(a[k] for k in ('collisions','invalid_source','invalid_evidence')),
                  'The draft assignment delta failed its integrity checks')
        if key=='35final_explanation_audit':
            values = read(receipt)
            check(sum(int(r['positions']) for r in values)==release['authorships']
                  and sum(int(r['positions']) for r in values if r['profile_state'] in ('held','grouped_on_hold'))
                     ==release['held_authorships'] and not any(int(r['missing']) for r in values),
                  'Final explanation or hold parity failed')
    if end>=99:
        check(inputs()==before,'Pinned inputs changed during deterministic preparation')
        save(root/'inputs-after.json',before)


if __name__=='__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--end',type=int,default=99)
    parser.add_argument('--output',type=Path,default=ROOT)
    args = parser.parse_args()
    prepare(args.output,args.end)
