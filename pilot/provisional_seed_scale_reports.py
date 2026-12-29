"""Audit and render the two local reports for a completed corpus merge draft."""
import csv
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
import os

from .extract import RATE,TIB,check
from .full_export import temporary_table
from .provisional_seed_pilot_reports import REASONS, papers, sample
from .provisional_seed_scale import BASELINE,FOLLOWUP,ROOT,VALIDATION
from .publish_2026 import digest,read
from .publish_replay import write_sql
from .representative_history_extract import storage_receipt
from .scope_reconciliation import save
from .seed_affiliation_review_html import e,item_list,paper_line,write_report

DRAFT_SQL=Path(__file__).with_name('provisional_seed_scale_draft_sql')


def receipt(name):
    return {k:int(v) for k,v in read(ROOT/'results'/f'{name}.json')[0].items()}


def audits():
    check(read(ROOT/'inputs-before.json')==read(ROOT/'inputs-after.json'),'Input metadata changed')
    score=receipt('25score_audit')
    member=receipt('34membership_audit')
    routes=receipt('35redirect_audit')
    evidence=receipt('36evidence_audit')
    holds=receipt('47holds_audit')
    check(not any(holds.values()),'The draft attempted to redirect a held profile or authorship')
    base=read(BASELINE/'release.json')['manifest']
    check(score['promoted']==member['positions']==member['unique_positions']==member['joined_evidence']
          and score['clusters']==member['promoted_profiles']
          and score['moved_excluding_survivors']==member['moved_excluding_survivors']
          and score['combined_fragments']+score['clusters']==member['retired_references']==routes['new_redirects']
          ==routes['unique_new_refs']==evidence['fragments']
          and routes['prior_redirects']==base['profile_redirects']
          and routes['repointed']==routes['unique_repointed']
          and not any(member[k] for k in ('held_or_repeated','partial_or_multi_destination','invalid_new_groups'))
          and not any(routes[k] for k in ('retired_keys_already_aliased','new_active_ids_previously_aliased',
                                         'new_active_id_collisions','missing_survivors'))
          and not evidence['bad_proof'],'Draft failed membership, explanation or redirect reconciliation')
    states=dict(total=base['authorships'],works=base['works'],
                grouped=base['established_bylines']-base['existing_assigned_holds']+member['positions'],
                grouped_on_hold=base['existing_assigned_holds'],provisional=base['provisional_bylines']-member['positions'],
                established_profiles=base['established_profiles']+member['promoted_profiles'],
                provisional_profiles=base['provisional_profiles']-member['retired_references'])
    check(sum(states[k] for k in ('grouped','grouped_on_hold','provisional'))==states['total'],
          'The corpus byline total changed')
    explained=receipt('45bylines_audit')
    check(explained==dict(positions=states['total'],grouped=states['grouped'],grouped_on_hold=states['grouped_on_hold'],
                          provisional=states['provisional'],promoted=member['positions'],invalid=0),
          'The verified assignment projection does not match the reviewed states and explanations')
    by_year=[{k:int(v) for k,v in r.items()} for r in read(ROOT/'results/38annual_audit.json')]
    check(sum(r['promoted'] for r in by_year)==member['positions'],'Year totals do not reconcile')
    return dict(baseline=base['release_id'],score=score,membership=member,redirects=routes,evidence=evidence,holds=holds,
                byline_states=states,byline_explanation_audit=explained,by_year=by_year,
                declined_pairs={r['reason']:int(r['pairs']) for r in read(ROOT/'results/37declines_audit.json')},
                fingerprints=read(ROOT/'results/39fingerprints.json')[0])


def report_case(label,row,explanation,panels,proof,details):
    name=row['raw_name']
    title=row['title'] or row['work_id']
    search=' '.join((title,name,label,explanation,panels,proof,details)).casefold()
    return f"""
<details class="case" data-search="{e(search)}">
 <summary><div><strong>{e(title)}</strong><span>{e(name)} · {row['publication_year']}</span></div>
 <div class="summary-profile"><span>Draft decision</span><strong>{e(label)}</strong></div></summary>
 <div class="card-content">
 <section><h2>Work and original byline</h2>{paper_line(row)}
 <p>{e(name)} · byline offset {row['author_offset']} · selected version {e(row['source_updated_at'])}</p>
 {item_list(row['affiliations'])}</section>
 <section><h2>Final draft explanation</h2><p>{e(explanation)}</p>{details}</section>
 {panels}<section class="evidence"><h2>Comparison evidence</h2>{proof}</section>
 </div>
</details>
"""


