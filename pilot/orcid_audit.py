"""Verify that a reviewed rerun changed only the explicitly approved joins."""
import argparse
from itertools import product
import json
from pathlib import Path

from .rules import LEGACY_VERSION
from .evidence import key, read_extract, require
from .orcid_policy import load_plan, pair
from .resolve import process


def read(root, name):
    return json.loads((root/'proposals'/f'{name}.json').read_text())


def comparable(obj):
    return json.loads(json.dumps(obj))


def verify(source, output, approvals, archive):
    rows = read_extract(source)
    baseline = process(rows,version=LEGACY_VERSION)
    for artifact in ('groups','assignments','decisions'):
        require(comparable(baseline[artifact])==read(source,artifact),'Frozen pilot artifact mismatch')
    plan = load_plan(rows,baseline,approvals,archive)
    rerun = process(list(reversed(rows)),plan,version=LEGACY_VERSION)
    for artifact in rerun:
        require(comparable(rerun[artifact])==read(output,artifact),f'Run artifact mismatch: {artifact}')

    before = {pair(e['left'],e['right']):e for e in baseline['decisions']}
    after = {pair(e['left'],e['right']):e for e in rerun['decisions']}
    require(before.keys()==after.keys(),'Comparison scope changed')
    changes = [c for block in plan['blocks'].values() for c in block]
    expected = {pair(a,b) for c in changes for a,b in product(c['left'],c['right'])}
    rescued = {p for c in changes for p in c['rescued']}
    for p,original in before.items():
        current = after[p]
        if p in rescued:
            require(current['public_orcid'] and current['prior_reason']==original['reason'],
                    'Missing explanation for evidence upgrade')
            current = dict(current)
            for field in ('public_orcid','prior_reason'):
                current.pop(field)
            current.update(compatible=original['compatible'],reason=original['reason'])
        expected_decision = dict(original,proposed=True) if p in expected else original
        require(current==expected_decision,'Unexpected pair change')
    old = {tuple(a['key']):a for a in baseline['assignments']}
    new = {tuple(a['key']):a for a in rerun['assignments']}
    touched = {k for c in changes for k in c['left']|c['right']}
    require(old.keys()==new.keys()=={key(r) for r in rows},'Occurrence loss')
    require({k for k in old if old[k]['proposal']!=new[k]['proposal']}==touched,'Regrouping scope mismatch')
    for k in old:
        allowed = {'proposal','status','rule_version'} if k in touched else set()
        require({f for f in old[k] if old[k][f]!=new[k][f]}<=allowed,'Source or guard data changed')
    for h in plan['holds']:
        i,j = pair(h['left'],h['right'])
        require(before[i,j]==after[i,j] and not after[i,j]['proposed'],'Hold changed')
    return dict(occurrences=len(new),regrouped=len(touched),unchanged=len(new)-len(touched),
                joins=len(changes),held_cases=len(plan['holds']),new_links=len(expected),
                links_with_new_public_evidence=len(rescued),unchanged_comparisons=len(before)-len(expected))


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('source',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--archive',type=Path,required=True)
    parser.add_argument('--approvals',type=Path,required=True)
    args = parser.parse_args()
    print(json.dumps(verify(args.source,args.output,args.approvals,args.archive),indent=2))
