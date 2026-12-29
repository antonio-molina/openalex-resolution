"""Compare coverage variants on a frozen panel and separately sourced identity labels."""
import argparse
from collections import Counter, defaultdict
from itertools import combinations
import json
import os
from pathlib import Path
import re

from .authorship_review_cases import digest, doi_key, read
from .evidence import key, norm, orcid, read_extract, require
from .missing_orcid import ROOT, blind, compare
from .rules import MAX_BLOCK, TEAM_LIMIT, full_name

POLICIES = ('baseline', 'broader_collaborator_frequency', 'one_fewer_collaborator', 'repeated_team_without_affiliation')
BROADER_RARE = 64


def validation_input(rows):
    bl = []
    for row in rows:
        record = blind(row)
        record['team_broader'] = sorted({
            p['block'] for p in row['collaborators']
            if p['block'] and full_name(p['block']) and int(p['frequency']) <= BROADER_RARE
        }) if int(row['n']) <= TEAM_LIMIT else []
        bl.append(record)
    return bl


def textual_link(label, block):
    # Frontiers prefixes the byline link with initials and appends affiliation numbers.
    name = norm(re.sub(r'[\s\d,*†‡]+$', '', label))
    if name == block:
        return True
    suffix = ' ' + block
    return name.endswith(suffix) and all(len(token)==1 for token in name[:-len(suffix)].split())


def collect_labels(rows, previous, public, hand):
    by_doi = defaultdict(list)
    for row in rows:
        by_doi[doi_key(row['doi'])].append(row)
    active = {}
    for entry in previous + hand['labels']:
        r, = [r for r in by_doi[entry['doi']] if r['block']==entry['block']]
        active[key(r)] = entry
    for doi, item in public['frontiers'].items():
        if item['status'] != 'ok':
            continue
        for row in by_doi[doi]:
            if key(row) in active or sum(r['block']==row['block'] for r in by_doi[doi]) != 1:
                continue
            ids = {ref for ref, label in item['profile_links'] if textual_link(label, row['block'])}
            if len(ids) == 1:
                identity = 'Loop-' + next(iter(ids))
                active[key(row)] = dict(block=row['block'], doi=doi, identity=identity, tier='independent',
                                        sources=[item['url']], rationale='Publisher links this exact byline to a personal Loop identity.')
    for doi, item in public['crossref'].items():
        if item['status'] != 'ok':
            continue
        for row in by_doi[doi]:
            k = key(row)
            if k in active or len(item['authors']) != int(row['n']):
                continue
            a = item['authors'][k[2]]
            name = ' '.join(x for x in (a['given'], a['family']) if x)
            account = orcid(a['orcid'])
            if norm(name) != row['block'] or not account or account != orcid(row['raw_orcid']):
                continue
            owner_claims = public['orcid'].get(account, {}).get('matches', [])
            claim = next((w for w in owner_claims if w['doi']==doi and (w['owner_source'] or w['owner_origin'])), None)
            if not a['authenticated'] and not claim:
                continue
            rationale = ('Publisher-deposited authenticated account on the exact aligned byline.'
                         if a['authenticated'] else
                         'Exact publisher byline plus a public self DOI entered or asserted by the account owner.')
            sources = [item['url']]
            if claim:
                sources.append(public['orcid'][account]['url'])
            active[k] = dict(block=row['block'], doi=doi, identity='account-' + digest(account)[:16],
                             tier='independent', sources=sources, rationale=rationale)
    return active


