import json,subprocess,concurrent.futures,pathlib
root=pathlib.Path("reports/phase-0/schema")
def get(t):
    name=t['tableReference']['tableId']
    d=json.loads(subprocess.check_output(['bq','--format=json','show','singular-ally-404614:openalex_sept26.'+name]))
    (root/(name+'.json')).write_text(json.dumps({k:v for k,v in d.items() if k in 'type schema tableReference numBytes numRows location lastModifiedTime timePartitioning rangePartitioning clustering view requirePartitionFilter'.split()},indent=2))
with concurrent.futures.ThreadPoolExecutor(4) as pool:
    list(pool.map(get,json.loads((root/'tables.json').read_text())))
