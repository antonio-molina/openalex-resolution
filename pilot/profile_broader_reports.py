"""Render both private pilot reports with exact raw work and byline evidence."""
from collections import defaultdict
from html import escape
import json
import os

from .extract import check
from .institution_extract import WORK
from .likely_match_scale_report import paper
from .profile_broader import ROOT, costs, execute
from .profile_broader_plan import key, load_history, position
from .publish_2026 import read
from .seed_affiliation_review_html import e, item_list, write_report


def ordered_history(history,ref):
    papers={}
    for row in sorted(history.get(ref,()),key=lambda x:(x.get('published') or '',x['w'],x['k']),reverse=True):
        papers.setdefault(row['paper'],row)
    return list(papers.values())[:5]


def samples(output):
    decisions=read(output/'pilot-decisions.json')
    merges=read(output/'pilot-profile-merges.json')
    pairs=read(output/'pilot-profile-pairs.json')
    accepted=[(c,'byline') for c in decisions if c['outcome']=='profile_addition']
    accepted.extend((x,'merge') for x in merges)
    strata=defaultdict(list)
    for c in decisions:
        if c['outcome']!='profile_addition':
            priority=('named_blocker' not in c['incoming']['strata'],key(c['incoming']))
            strata[c['outcome']].append((priority,c))
    held=[]
    for category in sorted(strata):
        held.extend((c,'byline') for _,c in sorted(strata[category],key=lambda x:x[0])[:12])
    rejected=defaultdict(list)
    merged_pairs={tuple(sorted((p['a'],p['b']))) for g in merges for p in g['proof']}
    for p in pairs:
        if tuple(sorted((p['a'],p['b']))) not in merged_pairs:
            rejected[p['decision']].append(p)
    for reason in sorted(rejected):
        held.extend((p,'pair') for p in rejected[reason][:6])
    return accepted[:100],held[:100]


def byline_card(case,details,history):
    incoming=case['incoming']
    observed=details.get(key(incoming),incoming)
    names=observed.get('raw_name') or incoming.get('block') or 'Unknown name'
    wk=paper(observed) if 'title' in observed else f'<p>Work W{incoming["w"]}</p>'
    attempts=case['attempts']
    winning=case['choice'] if case['outcome']=='profile_addition' else None
    display_primary=(winning or next((x for x in attempts if x['rule']),None)
                     or (attempts[0] if attempts else None))
    count=case['candidate_count']
    why=case.get('explanation',case['outcome'].replace('_',' '))
    proposal=''
    if display_primary:
        ref=display_primary['target']
        evidence=display_primary['witness']
        support=details.get(key(evidence)) if evidence else None
        recent=ordered_history(history,ref)
        history_list=''.join(f'<li>{paper(d)}{item_list(d["affiliations"])}</li>'
          for r in recent if (d:=details.get(key(r))))
        title='Established destination' if winning else 'Established candidate'
        decision=display_primary['blocker']
        proposal=(f'<section><h2>{title}</h2><p><code>{e(ref)}</code></p>'
                  f'<p>{e(decision.replace("_"," ")) if decision else ""}</p>'
                  f'<h3>Recent works and raw affiliations</h3><ol>{history_list}</ol></section>')
        if support:
            proposal+=f'<section><h2>Exact supporting byline</h2>{paper(support)}<p>{e(support["raw_name"])}</p>{item_list(support["affiliations"])}</section>'
    status=case['outcome'].replace('_',' ').capitalize()
    term=' '.join((observed.get('title') or '',names,incoming['ref'],status,why))
    return (f'<details class="case" data-search="{escape(term.casefold(),quote=True)}"><summary>'
            f'<div><strong>{e(observed.get("title") or "Work W"+str(incoming["w"]))}</strong><span>{e(names)}</span></div>'
            f'<div>{e(status)}</div></summary><div class="card-content">'
            f'<section><h2>Incoming authorship</h2>{wk}<p>{e(names)} · Position {incoming["k"]+1}</p>'
            f'<p>Raw ORCID · {e(observed.get("raw_orcid") or "None")}<br>Version · {e(incoming["ts"])}</p>'
            f'<p><code>{e(incoming["ref"])}</code></p><h3>Raw affiliation</h3>{item_list(observed.get("affiliations",[]))}</section>'
            +proposal+f'<section class="evidence"><h2>Decision and evidence</h2><p>{e(why)}</p>'
            f'<p>{count:,} candidate profiles retrieved</p></section></div></details>')


