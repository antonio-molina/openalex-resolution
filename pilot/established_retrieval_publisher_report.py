"""Render both private reports for the established-retrieval follow-up."""
from collections import Counter, defaultdict
from html import escape
import json

from .established_retrieval_followup import ROOT
from .established_retrieval_publishers import (
    MATCH, MISMATCH, SUPPORTED, UNVERIFIED, compare_public, panel, witnesses,
)
from .established_retrieval_report import candidate, label
from .established_retrieval_truth import position
from .extract import check
from .likely_match_scale_report import paper
from .publish_2026 import read
from .scope_reconciliation import save
from .seed_affiliation_review_html import e,external,item_list,write_report

CONFLICT = 'conflicting_public_identifiers'
BLOCKED = 'historical_marker_removed_but_proposal_blocked'


def render(case, result, raw, evidence):
    detail = result['public']
    incoming = raw[position(case)]
    notes = result['note']
    structural = result.get('structural')
    links = ''.join(f'<li>{external(url,url)}</li>' for url in result['sources'])
    overlaps = ''
    if structural:
        overlaps = ''.join(f'<li>{external("https://openalex.org/W"+str(x["incoming_work"]),x["paper"])}'
          f' · incoming position {x["incoming_offset"]+1}, destination position {x["target_offset"]+1}</li>'
          for x in structural['overlaps'] or ())
        if overlaps:
            overlaps = '<h3>Conflicting paper positions</h3><ul>'+overlaps+'</ul>'
        elif structural['source_account'] != structural['target_account']:
            overlaps = f'<p>Effective accounts · {e(structural["source_account"])} and {e(structural["target_account"])}</p>'
    pairs = ''.join(f'<li>{e(r["witness_doi"])} · {e(label(r["reason"]))}</li>' for r in detail['pairs'])
    search = ' '.join((incoming['title'] or '',incoming['raw_name'] or '',case['source'],result['disposition'],notes))
    target = case['best']['target']
    return (f'<details class="case" data-search="{escape(search.casefold(),quote=True)}"><summary>'
        f'<div><strong>{e(incoming["title"])}</strong><span>{e(incoming["raw_name"])}</span></div>'
        f'<div><strong>{e(label(result["disposition"]))}</strong></div></summary><div class="card-content">'
        f'<section><h2>Incoming authorship</h2>{paper(incoming)}<p>{e(incoming["raw_name"])} · position {case["k"]+1}</p>'
        f'<p>Exact version · {e(case["ts"])}<br>Usable effective ORCID · {e(case["account"] or "None")}</p>'
        f'<h3>Raw affiliation</h3>{item_list(incoming["affiliations"])}</section>'
        +candidate(target,case['profile'],case['best']['witnesses'],evidence,'Established candidate')
        +f'<section class="evidence"><h2>Follow-up decision</h2><p>{e(notes)}</p>{overlaps}'
         f'<h3>Public position checks</h3><ul>{pairs}</ul><h3>Sources</h3><ul>{links}</ul></section></div></details>')


def main():
    panel_cases,evidence=panel()
    lookup=read(ROOT/'publisher-evidence.json')
    public=defaultdict(list,lookup['records'])
    xml=read(ROOT/'pubmed-xml-evidence.json')
    for doi,row in xml['records'].items():
        public[doi].append(row)
    notes=read(ROOT/'manual-evidence.json')
    followup={position(c):c for c in (json.loads(r['payload']) for r in read(ROOT/'results/34cases.json'))}
    blocks={position(c):c for c in (json.loads(r['payload']) for r in read(ROOT/'results/36block_evidence.json'))}
    audit={k:int(v) for k,v in read(ROOT/'results/35audit.json')[0].items()}
    check(len(blocks)==len(followup)==audit['rechecked']==3 and not audit['other_changes'],'Unexpected recheck scope')
    counts,missing=Counter(),Counter()
    findings=[]
    html=defaultdict(list)
    for original in panel_cases:
        key=position(original)
        case=followup.get(key,original)
        note=notes.get(str(case['w']),{})
        peers=witnesses(case,evidence)
        check(bool(peers),'No review evidence for the frozen target')
        public_result=compare_public(evidence[key],peers,public)
        disposition=public_result['verdict']
        if key in followup:
            disposition=BLOCKED if case['result']!='newly_established' else case['result']
        elif disposition not in (MATCH,MISMATCH):
            disposition=note.get('verdict',disposition)
            counts[disposition]+=1
            if case['account'] is None:
                missing[disposition]+=1
        else:
            counts[disposition]+=1
            if case['account'] is None:
                missing[disposition]+=1
        sources=sorted(set(note.get('sources',[]))|{u for r in public_result['pairs'] for u in r['sources']})
        if not sources:
            from .orcid_misalignment_evidence import clean_doi
            sources=[r['source'] for p in (evidence[key],*peers) for r in public[clean_doi(p['doi'])]]
        default={
            MATCH:'Both exact published author positions have a matching independently authenticated identifier or unique author contact.',
            SUPPORTED:'The published positions have the same ORCID. Authentication is incomplete, so this is corroboration.',
            MISMATCH:'The public bylines identify different people at separate authenticated positions on the same paper.',
            UNVERIFIED:'The exact public records do not establish a shared person-specific identifier across the papers.',
            BLOCKED:label(case['result']),
        }
        result=dict(key=key,raw_name=evidence[key]['raw_name'],incoming_doi=evidence[key]['doi'],
                    no_usable_orcid=case['account'] is None,disposition=disposition,
                    post_marker_outcome=case['result'] if key in followup else None,
                    note=note.get('note',default.get(disposition,label(disposition))),
                    sources=sources,public=public_result,structural=blocks.get(key))
        findings.append(result)
        html[disposition in (MATCH,SUPPORTED)].append(render(case,result,evidence,evidence))
    check(sum(counts.values())==16 and sum(missing.values())==8,'Proposal verification frame changed')
    cost=read(ROOT/'cost-summary.json')
    summary=dict(remaining_proposals=16,without_usable_orcid=8,outcomes=dict(counts),without_orcid_outcomes=dict(missing),
        historical_marker_rechecks=audit,public_coverage=dict(lookup['coverage'],pubmed_xml_records=len(xml['records'])),
        reports={'profile-additions.html':len(html[True]),'retained-or-rejected.html':len(html[False])},
        cost=cost,published=False)
    save(ROOT/'findings.json',findings)
    save(ROOT/'summary.json',summary)
    write_report(ROOT/'profile-additions.html','Proposed additions with public corroboration',
                 'Shows exact papers and follow-up evidence. Publisher-supported cases remain provisional pending sufficient independent verification.',html[True])
    write_report(ROOT/'retained-or-rejected.html','Unverified, conflicting and blocked proposals',
                 'Includes the three historical-marker rechecks and the remaining proposals whose public evidence did not establish the attachment.',html[False])
    print(json.dumps(summary,ensure_ascii=False))


if __name__ == '__main__':
    main()
