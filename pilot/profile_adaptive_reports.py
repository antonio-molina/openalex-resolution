"""Write the compact private review cards for each adaptive iteration."""
from html import escape
import json

from .seed_affiliation_review_html import e, item_list, write_report
from .likely_match_scale_report import paper


def card(c,evidence,history):
    w=c['best']
    a=f'https://openalex.org/W{w["aw"]}'
    b=f'https://openalex.org/W{w["bw"]}'
    raw=evidence.get((w['aw'],w['ak'],w['ats']))
    peer=evidence.get((w['bw'],w['bk'],w['bts']))
    incoming=(paper(raw)+f'<p>{e(raw["raw_name"])} · {e(raw["raw_orcid"])}</p>'+item_list(raw['affiliations'])
              if raw else f'<a href="{a}">Work W{w["aw"]}</a>')
    supporting=(paper(peer)+f'<p>{e(peer["raw_name"])}</p>'+item_list(peer['affiliations'])
                if peer else f'<a href="{b}">Work W{w["bw"]}</a>')
    display=''.join(f'<li>{paper(row)}{item_list(row["affiliations"])}</li>' for row in
                    sorted(history,key=lambda row:(row['published'] or '',row['w']),reverse=True))
    candidate=f'<h3>Recent works and raw affiliations</h3><ol>{display}</ol>' if display else ''
    raw_terms=[value for row in (raw,peer) if row for value in (
        row['title'] or '',row['raw_name'] or '',*row['affiliations'])]
    term=' '.join((c['a'],c['b'],str(w['aw']),str(w['bw']),c['strategy'],c['outcome'],*raw_terms))
    return (f'<details class="case" data-search="{escape(term.casefold(),quote=True)}"><summary>'
            f'<div><strong>W{w["aw"]}</strong><span>{e(c["strategy"])}</span></div>'
            f'<div>{e(w["reason"].replace("_"," "))}</div></summary>'
            f'<div class="card-content"><section><h2>Incoming profile</h2>'
            f'{incoming}<p>Position {w["ak"]+1} · {e(w["ats"])}</p>'
            f'<p><code>{e(c["a"])}</code></p><p>{c["source_n"]:,} bylines</p></section>'
            f'<section><h2>Candidate profile</h2>{supporting}'
            f'<p>Position {w["bk"]+1} · {e(w["bts"])}</p><p><code>{e(c["b"])}</code></p>'
            f'<p>{c["target_n"]:,} bylines</p>{candidate}</section><section><h2>Decision and evidence</h2>'
            f'<p>{e(c["outcome"].replace("_"," "))}</p></section></div></details>')


def render(root,round_number,receipt,cases,*,evidence=None,histories=None):
    directory=root/f'round-{round_number}'
    directory.mkdir(exist_ok=True)
    records=[json.loads(c['payload']) for c in cases]
    for panel,file,title in (
        ('added','profile-additions.html','Proposed profile merges and byline additions'),
        ('retained','retained-or-rejected.html','Retained profiles and declined proposals'),
    ):
        chosen=[c for c in records if c['panel']==panel][:100]
        desc=f'Iteration {round_number}. Primary opportunity: {receipt["primary_strategy"]}. Full outcome counts are in the round receipt.'
        write_report(directory/file,title,desc,[card(c,evidence or {},(histories or {}).get((int(round_number),c["b"]),[])) for c in chosen])


def update(root,entries,baseline):
    lines=['# Adaptive resolution iterations','',
           f'Started from the audited outward draft with {baseline:,} active profiles. No AI or publication.','',
           '| Round | Primary opportunity | Net profiles retired | Established profiles retired | Bylines gained established status | Active profiles | Provisional bylines | Analysis to date |',
           '|---|---|---:|---:|---:|---:|---:|---:|']
    for v in entries:
        n=f'{v["round"]:02d}'
        lines.append(f'| [{n}](round-{n}.json) | {v["primary_strategy"]} | {v["retired"]:,} | '
                     f'{v["retired_established"]:,} | {v["established_bylines"]:,} | {v["profiles"]:,} | '
                     f'{v["provisional_bylines"]:,} | ${v["analysis_usd"]:.2f} |')
    lines.extend(('', '## Review reports', ''))
    for v in entries:
        n=f'{v["round"]:02d}'
        lines.append(f'- Round {n} · [Additions](round-{n}/profile-additions.html) · [Retained or rejected](round-{n}/retained-or-rejected.html)')
    (root/'ROUND_COUNTS.md').write_text('\n'.join(lines)+'\n')
