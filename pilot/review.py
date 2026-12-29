"""Private index into the full evidence and decision files, not a labeling tool."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
from .evidence import key, read_extract, require


def queues(root, evidence_root=None):
    folder = root/'proposals'
    assignments = json.loads((folder/'assignments.json').read_text())
    pairs = json.loads((folder/'decisions.json').read_text())
    by_key = {key(r):r for r in read_extract(evidence_root or root)}
    buckets = defaultdict(list)
    for a in assignments:
        for reason in a['guards']:
            buckets[reason].append(a['key'])
    for p in pairs:
        left,right = [by_key[tuple(p[k])] for k in ('left','right')]
        reason = None
        if p['reason']=='multiple_account_review':
            reason = 'possible_multiple_accounts'
        elif p['different_accounts'] and p['seed_agrees']:
            reason = 'seed_conflict'
        elif p['same_account'] and not p['proposed']:
            reason = 'unlinked_shared_account'
        elif p['compatible'] and not p['proposed']:
            reason = 'cluster_conflict'
        elif p['proposed'] and not p['seed_agrees']:
            reason = 'cross_seed' if left['seed'] and right['seed'] else 'unassigned'
        if reason:
            buckets[reason].append(p)
    return buckets


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('run',type=Path)
    parser.add_argument('--evidence',type=Path,help='Frozen extract for a separate results directory')
    args = parser.parse_args()
    root = args.run
    data = queues(root,args.evidence)
    out = root/'proposals/review.json'
    text = json.dumps(data,ensure_ascii=False,sort_keys=True,indent=2)+'\n'
    if out.exists():
        require(out.read_text()==text,'Changed review output')
    else:
        out.write_text(text)
    print({k:len(v) for k,v in data.items()})
