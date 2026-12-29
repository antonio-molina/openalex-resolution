import json,pathlib
root=pathlib.Path('reports')
rows=json.loads((root/'phase-1-selection/results/01metadata.json').read_text())
assert len(rows)==1
for r in rows:
    d=json.loads((root/'phase-0/schema'/(r['table_id']+'.json')).read_text())
    for k,j in [('numRows','row_count'),('numBytes','size_bytes'),('lastModifiedTime','last_modified_time')]:
        assert int(d[k])==int(r[j]), k
