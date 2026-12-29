"""Audit the outward profile pilot and render the two standard review reports."""
from collections import Counter, defaultdict
from html import escape
import json

from .compatible_names import compare
from .established_retrieval_large_report import precision
from .established_retrieval_publishers import MISMATCH
from .established_retrieval_report import RULES, label
from .extract import check
from .orcid_misalignment_evidence import clean_doi
from .profile_outward import ROOT
from .profile_outward_verify import cases
from .publish_2026 import read
from .scope_reconciliation import save
from .seed_affiliation_review_html import e,external,item_list,paper_line,write_report

ADDED = 'newly_established'
BLOCKS = {MISMATCH,'conflicting_public_identifiers'}


def position(row):
    return int(row['w']), int(row['k']), row['ts']


def lookup(p,public):
    doi=clean_doi(p['doi'])
    publications=public.get(doi,[])
    record=dict(work_id=f'https://openalex.org/W{p["w"]}',doi=p['doi'],publication_date=p['published'],
                title=next((x['title'] for x in publications if x.get('title')),None))
    author=None
    for article in publications:
        matches=[(i,x) for i,x in enumerate(article['authors'])
                 if compare(p['block'],' '.join(part for part in (x.get('first'),x.get('last')) if part))[0]=='compatible']
        if len(matches)==1 and matches[0][0]==p['k']:
            matched=matches[0][1]
            if author is None or matched.get('affiliations'):
                author=matched
    return record,author


def shown_work(p,public,show_affiliation=False):
    record,author=lookup(p,public)
    if not show_affiliation:
        return paper_line(record)
    if author:
        name=' '.join(part for part in (author.get('first'),author.get('last')) if part)
        aff=item_list(author['affiliations']) if author.get('affiliations') else '<p>Published affiliation unavailable.</p>'
        return paper_line(record)+f'<p>Published byline · {e(name)}</p>'+aff
    return paper_line(record)+'<p>Published byline affiliation unavailable at the exact position.</p>'


def card(c,public,truth,manual):
    result='public_identity_conflict' if truth and truth['verdict'] in BLOCKS else c['outcome']
    incoming,_=lookup(c,public)
    reason=RULES.get(c['best']['rule']) if result==ADDED else {
        'competing_established_outside_sample':'An established profile outside the sample also had plausible supporting evidence.',
        'public_identity_conflict':'Independent public evidence found an identity conflict. Keep this proposal pending.',
        'same_paper_or_distinct_positions':'The complete profiles include overlapping paper identities or separate positions on the same work.',
    }.get(result,label(result))
    candidate=f'<code>{e(c["best"]["target"])}</code>'
    history=''.join(f'<li>{shown_work(p,public,True)}</li>' for p in c['last_five'])
    evidence=''.join(f'<li>{shown_work(p,public,True)}</li>' for p in (c['peers'] or [])[:2])
    runner=''
    if c['runner']:
        runner=(f'<section><h2>Other sampled candidate</h2><p><code>{e(c["runner"]["target"])}</code></p>'
                +''.join(shown_work(p,public,True) for p in (c['runner_works'] or [])[:5])+'</section>')
    truth_html=''
    if truth:
        truth_html=f'<p>Independent evidence · {e(label(truth["verdict"]))}</p><p>{e(label(truth["reason"]))}</p>'
        truth_html+=''.join(f'<p>{external(u,u)}</p>' for u in truth.get('sources',[]) if u.startswith('https://'))
    if note:=manual.get(clean_doi(c['doi'])):
        truth_html+=f'<p>{e(note["note"])}</p>'
        truth_html+=''.join(f'<p>{external(u,u)}</p>' for u in note['sources'])
    search=' '.join((incoming['title'] or '',c['block'] or '',c['source'],c['best']['target'],result,reason or ''))
    return (f'<details class="case" data-search="{escape(search.casefold(),quote=True)}"><summary>'
            f'<div><strong>{e(incoming["title"] or incoming["work_id"])}</strong><span>{e(c["block"])}</span></div>'
            f'<div><strong>{e(label(result))}</strong></div></summary><div class="card-content">'
            f'<section><h2>Incoming authorship</h2>{shown_work(c,public,True)}'
            f'<p>Normalized source name · {e(c["block"])} · position {c["k"]+1}</p>'
            f'<p>Effective ORCID · {e(c["account"] or "None")}<br>Version · {e(c["ts"])}</p>'
            f'<p>Provisional reference · <code>{e(c["source"])}</code></p></section>'
            f'<section><h2>Established candidate</h2><p>{e(" / ".join(c["anchor_names"] or []))}</p>'
            f'<p>{candidate}</p><p>Effective ORCID · {e(c["anchor_account"] or "None")}</p>'
            f'<h3>Last five published works</h3><ol>{history}</ol></section>{runner}'
            f'<section class="evidence"><h2>Decision and evidence</h2><p>{e(reason)}</p>'
            f'<p>Sampled candidates · {c["candidates"]}</p><ol>{evidence}</ol>{truth_html}</section></div></details>')