def render(stats):
    records=read(ROOT/'results/43review_export.json')
    profiles=defaultdict(list)
    byline={}
    for raw in records:
        seed,ref=int(raw['seed']),raw['ref']
        row=dict(raw,source_updated_at=raw['ts'],author_offset=int(raw['k']),raw_name=raw['raw_name'] or '',
                 publication_year=int(raw['y']),profile_size=int(raw['profile_size']))
        profiles[seed,ref].append(row)
        byline[seed,int(raw['w']),row['author_offset']]=row
    cases=read(ROOT/'results/44review_index.json')
    metadata={r['profile_ref']:r for r in read(ROOT/'results/46review_profile_metadata.json')}
    positive=sample([c for c in cases if c['outcome']=='profile_merge'],
                    lambda c:(bool(c['aff']),bool(c['team'])),lambda c:c['case_id'])
    negative=sample([c for c in cases if c['outcome']!='profile_merge'],
                    lambda c:c['outcome'],lambda c:c['case_id'])
    pos,neg,created=[],[],[]
    displayed_creations=set()
    for cases,destination in ((positive,pos),(negative,neg)):
        for c in cases:
            seed,a,b=int(c['seed']),c['left_ref'],c['right_ref']
            initial={f'scitility-provisional:{r}':profiles[seed,r] for r in (a,b)}
            check(all(initial.values()),'Review example has an empty profile')
            panels=papers(initial,tuple(initial))
            if c['outcome']=='profile_merge':
                witnesses=[byline[seed,int(c[s+'w']),int(c[s+'k'])] for s in ('l','r')]
                incoming=next(r for r in witnesses if r['ref']==a)
                phrase=('a matching institutional affiliation and a distinctive coauthor' if c['aff'] and c['team']
                        else 'a matching institutional affiliation' if c['aff'] else 'a distinctive coauthor')
                why=f'The two profiles share an OpenAlex author ID. Supporting bylines have compatible names and share {phrase}.'
                final=metadata[c['final_ref']]
                detail=(f'<p>OpenAlex author ID A{seed}.</p><p>{e(final["canonical_name"])} · {int(final["works"]):,} works · '
                        f'{e(final["first_year"])}–{e(final["last_year"])} · {e(final["orcid"] or "No canonical ORCID")}</p>'
                        f'<p class="ref"><span>Established profile reference</span><code>{e(c["final_ref"])}</code></p>')
                proof=(f'<p>Name operation · {e(c["op"].replace("_"," "))}.</p>'
                       f'<p>Affiliation support · {e((c["aff"] or "None").replace("_"," "))}.</p>'
                       f'<p>Coauthor support · {e((c["team"] or "None").replace("_"," "))} {e(c["coauthor"] or "")}.</p>'
                       +''.join(paper_line(r)+f'<p>{e(r["raw_name"])} · {e(r["source_updated_at"])} '
                         f'· byline offset {r["author_offset"]}</p>'+item_list(r['affiliations']) for r in witnesses))
                if c['aff_left'] is not None and c['aff_right'] is not None:
                    matched=[r['affiliations'][int(c['aff_'+side])] for r,side in zip(witnesses,('left','right'))]
                    proof+='<h3>Matching raw affiliation evidence</h3>'+item_list(matched)
                destination.append(report_case('Promote merged group',incoming,why,panels,proof,detail))
                if len(created)<20 and c['final_ref'] not in displayed_creations:
                    displayed_creations.add(c['final_ref'])
                    created.append(report_case('New established profile',incoming,why,panels,proof,detail))
            else:
                incoming=max(profiles[seed,a],key=lambda r:(r.get('publication_date') or '',r['work_id']))
                detail=(f'<p>OpenAlex author ID A{seed}.</p><p class="ref"><span>Final draft reference for this byline</span>'
                        f'<code>{e(incoming["promoted_ref"] or "scitility-provisional:"+a)}</code></p>')
                destination.append(report_case('Candidate pair kept separate',incoming,REASONS[c['outcome']].replace('sampled OpenAlex ID','OpenAlex ID block'),panels,
                                              '<p>Candidate work histories and affiliations are shown above.</p>',detail))
    write_report(ROOT/'profile-additions.html','Proposed additions to established profiles',
                 f'{stats["score"]["promoted"]:,} bylines would join {stats["score"]["clusters"]:,} new established '
                 'profiles. Cases are selected by affiliation and coauthor evidence route. The reports show evidence '
                 'for both complete source profiles.',pos)
    write_report(ROOT/'new-profiles-and-rejections.html','New established profiles and declined merges',
                 f'{stats["score"]["clusters"]:,} established profiles would be created from accepted merges. '
                 f'{sum(stats["declined_pairs"].values()):,} profile-pair comparisons stayed separate in the draft. '
                 'Examples include new established profiles and declined comparisons selected by rejection reason '
                 'from a deterministic subset of OpenAlex IDs.',created+neg[:100-len(created)])
    return [dict(path='profile-additions.html',examples=len(pos)),
            dict(path='new-profiles-and-rejections.html',examples=len(created)+min(len(neg),100-len(created)),
                 new_profile_examples=len(created),rejected_examples=min(len(neg),100-len(created)))]


