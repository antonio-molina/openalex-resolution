"""Read only table size metadata for this run's own CTAS jobs."""
import pathlib,csv,json,subprocess
root=pathlib.Path('reports/phase-1-selection')
def show(*args):
    x=subprocess.run(['bq','--quiet','--location=europe-west2','--project_id=singular-ally-404614','--format=json','show',*args],capture_output=True,text=True)
    return json.loads(x.stdout) if x.returncode==0 else {}
target=root/'results/temp_sizes.json'
out=json.loads(target.read_text()) if target.exists() else {}
for row in csv.DictReader((root/'cost-ledger.csv').open()):
    if row['purpose'] in out or row['status']!='done' or not row['purpose'].endswith('_temp'):continue
    q=show('-j',row['job']).get('statistics',{}).get('query',{})
    t=q.get('ddlTargetTable',{})
    d={}
    if t.get('projectId')=='singular-ally-404614' and t['datasetId'].startswith('_'):
        d=show(t['projectId']+':'+t['datasetId']+'.'+t['tableId'])
    out[row['purpose']]={k:d.get(k) for k in ('numRows','numBytes','creationTime','expirationTime')}
(root/'results/temp_sizes.json').write_text(json.dumps(out,indent=2))
