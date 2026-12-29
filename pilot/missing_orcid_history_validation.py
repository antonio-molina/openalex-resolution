"""Replay cross-ID history retrieval on archived raw evidence and render review reports."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from .missing_orcid_history import HistoryIndex, POLICY
from .seed_affiliation_review_html import e, external, item_list, paper_line, write_report


def read(path):
    return json.loads(path.read_text())


def evaluate(panel, labels):
    histories = defaultdict(dict)
    for case in panel:
        for candidate in case['candidates']:
            for peer in candidate['peers']:
                key = peer['id'], peer['ts'], int(peer['k'])
                if histories[candidate['ref']].setdefault(key, peer) != peer:
                    raise ValueError(f'Conflicting archived evidence for {key}')
    # The archive extracted comparison histories from grouped profile references.
    # This fixture does not certify their state in a later release.
    index = HistoryIndex([dict(profile_ref=ref, state='established', works=list(peers.values()))
                          for ref, peers in sorted(histories.items())])
    by_case = {case['case_id']: case for case in panel}
    truth = {(row['case_id'], by_case[row['case_id']]['candidates'][row['ordinal']]['ref']): row['verdict']
             for row in labels}
    truth_inventory = defaultdict(Counter)
    for (case_id, _), verdict in truth.items():
        truth_inventory[case_id][verdict] += 1
    results = []
    summary = defaultdict(Counter)
    for case in panel:
        if case['lifecycle'] == 'unresolved':
            cohort = 'genuine_missing_orcid' if not case['has_orcid'] else 'usable_orcid_control'
        elif case['lifecycle'] == 'held':
            cohort = 'preserved_hold'
        else:
            cohort = 'masked_orcid_control'
        target = dict(case['target'], hold=case['lifecycle'] == 'held')
        if cohort == 'masked_orcid_control':
            target['effective_orcid'] = None
        result = index.decide(target)
        original = {candidate['ref'] for candidate in case['candidates']}
        extra = sorted({row['profile_ref'] for row in result['ranked']} - original)
        result.update(case_id=case['case_id'], cohort=cohort, extra_retrievals=extra)
        counts = summary[cohort]
        counts['tested'] += 1
        for verdict, count in truth_inventory[case['case_id']].items():
            counts['available_label_' + verdict] += count
        counts[result['reason']] += 1
        if original:
            counts['with_original_candidates'] += 1
        if result['ranked']:
            counts['with_retrieved_candidates'] += 1
        if extra:
            counts['with_new_candidates'] += 1
        if result['action'] == 'propose_attachment':
            label = truth.get((case['case_id'], result['profile_ref']), 'unverified')
            counts['proposed'] += 1
            counts['proposal_' + label] += 1
            result['archived_label'] = label
        results.append(result)
    return results, dict(policy=POLICY, profiles=len(histories),
                         history_bylines=sum(map(len, histories.values())), cohorts=summary,
                         cloud_queries=0, external_requests=0, ai_calls=0, new_cloud_cost_usd=0)


def render(result):
    byline = result['byline']
    candidates = []
    displayed = sorted(result['ranked'], key=lambda row: row['profile_ref'] != result['profile_ref'])[:5]
    for row in displayed:
        components = [f"{key.replace('_', ' ')} {value}" for key, value in row['components'].items()]
        witnesses = []
        for publication in row['evidence']:
            for witness in publication:
                work = witness['work']
                details = [work['raw_name'], work['publication_date'], work['title'], work['work_id'],
                           *work['raw_affiliations'], *witness['shared_institutions'], *witness['shared_coauthors']]
                witnesses.append(' · '.join(str(value) for value in details if value))
        summary = row.get('profile_summary')
        profile = ''
        if summary:
            recent = ''.join(f'<li>{paper_line(work)}</li>' for work in summary['recent'])
            profile = (f"<p>{summary['works']} distinct works · {e('–'.join(map(str, summary['years'])))} · "
                       f"{e(', '.join(summary['orcids']) or 'No recorded ORCID')}</p>"
                       f"<p>{e(' · '.join(summary['names']))}</p>{item_list(summary['affiliations'])}"
                       f'<details><summary>Recent works</summary><ol>{recent}</ol></details>')
        candidates.append(f"<li><strong>{e(row['profile_ref'])}</strong> · {row['score']} points · "
                          f"{row['independent_publications']} separate publications "
                          f"{e(row['blocking_reason'] or '')}{profile}{item_list(components)}"
                          f"{item_list(witnesses)}</li>")
    explanation = result.get('explanation') or result['reason'].replace('_', ' ')
    label = result.get('archived_label', '').replace('_', ' ')
    verification = ''
    if result.get('verification_reasons'):
        explanations = [reason.replace('_', ' ') for reason in result['verification_reasons']]
        sources = [external(url, url) for url in result.get('verification_sources', [])[:6]
                   if url.startswith('https://')]
        verification = f"<h3>Independent verification</h3>{item_list(explanations)}<p>{' · '.join(sources)}</p>"
    search = json.dumps([byline, result['cohort'], explanation, result['profile_ref']], ensure_ascii=False)
    candidate_list = (f'<p>{len(result["ranked"])} candidates scored. Showing up to five.</p>'
                      f'<ul>{"".join(candidates)}</ul>' if candidates else '<p>No candidate was scored.</p>')
    retained = (f'<p>Published reference · {e(result["retained_ref"])}</p>' if 'retained_ref' in result else '')
    return (f'<details class="case" data-search="{e(search.casefold())}">'
            f'<summary><div><strong>{e(byline["title"])}</strong><span>{e(byline["raw_name"])}</span></div>'
            f'<div><span>{e(result["action"].replace("_", " "))}</span><strong>{e(result["profile_ref"])}</strong>'
            f'</div></summary><div class="card-content"><section><h2>Incoming work</h2>'
            f'<p>{e(byline["work_id"])} · {e(byline["publication_date"])} · position {byline["author_offset"] + 1}</p>'
            f'{item_list(byline["raw_affiliations"])}{retained}<p>{e(explanation)}</p><p>{e(label)}</p>'
            f'{verification}</section>'
            f'<section><h2>Candidate evidence</h2>{candidate_list}</section></div></details>')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    results, summary = evaluate(read(args.archive / 'frozen-panel.json'),
                                read(args.archive / 'independent-labels.json'))
    (args.output / 'decisions.json').write_text(json.dumps(results, ensure_ascii=False, indent=2) + '\n')
    (args.output / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    description = 'Read-only replay on archived candidate histories. No changes were applied to the catalog.'
    write_report(args.output / 'profile-additions.html', 'Proposed profile additions', description,
                 [render(row) for row in results if row['action'] == 'propose_attachment'])
    write_report(args.output / 'retained-or-rejected.html', 'Retained or rejected bylines', description,
                 [render(row) for row in results if row['action'] == 'defer'])


if __name__ == '__main__':
    main()
