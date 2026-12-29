"""Audit the fixed pilot offline. Evidence indicators are never identity labels."""
import argparse
from collections import Counter, defaultdict
from itertools import combinations
import json
import os
from pathlib import Path
import re

from .evidence import key, norm, read_extract, require, yes
from .resolve import process
from .rules import LEGACY_VERSION, complete_link


def histogram(values):
    return dict(Counter(values))


def pair_key(row):
    return tuple(row['left']), tuple(row['right'])


def combinations_by(rows, token):
    sets = defaultdict(list)
    for position, row in rows.items():
        value = row[token]
        if value:
            sets[value].append(position)
    for positions in sets.values():
        yield from combinations(sorted(positions), 2)


def audit(source):
    rows = {key(row):row for row in read_extract(source)}
    replay = process(list(rows.values()),version=LEGACY_VERSION)
    for name in ('assignments', 'groups', 'decisions'):
        saved = json.loads((source/'proposals'/f'{name}.json').read_text())
        require(saved==json.loads(json.dumps(replay[name])),f'Pilot drift in {name}')
    positions = {tuple(a['key']):a for a in replay['assignments']}
    decisions = {pair_key(p):p for p in replay['decisions']}
    grouped = [g for g in replay['groups'] if len(g['members'])>1]
    require(sum(len(g['members']) for g in replay['groups'])==len(rows),'Position count mismatch')
    rosters = defaultdict(list)
    for occurrence,row in rows.items():
        rosters[row['block']].append(occurrence)
    linked = {pair:p for pair,p in decisions.items() if p['proposed']}
    require(len(linked)==sum(len(g['members'])*(len(g['members'])-1)//2 for g in grouped),'Pair count mismatch')
    for pair,p in linked.items():
        a,b = pair
        require(a[0]!=b[0] and p['compatible'] and not p['different_accounts']
                and not (positions[a]['guards'] or positions[b]['guards']),'Guard violation')
        require(positions[a]['proposal']==positions[b]['proposal'],'Group mismatch')
    same_account = {pair:p for pair,p in decisions.items() if p['same_account'] and not p['proposed']}
    compatible_split = {pair:p for pair,p in decisions.items() if p['compatible'] and not p['proposed']}
    all_splits = []
    for (a,b),p in (same_account | compatible_split).items():
        all_splits.append(dict(
            left=a,right=b,reason=p['reason'],compatible=p['compatible'],same_account=p['same_account'],
            left_guards=positions[a]['guards'],right_guards=positions[b]['guards'],
            shared_team=len(p['shared_team']),shared_institutions=len(p['shared_institutions']),
            same_seed=p['seed_agrees'],left_group=positions[a]['proposal'],right_group=positions[b]['proposal']))
    cross_name = {}
    for field in ('compact','seed'):
        cross_name[field] = [(a,b) for a,b in combinations_by(rows,field) if rows[a]['block']!=rows[b]['block']]
    sensitivity = {}
    for label in ('no_team', 'no_institution', 'no_topic'):
        found = set()
        for roster in rosters.values():
            scoped = {}
            for pair in combinations(sorted(roster),2):
                p = decisions[pair]
                team = [] if label=='no_team' else p['shared_team']
                institution = bool(p['shared_institutions']) and label!='no_institution'
                topic = p['same_topic'] and label!='no_topic'
                eligible = p['compatible'] and (
                    p['same_account'] and (institution or team)
                    or len(team)>=2 and (institution or len(team)>=3 and topic)
                )
                scoped[pair] = dict(p,compatible=bool(eligible),shared_team=team)
            membership = complete_link(sorted(roster),scoped)
            found.update((a,b) for a,b in scoped if membership[a]==membership[b])
        original = set(linked)
        retained_groups = sum(all(p in found for p in combinations(sorted(g['members']),2)) for g in grouped)
        sensitivity[label] = dict(total=len(found),retained=len(found&original),lost=len(original-found),
                                  newly_grouped=len(found-original),intact_groups=retained_groups)
    groups = []
    for g in grouped:
        pairs = [decisions[p] for p in combinations(sorted(g['members']),2)]
        groups.append(dict(proposal=g['proposal'],status=g['status'],members=g['members'],
                           support=histogram(p['reason'] for p in pairs),
                           distinct_venues=len({rows[k]['venue'] for k in g['members'] if rows[k]['venue']}),
                           strict_name=rows[g['members'][0]]['block']))
    cases = []
    for a,b in sorted(pair for pair,p in decisions.items() if p['reason']=='multiple_account_review'):
        p = decisions[a,b]
        left,right = rows[a],rows[b]
        roster = rosters[left['block']]
        account_keys = [k for k in roster if rows[k]['compact'] in (left['compact'],right['compact'])]
        works = defaultdict(set)
        for k in account_keys:
            works[k[0]].add(rows[k]['compact'])
        def compact_affiliations(row):
            return {norm(s) for s in row['raw_affiliations'] if norm(s)}
        # Shared contiguous affiliation phrases omit generic single tokens.
        def phrases(row):
            result = set()
            for aff in row['raw_affiliations']:
                words = re.findall(r'\w+',norm(aff))
                result.update(' '.join(words[i:i+4]) for i in range(len(words)-3))
            return result
        cases.append(dict(case=len(cases)+1,left=a,right=b,same_seed=p['seed_agrees'],same_topic=p['same_topic'],
                          titles_available=False,work_sizes=[int(left['n']),int(right['n'])],
                          last_author=[int(r['k'])==int(r['n'])-1 for r in (left,right)],
                          exact_affiliation=bool(compact_affiliations(left)&compact_affiliations(right)),
                          shared_affiliation_phrases=sorted(phrases(left)&phrases(right)),
                          shared_team=p['shared_team'],shared_institutions=p['shared_institutions'],
                          account_occurrences=[int(r['account_n']) for r in (left,right)],
                          account_names=[int(r['account_names']) for r in (left,right)],
                          version_flags=[left['version_flags'],right['version_flags']],
                          guards=[positions[a]['guards'],positions[b]['guards']],
                          same_work_both_accounts=sum(len(v)==2 for v in works.values()),
                          block_same_name_twice=len(roster)>len({k[0] for k in roster}),
                          block_size=len(roster),works_by_account=list(sorted(
                              ((k,rows[k]['compact']) for k in account_keys))),
                          disposition='hold for review'))
    summary = dict(positions=len(rows),groups=len(groups),cross_seed_groups=sum(g['status']=='cross_seed' for g in groups),
                   linked=len(linked),linked_support=histogram(p['reason'] for p in linked.values()),
                   same_account_unlinked=len(same_account),
                   same_account_unlinked_by_reason=histogram(p['reason'] for p in same_account.values()),
                   same_account_guard_pairs=histogram(g for a,b in same_account for g in set(positions[a]['guards']+positions[b]['guards'])),
                   same_account_unlinked_with_context=sum(bool(p['shared_team'] or p['shared_institutions']) for p in same_account.values()),
                   compatible_unlinked=len(compatible_split), overlap=len(same_account.keys()&compatible_split.keys()),
                   compatible_unlinked_by_reason=histogram(p['reason'] for p in compatible_split.values()),
                   same_account_cross_name=len(cross_name['compact']),same_seed_cross_name=len(cross_name['seed']),
                   multiple_account_cases=len(cases),
                   linked_both_accounts=sum(p['same_account'] for p in linked.values()),
                   same_account_unlinked_distinct_seeds=sum(bool(rows[a]['seed'] and rows[b]['seed']
                     and rows[a]['seed']!=rows[b]['seed']) for a,b in same_account),
                   affected_split_blocks=len({rows[a]['block'] for a,b in same_account.keys()|compatible_split.keys()}),
                   sensitivity=sensitivity)
    return dict(summary=summary,groups=groups,split_pairs=all_splits,cross_name=cross_name,multiple_accounts=cases)


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser()
    parser.add_argument('source',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    for name, obj in audit(args.source).items():
        (args.output/f'{name}.json').write_text(json.dumps(obj,ensure_ascii=False,indent=2,sort_keys=True)+'\n')
