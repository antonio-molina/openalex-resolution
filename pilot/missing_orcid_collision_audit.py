"""Replay a publisher-verified name collision using the frozen missing-ORCID scorer."""
import argparse
import json
from pathlib import Path

from .evidence import norm, orcid, require
from .missing_orcid_validation import block_decisions, choose, validation_input
from .rules import RARE

FOCAL_NAME = 'jing zhang'
LABELS = {
    '10.3748/wjg.v28.i3.365': {2: '0000-0003-4992-1831', 4: '0000-0003-0083-3865'},
    '10.1002/advs.77677': {4: '0000-0003-0083-3865', 18: '0000-0003-4992-1831'},
    '10.4251/wjgo.v16.i11.4424': {8: '0000-0003-4992-1831'},
    '10.4251/wjgo.v18.i1.110102': {4: '0000-0003-4992-1831'},
    '10.1007/s00464-025-12563-x': {7: '0000-0003-4992-1831'},
    '10.1007/s00464-026-12749-x': {4: '0000-0003-4992-1831'},
}


def records(receipts, eligible_names):
    articles = {a['doi']: a for q in receipts for a in q['articles'] if a['doi'] in LABELS}
    require(articles.keys() == LABELS.keys(), 'Missing evidence article')
    rows, truth = [], {}
    for doi, article in articles.items():
        labels = LABELS[doi]
        authors = article['authors']
        names = [norm(f"{a['first']} {a['last']}") for a in authors]
        require(set(labels) == {i for i, name in enumerate(names, 1) if name == FOCAL_NAME},
                f'Byline does not match the reviewed positions for {doi}')
        for position, account in labels.items():
            author = authors[position - 1]
            deposited = author['ids']
            require(not deposited or deposited == {'type': 'ORCID', 'value': account},
                    f'Indexed and reviewed account differ for {doi} position {position}')
            require(orcid(account) is not None, 'Invalid reviewed ORCID checksum')
            team = [dict(block=name, frequency=RARE) for name in names
                    if name != FOCAL_NAME and name in eligible_names]
            # Publisher offset and date identify the test row. No works_raw version is implied.
            row = dict(id=doi, ts=article['date'], k=position - 1, doi=doi, raw_name=names[position - 1],
                       raw_affiliations=author['affiliations'], collaborators=team,
                       version_flags=[], kind='article', flag=False, n=len(authors))
            rows.append(row)
            truth[doi, row['ts'], row['k']] = account
    return validation_input(rows), truth


def replay(block, truth):
    results = {}
    for variant, matrix in block_decisions(block).items():
        if variant not in ('baseline', 'one_fewer_collaborator'):
            continue
        selected = choose(matrix, [r['occurrence'] for r in block])
        proposed = {tuple(sorted((target, decision['candidate']))) for target, decision in selected.items()
                    if decision is not None}
        edges = [dict(left=a, right=b, same_work=a[0] == b[0], same_person=truth[a] == truth[b],
                      proposed=(a, b) in proposed, **edge)
                 for (a, b), edge in matrix.items()]
        cross_work = [edge for edge in edges if not edge['same_work']]
        negatives = [edge for edge in cross_work if not edge['same_person']]
        positives = [edge for edge in cross_work if edge['same_person']]
        tp = sum(edge['proposed'] for edge in positives)
        fp = sum(edge['proposed'] for edge in negatives)
        results[variant] = dict(cross_work_positives=len(positives), cross_work_negatives=len(negatives),
                                positive_pairs_proposed=tp, negative_pairs_proposed=fp,
                                precision=tp / (tp + fp) if tp + fp else None, edges=edges)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('receipts', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    receipts = json.loads(args.receipts.read_text())
    block, truth = records(receipts, set())
    literal_names = {norm(f"{a['first']} {a['last']}") for q in receipts for paper in q['articles']
                     if paper['doi'] in LABELS for a in paper['authors']}
    bound, _ = records(receipts, literal_names)
    # Isolate a published negative under an explicit hypothetical byline loss and rarity.
    stress_block, _ = records(receipts, {'shi-gang ding'})
    kept = {('10.3748/wjg.v28.i3.365', 3), ('10.4251/wjgo.v18.i1.110102', 3)}
    window = [row for row in stress_block
              if (row['occurrence'][0], row['occurrence'][2]) in kept]
    require(len(window) == len(kept), 'Missing stress-test endpoint')
    observed = replay(block, truth)
    optimistic = replay(bound, truth)
    stress = replay(window, truth)
    data = dict(truth=[dict(occurrence=row, publisher_orcid=account) for row, account in sorted(truth.items())],
                complete_no_verified_frequencies=observed, complete_all_literal_names_assumed_eligible=optimistic,
                counterfactual_missing_companion_and_one_eligible_collaborator=stress)
    args.output.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n')


if __name__ == '__main__':
    main()
