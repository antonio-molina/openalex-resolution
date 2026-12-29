"""Offline cross-checks for the Phase 1 version investigation."""
import csv,hashlib,json,pathlib
root=pathlib.Path('reports/phase-1-versions')
def get(stem):
    return json.loads((root/'results'/(stem+'.json')).read_text())
def total(rows,k='ids'):
    return sum(int(x[k]) for x in rows)
ledger=list(csv.DictReader((root/'cost-ledger.csv').open()))
jobs=[]
for row in ledger:
    assert row['status'] in {'plan','done'}
    assert hashlib.sha256(pathlib.Path(row['path']).read_bytes()).hexdigest()==row['sha256']
    assert int(row['dry_bytes'])<=int(row['cap'])<=100*2**30
    if row['status']=='done':
        assert row['job'] and int(row['billed'])<=int(row['cap'])
        assert len(get(row['purpose']))<20000
        jobs.append(row)
    assert total(jobs,'billed')*16/2**40==float(row['cumulative_usd'])<=12
assert len(jobs)==len(set(r['job'] for r in jobs))==len(ledger)//2
v=get('38raw_integrity')
assert all(int(x['bad_ts'])==int(x['missing_key'])==int(x['date_count_errors'])==int(x['year_disagreements'])==0 for x in v)
assert all(x['early']=='1' for x in v if x['copies']=='2')
s=get('summary')
for k in ('40raw_transitions','41raw_effect','42raw_overlap','43raw_types','44xpac'):
    assert total(get(k))==total(v)==s['all_ids']
assert sum(int(x['ids'])*int(x['n']) for x in v)==41778903
assert total([x for x in v if x['copies']=='2'])==s['all_pairs']['ids']==9742495
assert total(get('47raw_reasons'))==total(get('46raw_evidence'))==s['any_direct']['ids']
assert total(get('46raw_evidence'),'missing')==total(get('46raw_evidence'),'count_issue')==0
assert all(total(get('42raw_overlap'),k)==0 for k in ('missing_first_direct','missing_last_direct'))
assert total(get('46raw_evidence'),'stable_pre_institutions')==total(get('30audit'),'stable_checked')
assert total(get('30audit'))==total(get('34institutions'))==total(get('33policy'))==1092819
assert total(get('33policy'),'projected_twice')==946092
assert total(get('25single'))==3494833
assert total(get('17projection'),'projected_rows')==5648389
assert all(int(x['source_changes'])==int(x['other_changes'])==0 for x in get('17projection'))
t=get('temp_sizes')
assert set(t)=={j['purpose'] for j in jobs if j['purpose'].endswith('_temp')}
assert all(int(x['expirationTime'])-int(x['creationTime'])==86400000 for x in t.values())
storage=total(t.values(),'numBytes')/2**30
compute=total(jobs,'billed')*16/2**40
print(len(jobs), {k:sum(int(r[k] or 0) for r in jobs) for k in ('processed','billed','slot_ms')},'GiB',compute*64,'compute',compute,'tables',len(t),'temp GiB',storage,'USD',storage/300,'combined',6.84+compute+storage/300)
