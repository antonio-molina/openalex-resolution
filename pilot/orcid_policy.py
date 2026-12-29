"""Apply explicitly reviewed, whole-group ORCID joins from archived public evidence."""
from collections import defaultdict
from itertools import product
import json
from pathlib import Path

from .rules import LEGACY_VERSION
from .evidence import key, orcid, require
from .orcid_review import byline, crossref_rows, doi, matches, orcid_path, record

POLICY_VERSION = 'public-orcid-reviewed-v1'


def pair(left, right):
    return tuple(sorted((tuple(left), tuple(right))))


def source_bindings(rows, baseline, archive):
    from .resolve import digest
    return dict(baseline=digest(baseline),
                occurrences=digest(sorted((key(r),digest(r)) for r in rows)),
                public_sources=archive_digest(archive))


def plan(rows, baseline, approvals, archive):
    """Derive current evidence from the archive and validate the approved scope."""

    by_key = {key(r):r for r in rows}
    groups = {g['proposal']:{tuple(k) for k in g['members']} for g in baseline['groups']}
    edges = {pair(e['left'],e['right']):e for e in baseline['decisions']}
    assignments = {tuple(a['key']):a for a in baseline['assignments']}
    require(approvals['schema_version']==1,'Unknown approval format')
    bindings = approvals['source_bindings']
    current = source_bindings(rows,baseline,archive)
    for name in current:
        require(bindings[name]==current[name],f'{name} changed, review approvals again')
    if approvals['joins']:
        crossref = crossref_rows(archive)
    changes = defaultdict(list)
    used = set()
    joins = []
    records = {}
    for approved in approvals['joins']:
        left_id,right_id = approved['groups']
        require(left_id!=right_id and not used.intersection((left_id,right_id)),
                'Approved joins must be disjoint pairs of baseline groups')
        used.update((left_id,right_id))
        require(left_id in groups and right_id in groups,'Approved group absent')
        left,right = groups[left_id],groups[right_id]
        joined = left | right
        require(not any(assignments[k]['guards'] for k in joined),'Protected authorship')
        account = orcid(approved['account'])
        require(account and {orcid(by_key[k]['raw_orcid']) for k in joined}=={account},
                'Single exact valid ORCID required')
        require(len({k[0] for k in joined})==len(joined),'Same work in proposed join')
        require(len({by_key[k]['block'] for k in joined})==1,'Cross-block join outside policy')
        if account not in records:
            records[account] = record(archive/'records',account)
        evidence = {k:matches(by_key[k],records[account]) for k in joined}
        require(all(e['work_matches'] for e in evidence.values()),'Work missing from public ORCID')
        rescued = {}
        for i,j in product(sorted(left),sorted(right)):
            edge_key = pair(i,j)
            edge = edges[edge_key]
            if edge['compatible']:
                continue
            require(edge['reason']=='account_only_review' and edge['same_account'],
                    'Cross-group conflict cannot be overridden by ORCID')
            for k in edge_key:
                r = by_key[k]
                require(byline(r,crossref.get(doi(r['doi']),[]),account)['aligns'],
                        'Public byline does not corroborate blocked position')
            rescued[edge_key] = dict(account=orcid_path(account), review_id=approved['id'],
                work_sources=[evidence[k]['work_matches'] for k in edge_key],
                affiliation_claims=[evidence[k]['affiliation_matches'] for k in edge_key])
        require(rescued,'Approved join has no missing comparisons')
        change = dict(id=approved['id'], groups=[left_id,right_id], left=left,right=right,
                      rescued=rescued)
        changes[by_key[next(iter(joined))]['block']].append(change)
        joins.append(dict(id=approved['id'], account=orcid_path(account), prior_groups=[left_id,right_id],
                          members=sorted(joined), reviewed_blockers=len(rescued),
                          work_and_affiliation_evidence=[evidence[k] for k in sorted(joined)]))
    holds = []
    for hold in approvals['holds']:
        i,j = pair(hold['left'],hold['right'])
        require((i,j) in edges and edges[i,j]['different_accounts'] and not edges[i,j]['proposed'],
                'Invalid multiple-ORCID hold')
        holds.append(dict(id=hold['id'], left=i,right=j, status='hold',reason='multiple_accounts_unresolved'))
    return dict(blocks=dict(changes), joins=joins, holds=holds,
                source_bindings=bindings, version=POLICY_VERSION)


def archive_digest(root):
    from hashlib import sha256
    from .resolve import digest
    paths = sorted([*root.glob('records/*.json'), *root.glob('crossref/*.json'), root/'crossref-status.tsv'])
    return digest([(str(p.relative_to(root)),sha256(p.read_bytes()).hexdigest()) for p in paths])


def apply_block(pairs, membership, changes):
    """After ordinary clustering, join only approved groups, without propagating edges."""
    for change in changes:
        left,right = change['left'],change['right']
        a,b = min(left),min(right)
        require({k for k,v in membership.items() if v==membership[a]}==left
                and {k for k,v in membership.items() if v==membership[b]}==right,
                'Approved baseline group membership changed')
        for p,evidence in change['rescued'].items():
            require(pairs[p]['reason']=='account_only_review' and not pairs[p]['compatible'],
                    'Unexpected ORCID override')
            pairs[p] = dict(pairs[p],reason='public_orcid_work_supported',compatible=True,
                            prior_reason='account_only_review',public_orcid=evidence)
        require(all(pairs[pair(i,j)]['compatible'] for i,j in product(left,right)), 'Incomplete join')
        for k in left|right:
            membership[k]=min(a,b)


def load_plan(rows, baseline, approvals_path, archive):
    return plan(rows,baseline,json.loads(Path(approvals_path).read_text()),archive)


if __name__=='__main__':
    import argparse
    import os
    from .evidence import read_extract
    from .resolve import process

    os.umask(0o077)
    parser = argparse.ArgumentParser(description='Bind explicit review decisions to a frozen pilot and archive')
    parser.add_argument('source',type=Path)
    parser.add_argument('archive',type=Path)
    parser.add_argument('decisions',type=Path,help='Reviewer-approved JSON with joins and holds')
    parser.add_argument('output',type=Path)
    args = parser.parse_args()
    rows = read_extract(args.source)
    baseline = process(rows,version=LEGACY_VERSION)
    approvals = json.loads(args.decisions.read_text())
    require(approvals.get('schema_version')==1 and 'source_bindings' not in approvals,
            'Use an unbound decision file with schema_version 1')
    approvals['source_bindings'] = source_bindings(rows,baseline,args.archive)
    plan(rows,baseline,approvals,args.archive)
    with args.output.open('x') as out:
        out.write(json.dumps(approvals,ensure_ascii=False,indent=2)+'\n')
