"""Generate private paired reports for each evidence-backed working round."""
import json
from pathlib import Path

from .profile_subgroup_reports import card as subgroup_card
from .publish_2026 import read
from .scope_reconciliation import save
from .seed_affiliation_review_html import e, paper_line, write_report


def pointer(row):
    doi=row.get('doi')
    key=row.get('paper','')
    if not doi and key.startswith('d:'):
        doi=key[2:]
    return paper_line(dict(work_id=f"https://openalex.org/W{row['w']}",doi=doi)) + (
        f'<p>Exact source version {e(row.get("ts") or row.get("source_updated_at"))} · author position {int(row["k"])+1}</p>')


def card(case):
    proof=case.get('proof') or {}
    source=case.get('source_witnesses') or ([proof['left']] if 'left' in proof else [])
    target=case.get('target_witnesses') or ([proof['right']] if 'right' in proof else [])
    reference=case.get('target') or case.get('account') or 'Retained identity'
    reason=case.get('explanation') or case.get('reason') or 'The existing reference is retained.'
    title=case.get('block') or case.get('previous_ref') or reference
    fields=' · '.join(str(case[k]) for k in ('family','kind','seed','account','coauthor_a','coauthor_b') if case.get(k))
    display=' '.join((title,reference,reason,fields))
    return f"""<details class="case" data-search="{e(display.casefold())}">
<summary><div><strong>{e(title)}</strong><span>{e(reason)}</span></div></summary>
<div class="card-content"><section><p>{e(fields)}</p><p><code>{e(case.get('previous_ref'))}</code></p>
{''.join(pointer(r) for r in source)}</section><section><p><code>{e(reference)}</code></p>
{''.join(pointer(r) for r in target)}</section></div></details>"""


def render(root: Path, method: str, stats: dict):
    names={'subgroup':'20reports','direct':'20direct_reports','orcid':'20account_reports','established':'20est_reports','cross_provisional':'20cross_provisional_reports'}
    cases=[]
    for row in read(root/'results'/f'{names[method]}.json'):
        result=json.loads(row['payload'])
        if method=='subgroup':
            added=result['decision']=='attachment'
        elif method=='orcid':
            if row['outcome']=='merge':
                result['proof']=json.loads(result['proof']) if isinstance(result['proof'],str) else result['proof']
            added=row['outcome']=='merge' and result['target_state']=='grouped'
        elif method=='cross_provisional':
            result['target']=result.get('provisional_survivor')
            result['previous_ref']=result.get('provisional_survivor') or result['survivor']
            added=row['outcome']=='new_subgroup'
        else:
            added=result['accepted']
        cases.append((added,result))
    additions=[r for ok,r in cases if ok]
    retained=[r for ok,r in cases if not ok]
    display=(lambda case: subgroup_card(case,{},{ })) if method=='subgroup' else card
    for name,title,records in (
        ('profile-additions.html','Evidence for profile additions and merges',additions),
        ('retained-or-rejected.html','Provisional consolidations, retained and declined cases',retained),
    ):
        description=(f'{len(records)} examples. Round {stats["round"]} examined the entire working snapshot. '
            f'{stats["removed_profiles"]:,} profile references were consolidated and '
            f'{stats["newly_established"]:,} bylines gained established status.')
        write_report(root/name,title,description,[display(r) for r in records])
    save(root/'review-reports.json',dict(additions=dict(examples=len(additions)),
        retained=dict(examples=len(retained)),snapshot=stats,costs=read(root/'cost-summary.json')))