def strengthen(base, wide, other_works, left, right, repeated):
    variants = {'baseline': base, 'broader_collaborator_frequency': wide,
                'one_fewer_collaborator': base, 'repeated_team_without_affiliation': wide}
    if base['rule'] == 'insufficient_raw_corroboration':
        n = len(base['shared_distinctive_collaborators'])
        if (n >= 1 and base['exact_affiliation_offsets']) or (n >= 2 and base['phrase_affiliation_offsets']):
            variants['one_fewer_collaborator'] = dict(base, rule='less_restrictive_rare_team', strength=1)
    if wide['rule'] == 'insufficient_raw_corroboration':
        shared = set(wide['shared_distinctive_collaborators'])
        if len(shared) >= 3:
            witness = next((w['occurrence'] for w in other_works
                            if w['occurrence'][0] not in {left['occurrence'][0],right['occurrence'][0]}
                            and not w['guard_flags'] and not repeated[w['occurrence'][0]]
                            and (not w['doi'] or w['doi'] not in {left['doi'],right['doi']})
                            and len(shared & set(w['team_broader'])) >= 2), None)
            if witness:
                variants['repeated_team_without_affiliation'] = dict(wide, rule='repeated_team_context',
                                                                     strength=1, witness=witness)
    return variants


def block_decisions(block):
    require(len(block)<=MAX_BLOCK,'Outside archived block bound')
    lookup = {r['occurrence']:r for r in block}
    require(len(lookup)==len(block),'Duplicate occurrence')
    repeated = Counter(k[0] for k in lookup)
    block = [lookup[k] for k in sorted(lookup)]
    matrices = {v:{} for v in POLICIES}
    for a,b in combinations(block,2):
        ka,kb = a['occurrence'],b['occurrence']
        is_repeated = repeated[ka[0]]>1 or repeated[kb[0]]>1
        strict = compare(a,b,is_repeated)
        wide = compare(dict(a,team=a['team_broader']), dict(b,team=b['team_broader']), is_repeated)
        variants = strengthen(strict,wide,block,a,b,{w:n>1 for w,n in repeated.items()})
        for v,edge in variants.items():
            matrices[v][ka,kb]=edge
    return matrices


def choose(matrix, targets):
    options = defaultdict(list)
    for (a,b),e in matrix.items():
        if e['strength']:
            options[a].append(b)
            options[b].append(a)
    results = {}
    for k in targets:
        candidates = options[k]
        if not candidates or any(not matrix[tuple(sorted(pair))]['strength'] for pair in combinations(candidates,2)):
            results[k] = None
            continue
        def rank(other):
            evidence = matrix[tuple(sorted((k,other)))]
            return (-evidence['strength'],-len(evidence['shared_distinctive_collaborators']),other)
        candidate = min(candidates,key=rank)
        results[k] = dict(candidate=candidate, candidate_count=len(candidates),
                          **matrix[tuple(sorted((k,candidate)))])
    return results


def truth(a,b,labels,negative_groups):
    x,y = labels.get(a),labels.get(b)
    if not x or not y or {x['tier'],y['tier']} != {'independent'}:
        return 'unverified'
    if x['identity']==y['identity']:
        return 'verified_match'
    if frozenset((x['identity'],y['identity'])) in negative_groups:
        return 'verified_mismatch'
    return 'unverified'


