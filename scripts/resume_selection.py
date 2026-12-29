"""Rejoin only this user's own previously authorized temporary session. No handle logged."""
import pathlib,csv,subprocess,json
root=pathlib.Path('reports')
prior=root/'phase-1-versions'
row=next(r for r in csv.DictReader((prior/'cost-ledger.csv').open()) if r['purpose']=='39raw_order_temp' and r['status']=='done')
d=json.loads(subprocess.check_output(['bq','--quiet','--location=europe-west2','--project_id=singular-ally-404614','--format=json','show','-j',row['job']]))
assert d['jobReference']['projectId']=='singular-ally-404614' and d['jobReference']['location']=='europe-west2'
with (root/'phase-1-selection/.session').open('x') as out:
    out.write(d['statistics']['sessionInfo']['sessionId'])
