"""Small offline name/team/affiliation benchmark with truth held out of scoring."""
import argparse
from collections import Counter, defaultdict
from itertools import combinations
import json
import os
from pathlib import Path
import re

from .authorship_review_cases import digest, doi_key, read
from .evidence import key, norm, orcid, read_extract, require, yes
from .rules import MAX_BLOCK, RARE, TEAM_LIMIT, full_name

POLICY = 'missing-orcid-raw-evidence-v1'
ROOT = Path(__file__).resolve().parents[1]
# Include blocks with different levels of name ambiguity and missing evidence.
BLOCKS = ('adi cohen', 'david lewis', 'guy handley', 'jiyu li', 'yuecheng zhang',
          'ilya timofeyev', 'xin xia')
MASKED_BLOCKS = frozenset(('ilya timofeyev', 'xin xia'))


def affiliation_words(raw):
    return tuple(re.findall(r'[^\W\d_]+', re.sub(r'[\w.+-]+@[\w.-]+', '', norm(raw))))


def blind(row):
    """Only verbatim name/affiliation and raw-byline-derived team features enter the scorer."""
    team = {p['block'] for p in row['collaborators']
            if p['block'] and full_name(p['block']) and int(p['frequency']) <= RARE}
    affs = [affiliation_words(a) for a in row['raw_affiliations']]
    flags = set(row['version_flags']) & {'earlier_sensitive', 'bibliography_changed', 'affiliation_review'}
    if row['kind'] == 'retraction' or yes(row['flag']):
        flags.add('sensitive')
    return dict(occurrence=key(row), doi=doi_key(row['doi']), name=norm(row['raw_name']),
                affiliations=affs, team=sorted(team) if int(row['n']) <= TEAM_LIMIT else [],
                guard_flags=sorted(flags))


def pair_evidence(left, right):
    affiliate_exact, affiliate_phrase = [], []
    for i, a in enumerate(left['affiliations']):
        for j, b in enumerate(right['affiliations']):
            if len(a) >= 4 and a == b:
                affiliate_exact.append([i, j])
            else:
                phrases = {a[k:k+5] for k in range(len(a)-4)}
                if any(b[k:k+5] in phrases for k in range(len(b)-4)):
                    affiliate_phrase.append([i, j])
    team = sorted(set(left['team']) & set(right['team']))
    return dict(exact_affiliation_offsets=affiliate_exact, phrase_affiliation_offsets=affiliate_phrase,
                shared_distinctive_collaborators=team)


def compare(left, right, repeated):
    evidence = pair_evidence(left, right)
    team_count = len(evidence['shared_distinctive_collaborators'])
    if left['occurrence'][0] == right['occurrence'][0] or left['doi'] and left['doi'] == right['doi']:
        code = 'same_work_or_doi'
    elif left['guard_flags'] or right['guard_flags'] or repeated:
        code = 'protected_occurrence'
    elif left['name'] != right['name'] or not full_name(left['name']):
        code = 'insufficient_name'
    elif team_count >= 2 and evidence['exact_affiliation_offsets']:
        code = 'exact_raw_affiliation_and_team'
    elif team_count >= 3 and evidence['phrase_affiliation_offsets']:
        code = 'shared_raw_affiliation_phrase_and_team'
    else:
        code = 'insufficient_raw_corroboration'
    strength = {'exact_raw_affiliation_and_team': 2, 'shared_raw_affiliation_phrase_and_team': 1}.get(code, 0)
    return dict(rule=code, strength=strength, **evidence)


def propose(block):
    require(0 < len(block) <= MAX_BLOCK, 'Unexpected block size')
    index = {x['occurrence']: x for x in block}
    require(len(index) == len(block), 'Duplicate authorship')
    repeated = Counter(k[0] for k in index)
    matrix = {}
    neighbors = defaultdict(list)
    for a, b in combinations(sorted(index), 2):
        pair = compare(index[a], index[b], repeated[a[0]] > 1 or repeated[b[0]] > 1)
        matrix[a, b] = pair
        if pair['strength']:
            neighbors[a].append(b)
            neighbors[b].append(a)
    proposals = {}
    for key in sorted(index):
        candidates = neighbors[key]
        if not candidates:
            proposals[key] = dict(outcome='unresolved', reason='no_candidate_passed_raw_corroboration',
                                  candidate_count=0)
        elif any(not matrix[tuple(sorted(pair))]['strength'] for pair in combinations(candidates, 2)):
            proposals[key] = dict(outcome='unresolved', reason='candidate_set_lacks_whole_group_support',
                                  candidate_count=len(candidates))
        else:
            def rank(other):
                edge = matrix[tuple(sorted((key, other)))]
                return -edge['strength'], -len(edge['shared_distinctive_collaborators']), other
            selected = min(candidates, key=rank)
            support = matrix[tuple(sorted((key, selected)))]
            reason = ('The normalized names agree. The bylines share ' +
                      ('a normalized raw affiliation' if support['exact_affiliation_offsets']
                       else 'a five-word phrase in their raw affiliations') +
                      f' and {len(support["shared_distinctive_collaborators"])} distinctive collaborator names.')
            proposals[key] = dict(outcome='proposed', candidate=selected, candidate_count=len(candidates),
                                  reason=reason, support=support)
    return proposals


