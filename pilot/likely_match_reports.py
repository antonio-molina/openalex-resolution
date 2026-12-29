"""Render the two private review reports and reconcile their counts with the overlay."""
from collections import Counter, defaultdict
from html import escape

from .extract import check
from .likely_match_extract import ROOT
from .likely_match_score import records
from .publish_2026 import read
from .scope_reconciliation import save
from .seed_affiliation_review_html import e, item_list, paper_line, write_report

OUTCOMES={
    'proposed':'Proposed profile addition',
    'hold_cleared_in_place':'Hold lifted, existing assignment supported',
    'retained':'No merge proposed',
    'split_to_provisional':'Separate provisional assignment',
    'covered_by_other_draft_move':'Covered by another decision',
}


def paper(row):
    return paper_line(dict(work_id=f'https://openalex.org/W{row["w"]}',title=row['title'],
                           doi=row['doi'],publication_date=row['published']))


def summary_panel(ref, profiles, history):
    p=profiles[ref]
    ranked=sorted(history[ref],key=lambda r:(r['published'] or '',r['w']),reverse=True)
    by_paper={}
    for row in ranked:
        by_paper.setdefault(row['paper'],row)
    recent=list(by_paper.values())[:5]
    names=' / '.join(dict.fromkeys(r['raw_name'] for r in ranked if r['raw_name']))
    affs=sorted({a for r in ranked for a in r['affiliations']})
    account=' / '.join(p['accounts'] or []) or 'No usable effective ORCID'
    return (f'<p><strong>{e(names[:240] or "No raw name captured")}</strong> · {e(account)} · '
            f'{int(p["size"]):,} bylines · {e(p["state"])}</p><p><code>{e(ref)}</code></p>'
            '<h3>Raw affiliations in the sampled history</h3>'+item_list(affs[:16])
            +'<h3>Five most recent publications in the sampled history</h3><ol>'
            +''.join(f'<li>{paper(r)}</li>' for r in recent)+'</ol>')


def card(case,profiles,history,truth,extras):
    f=case['focal']
    outcome=OUTCOMES[case['outcome']]
    why=case['explanation']
    winner=case.get('winner')
    name=f['raw_name'] or 'No raw author name'
    options=sorted(case['options'],key=lambda x:(-x.get('rank',0),x['ref']))
    comparisons=''
    for option in options[:5]:
        evidence=option.get('evidence')
        details=summary_panel(option['ref'],profiles,history)
        if evidence:
            signals=', '.join(f'{k.replace("_"," ")} {n}' for k,n in evidence['points'].items() if n)
            details+=f'<h3>Supporting publication</h3>{paper(evidence["witness"])}<p>{e(signals)}</p>'
        comparisons+=f'<details><summary>{e(option["reason"].replace("_"," "))} · {e(option["ref"])}</summary>{details}</details>'
    validation=truth.get(case['id'],{}).get('verdict','No independent label')
    best=(summary_panel(winner['ref'],profiles,history) if winner and case['outcome']=='proposed' else '')
    rival_items=[r for r in case.get('extras',[]) if (case['id'],r['ref']) in extras]
    rivals=item_list([ref['ref']+' · '+truth.get(case['id']+'#'+ref['ref'],{}).get('verdict','outside validation sample')
                      for ref in rival_items]) if rival_items else ''
    historical=case['prior']['reason_code'] if case['hold_unblocked'] else None
    hold=f'<p>Previous hold reason · {e(historical)}</p>' if historical else ''
    search=' '.join((name,f['title'] or '',outcome,why,validation,f['ref'],*(f['affiliations'] or [])))
    return (f'<details class="case" data-search="{escape(search.casefold(),quote=True)}"><summary>'
            f'<div><strong>{e(name)}</strong><span>{e(f["title"])} · {e(f["year"])}</span></div>'
            f'<div><strong>{e(outcome)}</strong></div></summary><div class="card-content">'
            f'<section><h2>Incoming authorship</h2>{paper(f)}<p>{e(name)} · author position {int(f["k"])+1}</p>'
            f'<p>Raw ORCID · {e(f["raw_orcid"] or "None")}<br>Version · {e(f["ts"])}</p>'
            f'<p><code>{e(f["ref"])}</code></p>{hold}<h3>Raw affiliation</h3>{item_list(f["affiliations"])}</section>'
            f'<section><h2>Draft decision</h2><p>{e(why)}</p><p>Independent evidence · {e(validation.replace("_"," "))}</p>'
            f'{best}{("<h3>Additional fragments joined</h3>"+rivals) if rivals else ""}</section>'
            f'<section class="evidence"><h2>Candidate comparisons</h2>'
            f'<p>{case["candidate_count"]:,} retrieved references. Showing up to five of the shortlisted comparisons.</p>'
            f'{comparisons or "<p>No candidate profile was shortlisted.</p>"}</section></div></details>')


def render():
    metrics=read(ROOT/'pilot-metrics.json')
    cost=read(ROOT/'final-cost-summary.json')
    audits=read(ROOT/'overlay-audit.json')
    validation=read(ROOT/'validation-summary.json')
    frame=read(ROOT/'sampling-frame.json')
    truth=read(ROOT/'independent-truth.json')['proposals']
    overlay=read(ROOT/'assignment-overlay.json')
    extras={(r['case'],r['old_ref']) for r in overlay if r['old_ref']!=r['new_ref']}
    decisions=[r for r in read(ROOT/'decisions.json') if r['stratum']!='masked_control']
    profiles={r['ref']:r for r in records('20profiles')}
    history=defaultdict(list)
    for row in records('19details'):
        history[row['ref']].append(row)
    index={}
    for accept,name,title in (
        (True,'profile-additions.html','Proposed profile additions and merges'),
        (False,'retained-or-rejected.html','Retained, separate or rejected cases'),
    ):
        all_cases=[r for r in decisions if (r['outcome']=='proposed')==accept]
        shown=sorted(all_cases,key=lambda r:(r['stratum'],r['id']))[:100]
        desc=(f'{len(all_cases):,} outcomes across the selected pilot strata. '
              f'The report shows {len(shown):,} examples, ordered by stratum and stable case ID. '
              'Candidate histories show only captured evidence. No draft assignment was published.')
        write_report(ROOT/name,title,desc,[card(d,profiles,history,truth,extras) for d in shown])
        index[name]=dict(total=len(all_cases),examples=len(shown),outcomes=dict(Counter(d['outcome'] for d in all_cases)))
    check(sum(v['total'] for v in index.values())==metrics['corpus_cases'],'Review counts disagree with pilot cases')
    save(ROOT/'review-reports.json',dict(reports=index,metrics=metrics,overlay_audit=audits,
                                        sampling_frame=frame,precision=validation,cost=cost))


if __name__=='__main__':
    render()
