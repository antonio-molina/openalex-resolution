"""Generate private provisional groups and review evidence, then run an ORCID ablation."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
import os
from pathlib import Path

from .evidence import key, read_extract, require
from .rules import LEGACY_VERSION, VERSION, VERSIONS, resolve_block


def digest(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,ensure_ascii=False).encode()).hexdigest()


def group_by(rows):
    groups = defaultdict(list)
    for r in rows:
        groups[r['block']].append(r)
    return groups


def compare_snapshot(previous, current):
    """Version-specific keys. A revised work retires its old positions, never maps by offset."""
    def index(rows):
        return {tuple(r['key']):r for r in rows}
    old, new = index(previous), index(current)
    return dict(added=sorted(new.keys()-old.keys()), retired=sorted(old.keys()-new.keys()),
                regrouped=sorted(k for k in old.keys() & new.keys() if old[k]['proposal']!=new[k]['proposal']))


def process(rows, reviewed=None, *, version=VERSION):
    from .orcid_policy import apply_block

    require(version in VERSIONS,'Unknown rule version')
    require(not reviewed or version==LEGACY_VERSION,'Reviewed ORCID approvals require their original baseline rule')
    by_key = {key(r):r for r in rows}
    require(len(by_key)==len(rows),'Nonunique input')
    assignments, decisions, groups, audit = [], [], [], []
    reasons, safeguards, outcomes, masked, strata = (Counter() for _ in range(5))
    seed_index = defaultdict(set)
    accounts = defaultdict(set)
    for block, members in sorted(group_by(rows).items()):
        attrs, pairs, membership = resolve_block(members,version=version)
        _, _, hidden = resolve_block(members,mask=True,version=version)
        if reviewed:
            apply_block(pairs,membership,reviewed['blocks'].get(block,[]))
        partitions = defaultdict(list)
        for k,anchor in membership.items():
            partitions[anchor].append(k)
        stats = Counter()
        for (i,j),e in pairs.items():
            linked = membership[i]==membership[j]
            same_seed = bool(by_key[i]['seed'] and by_key[i]['seed']==by_key[j]['seed'])
            require(not linked or e['compatible'],'Unsafe transitive link')
            reasons[e['reason']] += 1
            if linked:
                stats['linked_pairs'] += 1
                outcomes['linked_pairs'] += 1
                if same_seed:
                    outcomes['linked_same_seed'] += 1
                elif by_key[i]['seed'] and by_key[j]['seed']:
                    outcomes['linked_distinct_seeds'] += 1
                else:
                    outcomes['linked_missing_seed'] += 1
                outcomes['link_'+e['reason']] += 1
            if same_seed:
                outcomes['same_seed_pairs'] += 1
                if e['different_accounts']:
                    outcomes['same_seed_conflicting_pairs'] += 1
            if e['compatible'] and not linked:
                outcomes['blocked_by_cluster'] += 1
            if hidden[i]==hidden[j]:
                masked['linked_pairs'] += 1
                if linked:
                    masked['also_full'] += 1
                if e['same_account']:
                    masked['same_account'] += 1
                elif e['different_accounts']:
                    masked['different_accounts'] += 1
                else:
                    masked['incomplete_account'] += 1
            if e['same_account']:
                masked['reference_same_pairs'] += 1
                masked['full_same_pairs'] += int(linked)
                masked['seed_same_pairs'] += int(same_seed)
            decisions.append(dict(left=i,right=j,**e,proposed=linked,masked=hidden[i]==hidden[j],
                                  seed_agrees=same_seed))
        for keys in partitions.values():
            # A local content reference, not a durable person identifier.
            proposal = 'trial-'+digest(keys)[:24]
            seeds = sorted({by_key[k]['seed'] for k in keys if by_key[k]['seed']})
            valid = {attrs[k]['account'] for k in keys if attrs[k]['account']}
            require(len(valid)<=1 and len({k[0] for k in keys})==len(keys),'Contradictory cluster')
            if len(keys)==1:
                status = 'review' if attrs[keys[0]]['guards'] else 'unresolved'
            else:
                status = 'cross_seed' if len(seeds)>1 else 'with_unassigned' if any(
                    not by_key[k]['seed'] for k in keys) else 'within_seed'
            groups.append(dict(proposal=proposal,status=status,members=keys,seeds=seeds))
            for k in keys:
                r, f = by_key[k], attrs[k]
                if r['seed']:
                    seed_index[r['seed']].add(proposal)
                if f['account']:
                    accounts[f['account']].add(proposal)
                safeguards.update(f['guards'])
                strata[r['stratum']] += 1
                assignments.append(dict(key=k,proposal=proposal,status=status,seed=r['seed'],
                    guards=f['guards'],affiliations=f['links'],earlier=r['earlier'],
                    changes=r['changes'],input_sha256=digest(r),rule_version=version))
        audit.append(dict(block=block,stratum=members[0]['stratum'],occurrences=len(members),
                          comparisons=len(pairs),proposals=len(partitions),linked_pairs=stats['linked_pairs']))
    require(len(assignments)==len(rows) and len({g['proposal'] for g in groups})==len(groups),
            'Missing or colliding assignments')
    links = [x for a in assignments for x in a['affiliations']]
    report = dict(rule_version=version, blocks=len(audit),occurrences=len(assignments),
        works=len({r['id'] for r in rows}),earlier_works=len({r['id'] for r in rows if r['earlier']}),
        grouped=sum(len(g['members']) for g in groups if len(g['members'])>1),
        proposals=len(groups),status=dict(Counter(g['status'] for g in groups)),
        seeds=len(seed_index),seed_partitions=sum(len(v)>1 for v in seed_index.values()),
        missing_seed=sum(not r['seed'] for r in rows),
        valid_accounts=len(accounts),accounts_in_multiple_groups=sum(len(v)>1 for v in accounts.values()),
        guarded=sum(bool(a['guards']) for a in assignments),guard_reasons=dict(safeguards),
        stratum_occurrences=dict(strata),comparisons=len(decisions),reasons=dict(reasons),
        comparison=dict(outcomes),ablation=dict(masked),
        affiliations=dict(Counter(x['reason'] for x in links)),
        mapped_positions=sum(any(x['corroborated'] for x in a['affiliations']) for a in assignments))
    result = dict(assignments=assignments,groups=groups,decisions=decisions,blocks=audit,report=report)
    if reviewed:
        current = {tuple(a['key']):a['proposal'] for a in assignments}
        holds = reviewed['holds']
        require(all(current[tuple(h['left'])]!=current[tuple(h['right'])] for h in holds),'Held pair was linked')
        report['public_orcid_policy'] = reviewed['version']
        report['approved_joins'] = len(reviewed['joins'])
        report['multiple_account_holds'] = len(holds)
        for a in assignments:
            if any(tuple(a['key']) in j['members'] for j in reviewed['joins']):
                a['rule_version'] += '+'+reviewed['version']
        result['orcid_review'] = dict(version=reviewed['version'],source_bindings=reviewed['source_bindings'],
                                     joins=[dict(j, proposal=current[j['members'][0]]) for j in reviewed['joins']],
                                     holds=holds)
    return result


def write_results(root, result, previous=None):
    if previous:
        before = json.loads((previous/'proposals/assignments.json').read_text())
        result['changes'] = compare_snapshot(before,result['assignments'])
    folder = root/'proposals'
    folder.mkdir(exist_ok=True)
    for name,obj in result.items():
        dest = folder/(name+'.json')
        text = json.dumps(obj,ensure_ascii=False,sort_keys=True,indent=2)+'\n'
        if dest.exists():
            require(dest.read_text()==text,'Results changed, use a fresh output directory')
        else:
            dest.write_text(text)


if __name__=='__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument('run',type=Path)
    parser.add_argument('--previous',type=Path)
    parser.add_argument('--output',type=Path,help='Separate results directory for a reviewed rerun')
    parser.add_argument('--orcid-archive',type=Path)
    parser.add_argument('--orcid-approvals',type=Path)
    parser.add_argument('--rule-version',choices=VERSIONS)
    args = parser.parse_args()
    require(bool(args.orcid_archive)==bool(args.orcid_approvals),'Supply both ORCID archive and approvals')
    rows = read_extract(args.run)
    reviewed = None
    version = args.rule_version or (LEGACY_VERSION if args.orcid_approvals else VERSION)
    if args.orcid_approvals:
        from .orcid_policy import load_plan
        require(args.output is not None and args.output.resolve()!=args.run.resolve(),'Use a separate output directory')
        reviewed = load_plan(rows,process(rows,version=version),args.orcid_approvals,args.orcid_archive)
    result = process(rows,reviewed,version=version)
    output = args.output or args.run
    output.mkdir(parents=True,exist_ok=True)
    write_results(output,result,args.previous or (args.run if reviewed else None))
    print(json.dumps(result['report'],indent=2))
