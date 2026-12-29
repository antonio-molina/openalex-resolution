"""Standard review reports for the competing established-profile evaluation."""
from html import escape
import json

from .extract import check
from .profile_outward_merges import ROOT
from .profile_outward_merge_plan import MERGE_RULES
from .publish_2026 import read
from .scope_reconciliation import save
from .seed_affiliation_review_html import e,external,paper_line,write_report

BUNCH = '10.1161/circep.121.010304'


def text(code):
    return code.replace('_',' ').capitalize()


def paper(number,doi):
    return paper_line(dict(work_id=f'https://openalex.org/W{number}',doi=doi,publication_date=None))


def pair_card(row,applied):
    decision=row['decision']
    tag='Proposed profile merge' if applied else text(decision)
    if not applied and decision in MERGE_RULES:
        tag='Supported pair remains separate after complete-group checks'
    names=' / '.join(dict.fromkeys((row['left_names'] or [])+(row['right_names'] or [])))
    search=' '.join((names,row['a'],row['b'],tag))
    left = ('<section><h2>Established profile</h2>'
            f'<p>{e(" / ".join(row["left_names"] or []))}</p><p><code>{e(row["a"])}</code></p>'
            f'<p>{row["left_bylines"]} bylines · Effective ORCID {e(row["left_account"] or "None")}</p></section>')
    right = ('<section><h2>Established profile</h2>'
             f'<p>{e(" / ".join(row["right_names"] or []))}</p><p><code>{e(row["b"])}</code></p>'
             f'<p>{row["right_bylines"]} bylines · Effective ORCID {e(row["right_account"] or "None")}</p></section>')
    witnesses=''.join(f'<li>{paper(w["left_w"],w["left_doi"])}{paper(w["right_w"],w["right_doi"])}</li>'
                      for w in (row['witnesses'] or [])[:2])
    overlaps=''.join(f'<li>{external("https://openalex.org/W"+str(w["w"]),w["paper"])} · positions '
                     f'{w["k"]+1} and {w["other_offset"]+1}</li>' for w in (row['overlap_witnesses'] or []))
    evidence=(f'<section class="evidence"><h2>Decision and evidence</h2>'
              f'<p>{e(MERGE_RULES.get(decision, text(decision)))}</p><ul>{witnesses}{overlaps}</ul></section>')
    return (f'<details class="case" data-search="{escape(search.casefold(),quote=True)}"><summary>'
            f'<div><strong>{e(names)}</strong></div><div><strong>{e(tag)}</strong></div></summary>'
            f'<div class="card-content">{left}{right}{evidence}</div></details>')


def byline_card(row):
    title='Arrhythmic Burden and the Risk of Cardiovascular Outcomes in Patients With Paroxysmal Atrial Fibrillation and Cardiac Implanted Electronic Devices' if row['doi']==BUNCH else row['doi']
    built=paper_line(dict(work_id=f'https://openalex.org/W{row["w"]}',doi=row['doi'],title=title,publication_date=None))
    candidates=''.join(f'<li><code>{e(r)}</code></li>' for r in row['candidates'])
    witnesses=''.join(paper(w['w'],w.get('apaper','').removeprefix('d:') if w.get('apaper','').startswith('d:') else None)
                      for w in (row['attachment_witnesses'] or [])[:2])
    search=' '.join(e(v) for v in (title,row['name'],row['source'],row['outcome']) if v)
    return (f'<details class="case" data-search="{escape(search.casefold(),quote=True)}"><summary>'
            f'<div><strong>{e(title)}</strong><span>{e(row["name"])}</span></div>'
            f'<div><strong>{e(text(row["outcome"]))}</strong></div></summary><div class="card-content">'
            f'<section><h2>Incoming byline</h2>{built}<p>Author position {row["k"]+1} · version {e(row["ts"])}</p>'
            f'<p>Effective ORCID · {e(row["account"] or "None")}</p></section>'
            f'<section><h2>Established candidates</h2><ul>{candidates}</ul>'
            f'<p>Resolved destination · <code>{e(row["target"] or "Pending")}</code></p></section>'
            f'<section class="evidence"><h2>Final decision</h2><p>{e(row.get("explanation",text(row["outcome"])))}</p>'
            f'<p>Previous pilot outcome · {e(text(row["prior_outcome"]))}</p>{witnesses}</section></div></details>')


def main(root=ROOT):
    summary=read(root/'summary.json')
    stages=read(root/'results/54trigger_audit.json')[0]
    pairs=read(root/'profile-merge-decisions.json')
    groups=read(root/'draft-merge-groups.json')
    decisions=read(root/'incoming-bylines.json')
    cost=read(root/'cost-summary.json')
    chosen={(p['a'],p['b']) for g in groups for p in g['direct_support']}
    case=next((r for r in decisions if r['doi']==BUNCH),None)
    cohort_refs=set()
    if case:
        cohorts=read(root/'results/62cohorts.json')
        cohort=next(row for row in (json.loads(r['payload']) for r in cohorts) if row['source']==case['source'])
        cohort_refs=set(cohort['targets'])
        exact_pairs=[p for p in pairs if {p['a'],p['b']}<=cohort_refs]
        check(len(exact_pairs)==len(cohort_refs)*(len(cohort_refs)-1)//2,'Named case did not get complete pair evaluation')
        save(root/'jared-bunch-case.json',dict(incoming=case,cohort=cohort,pair_decisions=exact_pairs,
             sources=['https://pubmed.ncbi.nlm.nih.gov/35089799/',
                      'https://healthcare.utah.edu/find-a-doctor/t-jared-bunch',
                      'https://www.nejm.org/doi/full/10.1056/NEJMe2309476'],
             proposed_groups=[g for g in groups if cohort_refs.intersection(g['members'])],
             attachment_decisions=[r for r in decisions if r['source']==case['source']]))
    positive=[p for p in pairs if (p['a'],p['b']) in chosen]
    negative=[p for p in pairs if (p['a'],p['b']) not in chosen]
    def order(row):
        return not {row['a'],row['b']}<=cohort_refs,row['decision'],row['a'],row['b']
    yes=[pair_card(p,True) for p in sorted(positive,key=order)[:80]]
    no=[pair_card(p,False) for p in sorted(negative,key=order)[:80]]
    routed=[r for r in decisions if r['outcome']=='attach_after_established_merge']
    retained=[r for r in decisions if r['outcome']!='attach_after_established_merge']
    yes+= [byline_card(r) for r in sorted(routed,key=lambda r:(r['doi']!=BUNCH,r['w'],r['k']))[:20]]
    no+= [byline_card(r) for r in sorted(retained,key=lambda r:(r['doi']!=BUNCH,r['w'],r['k']))[:20]]
    write_report(root/'profile-additions.html','Proposed established merges and incoming attachments',
                 f'{len(groups)} proposed groups. {len(routed)} exact incoming bylines qualify after the profile merge.',yes)
    write_report(root/'retained-or-rejected.html','Declined profile merges and retained bylines',
                 f'{len(negative)} pair evaluations stayed separate. {len(retained)} affected incoming bylines stayed pending here.',no)
    save(root/'review-reports.json',dict(profiles=summary,trigger_audit=stages,cost=cost,reports={
        'profile-additions.html':len(yes),'retained-or-rejected.html':len(no)}))
    print(dict(**summary,cost=cost,bunch_case=case['outcome'] if case else None,
               bunch_target=case['target'] if case else None),flush=True)


if __name__=='__main__':
    main()
