"""Reconcile and render the established-first paired pilot."""
from collections import Counter, defaultdict

from .established_retrieval import ROOT
from .established_retrieval_truth import inputs, position
from .extract import check
from .likely_match_scale_report import paper
from .publish_2026 import read
from .scope_reconciliation import save
from .seed_affiliation_review_html import e, external, item_list, write_report

BASE = 'unchanged_already_established'
ADDED = 'newly_established'
RULES = {
    'same_effective_orcid': 'The compatible names share the same effective ORCID on separate works.',
    'openalex_id_with_context': 'The compatible names share an OpenAlex author ID and an affiliation or distinctive coauthor on separate works.',
    'cross_id_context': 'The compatible names share a distinctive coauthor or specific affiliation supported across separate works in the established profile.',
}


def label(value):
    return value.replace('_',' ').capitalize()


def final_reason(c):
    if c['result'] == BASE:
        return c['control_explanation']
    if c['result'] == ADDED:
        return RULES[c['best']['rule']]
    return {
        'no_candidate':'No established profile was retrieved by the same-account, same-ID or contextual routes.',
        'insufficient_lead':'The leading established candidates were too close to choose a supported destination.',
        'shortlist_bound':'The comparison cap prevented an unambiguous choice among the remaining candidates.',
        'held_profile':'A historical hold marker on a compared profile caused the pilot to abstain.',
        'public_identity_conflict':'Independent public evidence found an identity conflict. Keep this proposal pending.',
        'insufficient_context':'The observed context was too sparse for an attachment across profiles.',
        'insufficient_name_alignment':'The observed name variants did not establish compatible authorship names.',
        'conflicting_effective_orcids':'The profiles contain distinct effective ORCIDs.',
        'same_paper_or_distinct_positions':'The source and destination contain overlapping publication records or distinct author positions on one work.',
        'incompatible_or_unconfirmed_history_names':'The complete profile name histories did not support the proposed merge.',
    }.get(c['result'],label(c['result']))


def candidate(ref, details, witnesses, evidence, title, reason=None):
    if not ref or not details:
        return ''
    recent = [evidence[position(p)] for p in (details['example'] or []) if position(p) in evidence]
    aff = list(dict.fromkeys(a for p in recent for a in p['affiliations']))
    selected = [evidence[position(w)] for w in witnesses if w and position(w) in evidence]
    selected = list({p['doi'] or p['w']:p for p in selected}.values())[:2]
    names = list(dict.fromkeys(p['raw_name'] for p in recent if p['raw_name'])) or details['names'] or []
    identifier = details['account']
    if identifier and len(identifier)==16 and '-' not in identifier:
        identifier = '-'.join(identifier[i:i+4] for i in range(0,16,4))
    orcid_label = external('https://orcid.org/'+identifier,identifier) if identifier else 'No effective ORCID'
    recent_html = ''.join(f'<li>{paper(p)}{item_list(p["affiliations"])}</li>' for p in recent)
    support_html = ''.join(paper(p) + item_list(p['affiliations']) for p in selected)
    reason_html = f'<p>{e(reason)}</p>' if reason else ''
    years = '–'.join(dict.fromkeys(str(y) for y in (details.get('first_year'),details.get('last_year')) if y))
    history_size = f'{int(details.get("established_bylines",details["n"])):,} established bylines'
    return (f'<section><h2>{e(title)}</h2><p>{e(" / ".join(names[:5]))} · {history_size} · {e(years)}</p>'
            f'<p><code>{e(ref)}</code></p><p>{orcid_label}</p>{reason_html}'
            f'<h3>Affiliations on the displayed works</h3>{item_list(aff)}'
            f'<h3>Last five works</h3><ol>{recent_html}</ol>'
            f'<h3>Supporting works</h3>{support_html}</section>')


def card(c, incoming, evidence, truth):
    if c['result'] == BASE:
        target = c['control_ref']
        witnesses = [c['control_witness']]
    else:
        target = c['best']['target'] if c['best'] else None
        witnesses = c['best']['witnesses'] if c['best'] else []
    reason = final_reason(c)
    status = {ADDED:'Newly established by the pilot', BASE:'Established under both methods'}.get(c['result'],label(c['result']))
    proposed = c['result'] in (ADDED,BASE)
    truth_line = f'<p>Independent evidence · {e(label(truth["verdict"]))}</p>' if truth else ''
    if truth:
        if truth.get('reason'):
            truth_line += f'<p>{e(label(truth["reason"]))}</p>'
        truth_line += ''.join(f'<p>{external(x,x)}</p>' for x in truth.get('sources',[]) if x.startswith('https://'))
    search = ' '.join((incoming['title'] or '',incoming['raw_name'] or '',c['source'],target or '',status,reason or '',
                       *incoming['affiliations']))
    return (f'<details class="case" data-search="{e(search.casefold())}"><summary>'
            f'<div><strong>{e(incoming["title"] or "Untitled work")}</strong><span>{e(incoming["raw_name"])} · {c["year"]}</span></div>'
            f'<div><strong>{e(status)}</strong></div></summary><div class="card-content">'
            f'<section><h2>Incoming authorship</h2>{paper(incoming)}'
            f'<p>{e(incoming["raw_name"])} · author position {c["k"]+1}</p>'
            f'<p>Raw ORCID · {e(incoming["raw_orcid"] or "None")}<br>Version · {e(c["ts"])}</p>'
            f'<p>Original profile · <code>{e(c["source"])}</code></p><h3>Raw affiliation</h3>{item_list(incoming["affiliations"])}</section>'
            + candidate(target,c['profile'],witnesses,evidence,'Established profile' if proposed else 'Leading candidate')
            + (candidate(c['runner']['target'],c['runner_profile'],c['runner']['witnesses'],evidence,
                         'Second candidate',label(c['runner']['verdict'])) if not proposed and c['runner'] else '')
            + f'<section class="evidence"><h2>Decision and evidence</h2><p>{e(reason)}</p>'
              f'<p>Unchanged rules · {e(label(c["control_state"]))}</p>'
              f'<p>Established candidates retrieved · {c["candidate_count"]:,}</p>{truth_line}</section></div></details>')


