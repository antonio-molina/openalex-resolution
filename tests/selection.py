"""Offline cross-checks for the controlled latest-first experiment."""
import csv,hashlib,json,pathlib
base=pathlib.Path('reports/phase-1-selection')
def get(name):
    return json.loads((base/'results'/(name+'.json')).read_text())
def count(rows,k='ids'):
    return sum(int(x[k]) for x in rows)
def metrics(name):
    return {k:int(v) for k,v in get(name)[0].items() if v.isdigit()}
def summary(rows):
    return {k:count(rows,k) for k,v in rows[0].items() if v.isdigit()}
assert get('01metadata')==get('31confirm')==get('36end')
jobs=[]
rows=list(csv.DictReader((base/'cost-ledger.csv').open()))
for row in rows:
    assert row['status'] in {'plan','done'}
    assert hashlib.sha256(pathlib.Path(row['path']).read_bytes()).hexdigest()==row['sha256']
    assert int(row['dry_bytes'])<=int(row['cap'])<=100*2**30
    if row['status']=='done':
        assert row['job'] and int(row['billed'])<=int(row['cap'])
        assert len(get(row['purpose']))<20000
        jobs.append(row)
    assert count(jobs,'billed')*16/2**40==float(row['cumulative_usd'])<=12
assert len(jobs)==len(set(r['job'] for r in jobs))==len(rows)//2
a=metrics('11preflight')
b=metrics('13integrity')
c=metrics('17baseline')
assert a['ids']==b['ids']==b['unique_winners']==32069073
assert a['invalid']==b['unmatched']==b['wrong_projection']==b['wrong_version']==b['missing_count']==0
assert a['direct']==b['selected_ids']+b['exits']==count(get('19positions'))==count(get('30policy'))
assert count(get('19positions'),'errors')==metrics('20check')['errors']==0
assert count(get('30policy'),'latest_eligible_positions')==b['selected_positions']==count([x for x in get('19positions') if x['selected']=='true'],'chosen_positions')
assert a['direct_pairs']==c['pairs']==c['distinct_ids']==metrics('20check')['ids']==1092410
assert c['candidates']==530423 and c['losses_in_candidates']==c['wrong_pick']==c['invalid']==c['bad_scope']==0
for key in ('26scope','27loss','28review'):
    assert count(get(key))==c['pairs']
    assert count([x for x in get(key) if x['candidate']=='true'])==c['candidates']
assert count(get('26scope'),'errors')==0
assert count(get('26scope'),'coverage_losses')==c['losses']==4920
assert count(get('34replay'))==count(get('34replay'),'unique_ids')==c['candidates']
assert count(get('34replay'),'errors')==0 and count(get('34replay'),'positions')==c['positions']
passed=next(x for x in get('34replay') if x['passes_all_checks']=='true')
assert int(passed['ids'])==next(int(x['ids']) for x in get('28review') if x['review_group']=='agreement')==427029
t=get('temp_sizes')
assert set(t)=={j['purpose'] for j in jobs if j['purpose'].endswith('_temp')}
assert all(int(x['expirationTime'])-int(x['creationTime'])==86400000 for x in t.values())
storage=count(t.values(),'numBytes')/2**30
compute=count(jobs,'billed')*16/2**40
out={'jobs':len(jobs),'tables':len(t),'temp_gib':storage,'compute_usd':compute,'storage_usd':storage/300,'cumulative_usd':15.75+compute+storage/300,
     **{k:sum(int(r[k] or 0) for r in jobs) for k in ('processed','billed','slot_ms')}}
for key in ('26scope','27loss'):
    for label,group in [('all',get(key)),('selected',[x for x in get(key) if x['selected']=='true'])]:
        out[key+'_'+label]=summary(group)
print(json.dumps(out,indent=2))