def score(decision, occurrence, labels):
    if decision['outcome'] != 'proposed':
        return 'no_proposal'
    a, b = labels.get(occurrence), labels.get(tuple(decision['candidate']))
    if not a or not b:
        return 'unverified'
    if a['identity'] == b['identity']:
        if a['tier'] == b['tier'] == 'independent':
            return 'verified_match'
        return 'publisher_supported_match'
    if a['tier'] == b['tier'] == 'independent':
        return 'verified_mismatch'
    return 'unverified'


def run(panel, labels):
    rows = [r for r in read_extract(panel) if r['block'] in BLOCKS]
    label_index, anchor_keys = {}, set()
    for entry in labels:
        hits = [r for r in rows if r['block'] == entry['block'] and doi_key(r['doi']) == entry['doi']]
        require(len(hits) == 1, 'External label does not resolve to one archived byline')
        k = key(hits[0])
        require(k not in label_index, 'Duplicate label for occurrence')
        label_index[k] = entry
        if entry.get('masked_target'):
            require(entry['tier'] == 'independent' and orcid(hits[0]['raw_orcid']),
                    'Masked targets need independent evidence and a valid raw ORCID')
            anchor_keys.add(k)
    inputs, proposals = {}, {}
    for block in BLOCKS:
        blinded = [blind(r) for r in rows if r['block'] == block]
        inputs[block] = blinded
        output = propose(blinded)
        require(propose(list(reversed(blinded))) == output, 'Blinded replay changed the proposal')
        proposals.update(output)

    by_key = {key(r): r for r in rows}
    evaluated = []
    for row in rows:
        k = key(row)
        if k in anchor_keys:
            cohort = 'masked_verified'
        elif row['block'] not in MASKED_BLOCKS and not norm(row['raw_orcid']):
            cohort = 'missing_raw_orcid'
        else:
            continue
        decision = proposals[k]
        other = by_key[tuple(decision['candidate'])] if decision['outcome'] == 'proposed' else None
        evaluated.append(dict(cohort=cohort, query=k, raw_name=row['raw_name'], doi=doi_key(row['doi']),
                              candidate_doi=doi_key(other['doi']) if other else None,
                              candidate_raw_orcid_present=bool(norm(other['raw_orcid'])) if other else None,
                              verdict=score(decision, k, label_index), **decision))
    summary = {}
    for cohort in ('masked_verified', 'missing_raw_orcid'):
        subset = [r for r in evaluated if r['cohort'] == cohort]
        counts = Counter(r['verdict'] for r in subset)
        proposed = sum(r['outcome'] == 'proposed' for r in subset)
        independently_scored = counts['verified_match'] + counts['verified_mismatch']
        summary[cohort] = dict(
            targets=len(subset), proposals=proposed, coverage=proposed/len(subset) if subset else None,
            verdicts=dict(counts), independently_scored=independently_scored,
            independent_precision=counts['verified_match']/independently_scored if independently_scored else None,
            precision_bounds=[counts['verified_match']/proposed,
                              (proposed-counts['verified_mismatch'])/proposed] if proposed else None,
            distinct_proposed_pairs=len({tuple(sorted((r['query'], r['candidate']))) for r in subset
                                         if r['outcome']=='proposed'}))
    return dict(policy=POLICY, feature_digest=digest(inputs), blocks={b:len(x) for b,x in inputs.items()},
                cloud_cost_usd=0, reordered_replay_equal=True, cohorts=summary), evaluated


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--labels', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    require(not args.output.exists(), 'Choose a fresh output directory')
    labels = read(args.labels)
    summary, evaluated = run(ROOT/'reports/pilot-01', labels)
    args.output.mkdir(parents=True)
    for name,value in [('summary',summary), ('evidence',evaluated), ('labels',labels)]:
        (args.output/f'{name}.json').write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(summary,indent=2))


if __name__ == '__main__':
    main()
