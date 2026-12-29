"""Measure pair-policy trade-offs on the frozen authorship panel without cloud calls."""
from collections import Counter, defaultdict
from itertools import combinations
import os
from pathlib import Path

from .compatible_names import compare
from .evidence import key, norm, orcid, read_extract
from .missing_orcid import blind, pair_evidence
from .missing_orcid_validation import truth
from .publish_2026 import digest, read
from .scope_reconciliation import save

REPORTS = Path('reports')
OUTPUT = REPORTS/'provisional-seed-study-01'
PANEL = REPORTS/'pilot-01'
LABELS = REPORTS/'missing-orcid-validation-02/labels.json'
NEGATIVES = REPORTS/'missing-orcid-validation-evidence/hand-labels.json'
POLICIES = (
    'strict_context_comparator', 'compatible_name_strict_context',
    'affiliation_or_distinctive_collaborator', 'affiliation_collaborator_or_exact_topic',
    'name_only_stress_test',
)


def evaluate():
    rows = read_extract(PANEL)
    labels = {tuple(label['occurrence']):label for label in read(LABELS)}
    negative_identities = {frozenset(group['identities']) for group in read(NEGATIVES)['negative_groups']}
    features = {key(row):blind(row) for row in rows}
    by_seed = defaultdict(list)
    for row in rows:
        if row['seed']:
            by_seed[row['seed']].append(row)
    by_name_work = Counter((row['block'],row['id']) for row in rows if row['block'])
    blank = {key(row) for row in rows if not norm(row['raw_orcid'])}
    masked = {key(row) for row in rows if orcid(row['raw_orcid'])
              and labels.get(key(row),{}).get('tier')=='independent'}
    eligible = Counter()
    potential = {name:Counter() for name in POLICIES}
    accounts = Counter()
    witnesses = {name:set() for name in POLICIES}
    context = Counter()
    for block in by_seed.values():
        by_work = Counter(row['id'] for row in block)
        for a,b in combinations(block,2):
            ka,kb = key(a),key(b)
            fa,fb = features[ka],features[kb]
            verdict = truth(ka,kb,labels,negative_identities)
            eligible['before_guards'] += 1
            if (a['id']==b['id'] or (fa['doi'] and fa['doi']==fb['doi'])
                    or any(by_work[r['id']]>1 or by_name_work[r['block'],r['id']]>1 for r in (a,b))):
                eligible['same_work_doi_or_repeated_byline'] += 1
                continue
            eligible['guarded_pair_truth_'+verdict] += 1
            name, _ = compare(a['raw_name'],b['raw_name'])
            eligible['name_'+name] += 1
            if name!='compatible':
                continue
            proof = pair_evidence(fa,fb)
            exact_aff = bool(proof['exact_affiliation_offsets'])
            aff = exact_aff or bool(proof['phrase_affiliation_offsets'])
            team = bool(proof['shared_distinctive_collaborators'])
            topic = bool(a['topic'] and a['topic']==b['topic'])
            exact = norm(a['raw_name'])==norm(b['raw_name'])
            both_checked_orcids = {token for r in (a,b) if (token:=orcid(r['raw_orcid']))}
            context['no_observed_positive_context'] += not (aff or team or topic)
            for policy, passed in zip(POLICIES,(exact and exact_aff and topic,exact_aff and topic,
                                       aff or team,aff or team or topic,True),strict=True):
                if passed:
                    potential[policy][verdict] += 1
                    witnesses[policy].update((ka,kb))
                    accounts[policy] += len(both_checked_orcids)>1
    return dict(panel_bylines=len(rows),seeds_with_multiple_panel_bylines=sum(len(b)>1 for b in by_seed.values()),
                blank_raw_orcid_bylines=len(blank),masked_verified_bylines=len(masked),
                pair_inventory=dict(eligible),contexts=dict(context),cloud_usd=0,ai_calls=0,
                policies={name:dict(passing_pairs=sum(potential[name].values()),
                  independent_match=potential[name]['verified_match'],
                  independent_mismatch=potential[name]['verified_mismatch'],
                  unverified=potential[name]['unverified'],
                  passing_pairs_with_distinct_valid_raw_orcids=accounts[name],
                  blank_bylines_with_at_least_one_passing_pair=len(witnesses[name]&blank),
                  masked_bylines_with_at_least_one_passing_pair=len(witnesses[name]&masked))
                  for name in POLICIES})


if __name__=='__main__':
    os.umask(0o077)
    OUTPUT.mkdir(mode=0o700,parents=True,exist_ok=True)
    inputs = [LABELS,NEGATIVES,*sorted((PANEL/'results').glob('*.json')),Path(__file__)]
    save(OUTPUT/'inputs.json',{str(path):digest(path) for path in inputs})
    summary = evaluate()
    save(OUTPUT/'summary.json',summary)
    print(summary)