def pair_card(case,kind,details,history):
    if kind=='merge':
        refs=case['members']
        why=case['explanation']+' '+ '; '.join(x['decision'].replace('_',' ') for x in case['proof'])
        label='Proposed established-profile merge'
    else:
        refs=[case['a'],case['b']]
        why=case['decision'].replace('_',' ')
        label='Established-profile pair retained'
    content=[]
    for ref in refs:
        rows=[details.get(key(row)) for row in ordered_history(history,ref)]
        show=[r for r in rows if r]
        names=' / '.join(dict.fromkeys(r['raw_name'] for r in show if r['raw_name']))
        content.append(f'<section><h2>{e(names or "Established profile")}</h2>'
            f'<p><code>{e(ref)}</code></p><ol>'
            +''.join(f'<li>{paper(r)}{item_list(r["affiliations"])}</li>' for r in show)+'</ol></section>')
    term=' '.join((*refs,label,why))
    return (f'<details class="case" data-search="{escape(term.casefold(),quote=True)}"><summary>'
            f'<div><strong>{e(label)}</strong></div><div>{e(why)}</div></summary>'
            f'<div class="card-content">{"".join(content)}<section class="evidence"><h2>Decision</h2>'
            f'<p>{e(why)}</p></section></div></details>')


def main():
    os.umask(0o077)
    output=ROOT/'with-named-checks'
    pins=read(ROOT/'inputs-before.json')
    prior=read(ROOT/'budget-plan.json')['prior_usd']
    history=load_history(named=True)
    positives,retained=samples(output)
    required={}
    for c,kind in positives+retained:
        if kind=='byline':
            r=c['incoming']
            required[key(r)]=position(r)
            chosen=(c['choice'] if c['outcome']=='profile_addition' else
                   next((x for x in c['attempts'] if x['rule']),None) or next(iter(c['attempts']),None))
            if chosen:
                refs=[chosen['target']]
                if chosen['witness']:
                    required[key(chosen['witness'])]=position(chosen['witness'])
            else:
                refs=[]
        else:
            refs=c['members'] if kind=='merge' else [c['a'],c['b']]
        for ref in refs:
            for row in ordered_history(history,ref):
                required[key(row)]=position(row)
    data=','.join(f'STRUCT({r["w"]} AS w,{r["k"]} AS k,TIMESTAMP({json.dumps(r["ts"])}) AS ts)'
                  for _,r in sorted(required.items()))
    execute('60_review_keys_temp','CREATE TEMP TABLE bp_review_keys AS\nSELECT * FROM UNNEST(['+data+'])',pins,prior)
    link=f"FROM bp_review_keys p JOIN `{WORK}` r ON r.id=CONCAT('https://openalex.org/W',p.w) AND r.updated_date=p.ts"
    execute('61_review_titles_temp',f'''CREATE TEMP TABLE bp_review_titles AS
SELECT p.w,p.k,p.ts,r.title,r.doi,r.publication_date AS published
{link}''',pins,prior)
    execute('62_review_names_temp',f'''CREATE TEMP TABLE bp_review_names AS
SELECT p.w,p.k,p.ts,r.authorships.list[SAFE_OFFSET(p.k)].element.raw_author_name AS raw_name,
 r.authorships.list[SAFE_OFFSET(p.k)].element.raw_orcid AS raw_orcid
{link}''',pins,prior)
    execute('63_review_aff_temp',f'''CREATE TEMP TABLE bp_review_aff AS
SELECT p.w,p.k,p.ts,ARRAY(SELECT REGEXP_REPLACE(x.element,r'[\\w.+-]+@[\\w.-]+','[email redacted]')
 FROM UNNEST(r.authorships.list[SAFE_OFFSET(p.k)].element.raw_affiliation_strings.list) x WHERE x.element IS NOT NULL) AS affiliations
{link}''',pins,prior)
    raw=execute('64_review_details','''SELECT TO_JSON_STRING((SELECT AS STRUCT h.*,n.raw_name,n.raw_orcid,a.affiliations)) AS payload
FROM bp_review_titles h JOIN bp_review_names n USING(w,k,ts) JOIN bp_review_aff a USING(w,k,ts)''',pins,prior)
    details={key(r):r for item in raw if (r:=json.loads(item['payload']))}
    check(set(required)<=details.keys(),'The raw review lookup omitted a requested position')
    summary=read(output/'pilot-summary.json')
    cost=costs()
    for chosen,file,label in (
        (positives,'profile-additions.html','Proposed additions and established-profile merges'),
        (retained,'retained-or-rejected.html','Retained bylines and declined merge proposals'),
    ):
        note=(f'{len(chosen):,} examples from the bounded Round 6 pilot. '
              f'There are {summary["additions"]:,} proposed byline additions and '
              f'{summary["established_groups_merged"]:,} proposed established merge groups. '
              f'Estimated pilot cost is ${cost["estimated_pilot_usd"]:.2f}.')
        write_report(ROOT/file,label,note,[
          byline_card(c,details,history) if kind=='byline' else pair_card(c,kind,details,history)
          for c,kind in chosen])
    print(f'Reviewed {len(details):,} exact raw positions in {len(positives):,} accepted and {len(retained):,} retained cards')


if __name__=='__main__':
    main()
