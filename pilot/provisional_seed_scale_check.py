"""Check the actual JavaScript scorer against the complete frozen Python pilot."""
from collections import defaultdict
import json
from pathlib import Path
from subprocess import check_output
from tempfile import NamedTemporaryFile
import unicodedata

from .provisional_seed_pilot import prepare
from .provisional_seed_scale import PILOT,ROOT,compare_pilot_block
from .provisional_seed_scale_udf import name_source
from .publish_2026 import digest,read
from .scope_reconciliation import save



def encoded(name):
    folded=unicodedata.normalize('NFKC',name).casefold()
    return json.dumps([name,folded,unicodedata.normalize('NFD',folded)])


def main():
    grouped=defaultdict(list)
    for raw in read(PILOT/'results/23export.json'):
        r=prepare(raw)
        grouped[r['seed']].append(dict(w=int(r['w']),k=r['author_offset'],y=r['publication_year'],size=r['profile_size'],
          ref=r['profile_ref'].removeprefix('scitility-provisional:'),account=r['raw_orcid'],name=encoded(r['raw_name']),doi=r['doi'],
          guard=r['guarded'],affiliations=[unicodedata.normalize('NFKC',a).casefold() for a in r['affiliations']],
          team=[dict(t,name=encoded(t['name'])) for t in r['team']]))
    scoring=Path(__file__).with_name('provisional_seed_scale_score.js')
    program=name_source()+scoring.read_text()+"""
const batches=JSON.parse(require('fs').readFileSync(0,'utf-8'))
console.log(JSON.stringify(Object.fromEntries(Object.entries(batches).map(([id,a])=>[id,score(a,true)]))))
"""
    with NamedTemporaryFile(suffix='.cjs',mode='w') as script:
        script.write(program)
        script.flush()
        out=json.loads(check_output(['node',script.name],input=json.dumps(grouped).encode()))
    prior=read(PILOT/'decisions.json')
    for expected in prior:
        row=dict(out[str(expected['seed'])],positions=expected['positions'],seed=expected['seed'])
        compare_pilot_block(row,expected)
    result=dict(blocks=len(prior),matching_redirects=sum(len(row['moves']) for row in prior),
                exact_witnesses=sum(len(row['moves']) for row in prior),js_sha256=digest(scoring),
                pilot_input_sha256=digest(PILOT/'results/23export.json'),payload='native-normalized')
    save(ROOT/'local-pilot-parity.json',result)
    print(result,flush=True)


if __name__=='__main__':
    main()