def validation(panel, previous, public, hand):
    rows = read_extract(panel)
    labels = collect_labels(rows, previous, public, hand)
    negative_groups = {frozenset(x['identities']) for x in hand['negative_groups']}
    blocks = defaultdict(list)
    originals = {key(r):r for r in rows}
    for row,features in zip(rows,validation_input(rows),strict=True):
        blocks[row['block']].append(features)
    masked_targets = {k for k,label in labels.items() if label['tier']=='independent' and orcid(originals[k]['raw_orcid'])}
    natural_targets = {k for k,row in originals.items() if not norm(row['raw_orcid'])}
    positive_controls = set()
    negative_controls = set()
    hard_negative_controls = set()
    matrices = {}
    for name,b in sorted(blocks.items()):
        matrices[name]=block_decisions(b)
        for pair in matrices[name]['baseline']:
            label = truth(*pair,labels,negative_groups)
            if label == 'verified_match':
                positive_controls.add(pair)
            elif label == 'verified_mismatch':
                negative_controls.add(pair)
                edge = matrices[name]['broader_collaborator_frequency'][pair]
                if (edge['exact_affiliation_offsets'] or edge['phrase_affiliation_offsets'] or
                        edge['shared_distinctive_collaborators']):
                    hard_negative_controls.add(pair)

    summaries, proposals, control_details, unresolved_accounts = {}, [], [], []
    for policy in POLICIES:
        decisions = {}
        for name,features in sorted(blocks.items()):
            matrix = matrices[name][policy]
            decisions.update(choose(matrix,(r['occurrence'] for r in features)))
            for (a,b),edge in matrix.items():
                oa,ob = (orcid(originals[k]['raw_orcid']) for k in (a,b))
                if edge['strength'] and oa and ob and oa != ob and truth(a,b,labels,negative_groups) == 'unverified':
                    unresolved_accounts.append(dict(
                        policy=policy, pair=[a,b], dois=[doi_key(originals[k]['doi']) for k in (a,b)],
                        block=name, note='Different reported valid ORCIDs. Account relationship unverified.',
                        **edge,
                    ))
            for pair in sorted(positive_controls | negative_controls):
                if pair not in matrix:
                    continue
                edge = matrix[pair]
                control_details.append(dict(policy=policy,pair=pair,truth=truth(*pair,labels,negative_groups),**edge))
        groups = {}
        for cohort,targets in [('verified_masked',masked_targets),('missing_raw_orcid',natural_targets)]:
            counts=Counter()
            for k in sorted(targets):
                decision=decisions[k]
                if not decision:
                    counts['no_proposal']+=1
                    continue
                status=truth(k,decision['candidate'],labels,negative_groups)
                counts[status]+=1
                proposals.append(dict(policy=policy,cohort=cohort,query=k,
                                      query_doi=doi_key(originals[k]['doi']),
                                      candidate_doi=doi_key(originals[decision['candidate']]['doi']),
                                      validation=status,**decision))
            p=len(targets)-counts['no_proposal']
            scored=counts['verified_match']+counts['verified_mismatch']
            groups[cohort]=dict(targets=len(targets),proposals=p,coverage=p/len(targets) if targets else None,
                                verdicts=dict(counts),known_precision=counts['verified_match']/scored if scored else None,
                                scored=scored)
        pair_counts = Counter(x['truth'] for x in control_details if x['policy']==policy and x['strength'])
        summaries[policy]=dict(cohorts=groups,positive_pairs_passed=pair_counts['verified_match'],
                               negative_pairs_passed=pair_counts['verified_mismatch'],
                               unresolved_account_conflict_edges=sum(r['policy']==policy for r in unresolved_accounts))

    summary=dict(positions=len(rows),blocks=len(blocks),independently_labeled=sum(l['tier']=='independent' for l in labels.values()),
                 independent_identities=len({l['identity'] for l in labels.values() if l['tier']=='independent'}),
                 positive_controls=len(positive_controls),negative_controls=len(negative_controls),
                 negative_controls_with_affiliation_or_team_overlap=len(hard_negative_controls), rules=summaries,
                 feature_sha256=digest([[name,blocks[name]] for name in sorted(blocks)]),cloud_cost_usd=0)
    return summary,proposals,control_details,[dict(l,occurrence=k) for k,l in sorted(labels.items())],unresolved_accounts


def main():
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evidence',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    require(not args.output.exists(),'Choose a fresh output directory')
    public={k:read(args.evidence/f'{f}.json') for k,f in [
        ('frontiers','frontiers-byline-check'),('crossref','crossref-validation-check'),('orcid','orcid-works-check')]}
    previous=read(ROOT/'reports/missing-orcid-pilot-01/labels.json')
    outputs=validation(ROOT/'reports/pilot-01',previous,public,read(args.evidence/'hand-labels.json'))
    args.output.mkdir(parents=True)
    for name,value in zip(('summary','proposals','controls','labels','unresolved-account-edges'),outputs,strict=True):
        (args.output/f'{name}.json').write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(outputs[0],indent=2))


if __name__=='__main__':
    main()