def cost():
    prior=read(VALIDATION/'cost-summary.json')['cumulative_estimated_usd']
    storage=read(ROOT/'temporary-storage.json')['estimated_usd_through_expiry']
    with (ROOT/'cost-ledger.csv').open() as stream:
        completed=[row for row in csv.DictReader(stream) if row['status'] in {'done','error'}]
    billed=sum(int(row['billed'] or 0) for row in completed)
    analysis=billed*RATE/TIB
    result=dict(billed_bytes=billed,bigquery_jobs=len(completed),query_errors=sum(r['status']=='error' for r in completed),
                analysis_usd=analysis,temporary_storage_upper_usd=storage,incremental_estimated_usd=analysis+storage,
                cumulative_estimated_usd=prior+analysis+storage,remaining_usd=150-prior-analysis-storage,
                vertex_ai_calls=0)
    check(result['remaining_usd']>0,'Run budget exceeded')
    save(ROOT/'cost-summary.json',result)
    return result


def summarize():
    stats=audits()
    storage_receipt(ROOT)
    outputs=render(stats)
    mapping={}
    names=dict(delta='27delta_temp',routes='26routes_temp',profiles='32profiles_temp',aliases='33aliases_changed_temp')
    sizes=read(ROOT/'temporary-storage.json')['tables']
    for key,stage in names.items():
        ref=temporary_table(read(ROOT/'results'/f'{stage}.json')['job']).replace(':','.',1)
        mapping[key]=dict(table=ref,**sizes[stage])
    mapping['scope']=next(row for row in read(FOLLOWUP/'temporary-tables.json') if row['stage']=='11work_scope_temp')
    save(ROOT/'draft-tables.json',mapping)
    base=read(BASELINE/'release.json')['dataset'].replace(':','.',1)
    directory=ROOT/'draft-sql'
    directory.mkdir(exist_ok=True)
    for template in sorted(DRAFT_SQL.glob('*.sql')):
        sql=template.read_text().replace('__BASE__',base)
        for key,row in mapping.items():
            sql=sql.replace(f'__{key.upper()}__',row['table'].replace(':','.',1))
        write_sql(directory,template.stem,sql)
    receipts=dict(state='audited_unpublished',**stats,temporary_tables_expire_by=min(
                    datetime.fromtimestamp(int(mapping[k]['expirationTime'])/1000,timezone.utc).isoformat()
                    for k in ('delta','routes','profiles','aliases')),
                  reports=outputs,cost=cost())
    save(ROOT/'review-reports.json',receipts)
    save(ROOT/'review-file-hashes.json',{r['path']:digest(ROOT/r['path']) for r in outputs})
    print(receipts,flush=True)


if __name__=='__main__':
    os.umask(0o077)
    summarize()
