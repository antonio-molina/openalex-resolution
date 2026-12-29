"""Generate SQL fixture and independently cross-check BQ's weighted checksum."""
import pathlib,json
def digit(s):
    total=0
    for n in s:
        total=2*(total+int(n))%11
    return '0123456789X'[(12-total)%11]
stem=next(f'{n:015}' for n in range(1,100) if digit(f'{n:015}')=='X')
good='0000000218250097'
assert digit(good[:-1])==good[-1]
cases={'https://orcid.org/0000-0002-1825-0097':good,'0000-0002-1825-0098':None,good:good,'  '+stem+'x  ':stem+'X',stem+'X':stem+'X','':None,'malformed':None,None:None}
folder=pathlib.Path('sql/00-discovery')
body=(folder/'11dictionary_temp.sql').read_text().split('),\nnormalized AS')[1]
sql='WITH distinct_orcids AS (SELECT raw_orcid FROM UNNEST('+json.dumps(list(cases))+') raw_orcid),\nnormalized AS'+body
path=folder/'11test.sql'
if path.exists():assert sql==path.read_text()
else:path.write_text(sql)
r=pathlib.Path('reports/phase-0/results/11test.json')
if r.exists():assert {row['raw_orcid']:row['validated_orcid'] for row in json.loads(r.read_text())}==cases