def main():
    panel=cases()
    audit={k:int(v) for k,v in read(ROOT/'results/24summary.json')[0].items()}
    counts=read(ROOT/'results/25counts.json')
    strata=read(ROOT/'results/12sample.json')
    anchors=read(ROOT/'results/27anchors.json')
    check(audit['anchors']==len(anchors)==sum(int(x['anchors']) for x in strata)==100 and
          not (audit['invalid'] or audit['incomplete_anchor_histories']) and
          sum(int(x['bylines']) for x in counts)==audit['compared'] and
          sum(int(x['proposed']) for x in anchors)==audit['proposed'],
          'The anchor sample, memberships, or byline audit did not reconcile')
    public=read(ROOT/'publisher-evidence.json')['records']
    evaluation=read(ROOT/'independent-truth.json')
    truth={position(r):r for r in evaluation['decisions']}
    accepted=[r for r in panel if r['outcome']==ADDED and truth.get(position(r),{}).get('verdict') not in BLOCKS]
    blocked=[r for r in panel if r['outcome']==ADDED and truth.get(position(r),{}).get('verdict') in BLOCKS]
    retained=(blocked+[r for r in panel if r['outcome']!=ADDED])[:100]
    manual=read(ROOT/'manual-evidence.json')
    reports={}
    description='Shows source-normalized names and separately labelled published byline affiliations where available.'
    for group,name,title,total in (
        (accepted,'profile-additions.html','Proposed additions found from established profiles',audit['proposed']-len(blocked)),
        (retained,'retained-or-rejected.html','Retained or rejected outward matches',audit['compared']-audit['proposed']+len(blocked)),
    ):
        write_report(ROOT/name,title,f'{len(group)} examples across {total} byline decisions. '+description,
                     [card(c,public,truth.get(position(c)),manual) for c in group])
        reports[name]=dict(total=total,examples=len(group))
    by_stratum=defaultdict(Counter)
    for r in anchors:
        by_stratum[r['size_stratum'],r['account_stratum']].update(anchors=1,receiving=int(r['proposed'])>0,
                                                                   proposed=int(r['proposed']))
    cost=read(ROOT/'cost-summary.json')
    evaluate=list(truth.values())
    result=dict(audit=audit,decisions=counts,anchor_strata=strata,externally_blocked_in_review=len(blocked),
                proposals_after_public_review=audit['proposed']-len(blocked),
                public_validation=precision(evaluate),missing_orcid_validation=precision(
                    [x for x in evaluate if x['without_orcid']]),public_source_coverage=evaluation['coverage'],
                anchor_yield=[dict(size_stratum=k[0],account_stratum=k[1],**v) for k,v in by_stratum.items()],
                reports=reports,cost=cost,published=False)
    save(ROOT/'summary.json',result)
    save(ROOT/'review-reports.json',dict(reports=reports,counts=counts,cost=cost))
    print(json.dumps(result,ensure_ascii=False),flush=True)


if __name__=='__main__':

    main()
