"""Recheck and prepare an unpublished deterministic ORCID-only author overlay."""
import argparse
import csv
import os
from pathlib import Path
import subprocess

from .extract import HEADER, PROJECT, check, run
from .institution_extract import IMPORTER, importer_where
from .publish_2026 import digest, read
from .rules_only_scale import RELEASE, SQL, pin
from .scope_reconciliation import save

PREVIOUS = Path('reports/representative-history-01/model-cost-summary.json')
STAGES = Path(__file__).with_name('orcid_update_sql')
INHERITED = ('00release_manifest','10start','12work_check','13raw_core_temp','14raw_check',
             '15positions_temp','16accounts_temp','17profiles_temp','20targets_temp','21profile_works_temp')


def prepare(root,end):
    (root/'results').mkdir(mode=0o700,parents=True,exist_ok=True)
    sql = root/'rules_only_sql'
    sql.mkdir(exist_ok=True)
    ledger = root/'cost-ledger.csv'
    if not ledger.exists():
        ledger.write_text(HEADER+'\n')
    release = read(RELEASE/'release.json')['manifest']
    check(digest(IMPORTER)==release['importer_sha256'], 'Importer file changed since published replay')
    check(subprocess.check_output(['gcloud','config','get-value','project'],text=True).strip()==PROJECT
          and subprocess.check_output(['gcloud','auth','list','--filter=status:ACTIVE',
                                       '--format=value(account)'],text=True).strip(), 'Unexpected Cloud configuration')
    before = pin()
    save(root/'inputs-before.json',before)
    prior = read(PREVIOUS)['cumulative_estimated_usd']
    scope = sql/'11work_scope_temp.sql'
    content = (SQL/'work_scope.template').read_text().replace('__IMPORTER_WHERE__',importer_where(IMPORTER))
    if scope.exists():
        check(scope.read_text()==content,'Pinned exact scope SQL changed')
    else:
        scope.write_text(content)
    contract = sql/'40final_explanation_audit.sql'
    final_check = (STAGES/'final_assignments.template').read_text() + '''
SELECT COUNT(*) AS positions,COUNTIF(changed) AS changed_positions,
       COUNTIF(explanation IS NULL OR TRIM(explanation)='') AS missing_explanations,
       COUNTIF(profile_ref IS NULL OR reason_code IS NULL OR profile_state IS NULL) AS missing_assignment_data,
       COUNTIF(profile_state IN ('held','grouped_on_hold')) AS held_positions
FROM final_assignments
'''
    if contract.exists():
        check(contract.read_text()==final_check,'Final assignment contract changed')
    else:
        contract.write_text(final_check)
    sources = [scope,contract,*[SQL/f'{name}.sql' for name in INHERITED],*STAGES.glob('*.sql')]
    for source in sorted(sources,key=lambda p:p.name):
        if int(source.name[:2])>end:
            break
        path = sql/source.name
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
    if end>=99:
        check(pin()==before,'Pinned inputs changed during deterministic preparation')
        save(root/'inputs-after.json',before)


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory',type=Path)
    parser.add_argument('--end',type=int,default=99)
    args=parser.parse_args()
    prepare(args.directory,args.end)
