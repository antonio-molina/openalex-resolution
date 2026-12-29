"""Generate private reports from a completed subgroup draft and its exact pointers."""
import json
from pathlib import Path

from .extract import check
from .publish_2026 import read
from .scope_reconciliation import save
from .seed_affiliation_review_html import e, item_list, paper_line, write_report

ROOT=Path('reports/profile-subgroups-2014-2026-01')


def papers(rows,context,titles):
    if not rows:
        return '<p>No eligible established witness pair.</p>'
    lines=[]
    for r in rows:
        info=context.get((r['w'],r['k'],r['ts']),{})
        paper=dict(work_id=f"https://openalex.org/W{r['w']}",
            doi=r['paper'].removeprefix('d:') if r['paper'].startswith('d:') else None,
            title=titles.get((r['w'],r['ts'])))
        lines.append(paper_line(paper)
            + f'<p>{e(info.get("raw_name") or "")} · exact source version {e(r["ts"])} · author position {r["k"]+1}</p>'
            + (item_list(info['raw_affiliations']) if info else '<p>Raw affiliation unavailable in this report.</p>'))
    return ''.join(lines)


def card(case,context,titles):
    name,signal=case['block'],case['signal']
    title=f"{name} · {case['source_profiles']} profiles · {case['bylines']} bylines"
    search=' '.join((title,case['decision'],case['survivor'],case['target'] or '',signal))
    return f'''<details class="case" data-search="{e(search.casefold())}">
<summary><div><strong>{e(title)}</strong><span>{e(case['decision'].replace('_',' '))}</span></div></summary>
<div class="card-content"><section>
<p>Provisional survivor <code>{e(case['survivor'])}</code></p>
<p>OpenAlex author ID A{case['seed']} · {e(case['kind'])} · <code>{e(signal)}</code></p>
<p>Previous references</p><p><code>{e(' · '.join(case['members']))}</code></p>
<h2>Subgroup witnesses</h2>{papers(case['source_witnesses'],context,titles)}</section>
<section><h2>Established witnesses</h2><p>{e(case['target'] or 'No unique eligible anchor')}</p>{papers(case['anchors'],context,titles)}</section>
</div></details>'''


def main():
    stats={key:int(value or 0) for key,value in read(ROOT/'results/19summary.json')[0].items()}
    cases=[json.loads(r['payload']) for r in read(ROOT/'results/20reports.json')]
    def optional(stage):
        path=ROOT/'results'/f'{stage}.json'
        return [json.loads(row['payload']) for row in read(path)] if path.exists() else []

    context={(r['w'],r['k'],r['ts']):r for r in optional('23raw_sample')}
    titles={(r['w'],r['ts']):r['title'] for r in optional('24sample_titles')}
    additions=[r for r in cases if r['decision']=='attachment']
    retained=[r for r in cases if r['decision']!='attachment']
    counts=[stats['attachments'],stats['subgroups']-stats['attachments']]
    check(len(additions)==min(counts[0],100) and len(retained)==min(counts[1],100),
          'Review example count differs from the draft')
    for records,total,name,title in (
        (additions,counts[0],'profile-additions.html','Proposed additions to established profiles'),
        (retained,counts[1],'retained-or-rejected.html','Provisional consolidations and declined attachments'),
    ):
        write_report(ROOT/name,title,
            f'{total:,} subgroup outcomes. Exact OpenAlex work links, source versions and offsets are shown. '
            'Affiliation signatures use the frozen warehouse digest.', [card(r,context,titles) for r in records])
    save(ROOT/'review-reports.json',dict(additions=dict(total=counts[0],examples=len(additions)),
         retained=dict(total=counts[1],examples=len(retained)),counts=stats,costs=read(ROOT/'cost-summary.json')))


if __name__=='__main__':
    main()