def sample_rows(cases, accepted, evidence):
    strata = defaultdict(list)
    for row in cases:
        if ((row['result'] in (BASE,ADDED)) == accepted and position(row) in evidence):
            strata[row['result'],row['period'],row['account_stratum']].append(row)
    for group in strata.values():
        group.sort(key=lambda c:(c['sample_rank'], c['w'], c['k']))
    keys = sorted(strata,key=lambda key:(key[0]!=ADDED,key))
    return [strata[k][i] for i in range(max(map(len,strata.values()),default=0)) for k in keys
            if i<len(strata[k])][:100]


def precision(rows, truth):
    counts = Counter(truth[position(c)]['verdict'] for c in rows)
    correct = counts['verified_match']
    wrong = counts['verified_mismatch']
    n = len(rows)
    check(correct+wrong+counts['unverified']==n,'Missing independent validation outcome')
    return dict(proposals=n,verified_matches=correct,verified_mismatches=wrong,unverified=counts['unverified'],
                verified_subset_precision=correct/(correct+wrong) if correct+wrong else None,
                identification_bounds=[correct/n,(n-wrong)/n] if n else None)


def main():
    cases,evidence = inputs()
    truth = {tuple(r['key']):r for r in read(ROOT/'independent-truth.json')}
    frame = read(ROOT/'results/12frame.json')
    check(len(cases)==len({position(c) for c in cases})==sum(int(h['sampled']) for h in frame)==1000,
          'Sample is missing or has duplicate positions')
    control = [c for c in cases if c['result']==BASE]
    added = [c for c in cases if c['result']==ADDED]
    check(len(control)==sum(int(h['control_additions']) for h in frame) and
          len(truth)==len(control)+len(added),'Control results or verification frame differs')
    audit = {k:int(v) for k,v in read(ROOT/'results/28decision_audit.json')[0].items()}
    check(audit == dict(positions=len(cases),unique_positions=len(cases),added=len(added),
                        invalid_additions=0,invalid_controls=0),'Decision audit differs from the paired sample')
    check(all(final_reason(c) and position(c) in evidence for c in control+added),
          'An accepted case lacks final explanation or raw review evidence')
    counts = Counter(c['result'] for c in cases)
    weighted_base,weighted_added = 0,0
    population = sum(int(h['population']) for h in frame)
    check(population==77463475 and not any(int(h['held']) for h in frame),'Unexpected validation frame')
    strata = []
    for h in frame:
        cohort = [c for c in cases if c['period']==h['period'] and c['account_stratum']==h['account_stratum']]
        check(len(cohort)==int(h['sampled'])==int(h['distinct_positions']),'Stratum did not reconcile')
        w = int(h['population'])/len(cohort)/population
        baseline = sum(c['result']==BASE for c in cohort)
        incremental = sum(c['result']==ADDED for c in cohort)
        weighted_base += w*baseline
        weighted_added += w*incremental
        strata.append(dict(**h, additional=incremental, treatment=baseline+incremental))
    cost = read(ROOT/'cost-summary.json')
    summary = dict(sample=len(cases),population=population,unchanged_newly_established=len(control),
                   pilot_newly_established=len(control)+len(added),additional_newly_established=len(added),
                   additional_by_rule=dict(Counter(c['best']['rule'] for c in added)),
                   additional_without_usable_orcid=sum(c['account'] is None for c in added),
                   design_weighted_rates=dict(control=weighted_base,treatment=weighted_base+weighted_added,incremental=weighted_added),
                   strata=strata,decision_counts=dict(counts),audit=audit,
                   precision=dict(control=precision(control,truth),treatment=precision(control+added,truth),
                                  additional=precision(added,truth),
                                  additional_without_usable_orcid=precision([c for c in added if c['account'] is None],truth)),
                   distinct_additional_targets=len({c['best']['target'] for c in added}),cost=cost,published=False)
    save(ROOT/'summary.json',summary)
    reports = {}
    for flag,name,title,total in (
        (True,'profile-additions.html','Proposed additions to established profiles',len(control)+len(added)),
        (False,'retained-or-rejected.html','Retained bylines and declined proposals',len(cases)-len(control)-len(added)),
    ):
        selected = sample_rows(cases,flag,evidence)
        desc = (f'{total:,} sample decisions. Showing {len(selected):,} cases selected by outcome, publication era and '
                'ORCID availability. Up to two candidates are shown when a proposal is declined.')
        write_report(ROOT/name,title,desc,[card(c,evidence[position(c)],evidence,truth.get(position(c))) for c in selected])
        reports[name] = dict(total=total,examples=len(selected))
    save(ROOT/'review-reports.json',dict(reports=reports,decision_counts=dict(counts),cost=cost))
    print({k:summary[k] for k in ('unchanged_newly_established','pilot_newly_established','additional_by_rule',
                                 'additional_without_usable_orcid','precision','cost')},flush=True)


if __name__ == '__main__':
    main()
