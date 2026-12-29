"""Restrict historical inspection to relevant successful jobs, retain no URI or account."""
import json,subprocess,pathlib,re
folder=pathlib.Path('reports/phase-1-versions/results')
out=[]
for row in json.loads((folder/'24history.json').read_text()):
    if row['statement_type']=='UPDATE' and row['creation_time']<'2026-10-06 15:28': continue
    info=json.loads(subprocess.check_output(['bq','--quiet','--location=europe-west2','--project_id=singular-ally-404614','--format=json','show','-j',row['job_id']]))
    c=info['configuration'][row['job_type'].lower()]
    s=info['statistics'][row['job_type'].lower()]
    dest=c.get('destinationTable') or s['ddlTargetTable']
    assert dest['projectId']=='singular-ally-404614' and dest['datasetId']=='openalex_sept26' and dest['tableId']==row['target']
    row['write']=c.get('writeDisposition')
    if row['job_type']=='LOAD':
        row.update({k:c.get(k) for k in ('sourceFormat','fileSetSpecType')})
        row.update({k:s.get(k) for k in ('inputFiles','inputFileBytes','outputRows','outputBytes','badRecords')})
        row['uri_count']=len(c.get('sourceUris',[]))
    else:
        row['dml']=s.get('dmlStats')
        row['inputs']=[x['datasetId']+'.'+x['tableId'] for x in s.get('referencedTables',[]) if x['projectId']=='singular-ally-404614']
        sql=' '.join(c['query'].lower().split())
        row['features']={p:p in sql for p in ['works_raw','primary_location.source.type','repository','2014-01-01','all_retractions','destination.id is null','rawaffiliationstrings','qualify','row_number','partition by','updated_date','updateddate','union all','union distinct','group by','merge','authorships','institutions']}
        if row['statement_type'] in ('SELECT','INSERT'):
            allowed={'article','review','retraction','repository','2014-01-01'}
            row['predicate']=re.sub(r"'([^']*)'",lambda m:m[0] if m[1] in allowed else "'?'",sql.partition(' where ')[2])[:1100]
            row['null_affiliation_backfill']='cast( null as struct' in sql or 'cast(null as struct' in sql
        if row['statement_type']=='CREATE_TABLE_AS_SELECT':
            row['final_from']=sql[sql.rfind(' from '):][:240]
        if row['statement_type']=='UPDATE':
            row['set_fields']=re.findall(r'(?:set|,)\s+([a-z0-9._]+)\s*=',sql)
    out.append(row)
(folder/'lineage.json').write_text(json.dumps(out,indent=2))
