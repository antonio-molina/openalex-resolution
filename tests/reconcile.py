"""Offline checks for run oa0a. Run from openalex-resolution."""
import csv,hashlib,json,pathlib
base=pathlib.Path('reports/phase-0')
def result(name):
    return json.loads((base/'results'/(name+'.json')).read_text())
def metrics(name):
    return {k:int(v) for k,v in result(name)[0].items() if isinstance(v,str) and v.isdigit()}
ledger=list(csv.DictReader((base/'cost-ledger.csv').open()))
jobs=[]
for row in ledger:
    assert hashlib.sha256(pathlib.Path(row['path']).read_bytes()).hexdigest()==row['sha256']
    if row['status']=='done':
        assert row['job'] and int(row['billed'])<=int(row['cap'])<=100*2**30
        assert int(row['dry_bytes'])<=int(row['cap'])
        result(row['purpose'])
        jobs.append(row)
    assert abs(sum(int(j['billed']) for j in jobs)*16/2**40-float(row['cumulative_usd']))<1e-8
    assert float(row['cumulative_usd'])<=16
assert len(set(j['job'] for j in jobs))==len(jobs)
for t in result('02definitions'):
    assert json.loads((base/'schema'/(t['table_name']+'.json')).read_text())['schema']['fields']
assert sum(int(d['work_rows']) for d in result('06volume'))==209165852
for d in result('06volume'):
    if d['period'].isdigit():
        assert sum(int(x['works']) for x in result('07types') if x['y']==d['period'])==int(d['work_rows'])
keys=result('08check')
assert sum(int(x['ids']) for x in keys)==4702297
assert sum(int(x['ids'])*int(x['n']) for x in keys)==5648389
q=metrics('09coverage')
t=metrics('10subset')
p=metrics('14profiles')
o=metrics('12orcid')
a=metrics('21affiliations')
assert t['extras']==t['missing_side_rows']==t['different_count']==0
assert t['subset']==q['eligible_works']
assert t['positions']==t['declared']==q['authorship_rows']==o['total_authorships']==a['total_authorships']==p['total_authorships']+q['missing_resolved_author_ids']
assert a['total_authorships']==sum(a[k] for k in ('raw_and_resolved','raw_but_not_resolved','resolved_without_raw','no_affiliation_information'))
assert p['single_work_profiles']+p['multi_work_profiles']==q['distinct_openalex_authors']==p['total_profiles']==metrics('23catalog')['observed_original_profiles']
assert o['authorships_with_invalid_orcid']+o['authorships_with_valid_orcid']==q['authorships_with_raw_orcid']
print(len(jobs),'jobs', {k:sum(int(j[k] or 0) for j in jobs) for k in ('processed','billed','slot_ms')},ledger[-1]['cumulative_usd'])
