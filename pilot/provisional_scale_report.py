"""Verify the complete unpublished draft, render its paired reports, and total job receipts."""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
import os
from pathlib import Path

from .extract import GIB, RATE, TIB, check
from .full_export import temporary_table
from .provisional_scale import BUDGET, ROOT, RELEASE
from .publish_2026 import read, show
from .scope_reconciliation import save
from .seed_affiliation_review_html import e, item_list, key, paper_line, write_report

EXPLANATIONS = {
    'same_orcid_compatible_name': 'The incoming and supporting bylines report the same valid ORCID and compatible names.',
    'same_seed_name_affiliation_topic': 'The incoming and supporting bylines share an OpenAlex author ID, the same full name and raw affiliation, and the same primary topic.',
    'provisional_same_orcid_name': 'The works in this provisional profile report the same valid ORCID with compatible full names across all bylines.',
    'provisional_seed_affiliation_topic': 'The grouped bylines share an OpenAlex author ID, full name, informative raw affiliation, and primary topic.',
    'provisional_distinctive_team': 'The grouped bylines match on full name, informative raw affiliation, primary topic, and two distinctive collaborators with established identities.',
    'provisional_split_distinct_accounts': 'Distinct valid ORCIDs and incompatible full names, corroborated on separate works, support separate profiles.',
    'retained_provisional_after_supported_split': 'Other bylines in this provisional profile matched established identities. This byline keeps the original provisional reference.',
    'provisional_singleton': 'This byline keeps a separate provisional profile pending stronger identity evidence.',
}
LABELS = {'existing_attachment':'Attachment to established profile','provisional_group':'Merged provisional profile',
          'provisional_split':'New provisional partition','rejected_duplicate':'Attachment declined by work or DOI guard',
          'competing_existing_profiles':'Multiple established profiles qualified','provisional_singleton':'Separate provisional profile'}


def one(root, stage):
    return {k:int(v) for k,v in read(root/'results'/f'{stage}.json')[0].items()}


def totals(root):
    cohort=one(root,'14inventory_audit')
    attachments=one(root,'29established_audit')
    clusters=read(root/'results/36cluster_audit.json')
    splits=one(root,'41split_delta_audit')
    draft=one(root,'44draft_totals')
    funnel=one(root,'45resolution_funnel')
    projected=read(root/'results/43draft_audit.json')
    membership=one(root,'58membership_audit')
    check(membership['bad_witness']==0 and membership['attachments']==attachments['attachments']
          and membership['prior_declined_positions']==membership['prior_declined_still_provisional']==1,
          'An attachment lost its exact supporting byline or changed the earlier duplicate decision')
    news=read(root/'results/57journal_selection_keys.json')
    check(len(news)==9401 and len({r['work_id'] for r in news})==9401
          and sum(int(r['authors_count']) for r in news)==cohort['newly_eligible'],'Journal-priority archive is incomplete')
    groups={r['reason_code']:{k:int(v) for k,v in r.items() if k!='reason_code'} for r in clusters}
    check(all(r['invalid']==0 and r['profiles']==r['self_anchors'] for r in groups.values()),'Invalid group anchors')
    check(splits['invalid']==0 and draft['uses_retired_reference']==0
          and all(int(r['invalid'])==0 for r in projected),'Invalid draft assignments')
    check(draft['bylines']==cohort['positions'] and draft['unchanged_linked_holds']==cohort['assigned_holds']
          and draft['provisional_bylines']==cohort['provisional']-attachments['attachments']+splits['reassigned_bylines'],
          'Draft does not reconcile with the full audited cohort')
    check(attachments['attachments']==attachments['orcid_attachments']+attachments['context_attachments']
          and attachments['unique_candidate_proposals']==attachments['attachments']+attachments['duplicate_guard_rejections'],
          'Established-profile match funnel does not reconcile')
    check(not any(funnel[k] for k in ('duplicate_existing_delta','duplicate_provisional_delta','duplicate_split_delta')),
          'Duplicate position in a decision overlay')
    grouped=sum(r['bylines'] for r in groups.values())
    check(draft['provisional_profiles']==draft['provisional_bylines']-grouped+sum(r['profiles'] for r in groups.values())
          -splits['reassigned_bylines']+splits['new_partitions'],'Provisional profile counts do not reconcile')
    return dict(inventory=cohort,attachments=attachments,provisional_groups=groups,splits=splits,draft=draft,
                unresolved_signals=funnel,established_conflicts=read(root/'results/38split_audit.json'),
                retraction_coverage=read(root/'results/56retraction_coverage.json'),membership_audit=membership)


def receipts(root):
    with (root/'cost-ledger.csv').open() as stream:
        jobs=list(csv.DictReader(stream))
    check({r['job'] for r in jobs if r['status']=='submitted'}==
          {r['job'] for r in jobs if r['status'] in {'done','error'}},'Unreconciled jobs in the cost ledger')
    billed=sum(int(r['billed'] or 0) for r in jobs if r['status'] in {'done','error'})

    def inspect(path):
        table=temporary_table(read(path)['job'])
        obj=show(table)
        size=int(obj['numBytes'])
        duration=(int(obj['expirationTime'])-int(obj['creationTime']))/1000
        return dict(stage=path.stem,table=table,rows=int(obj['numRows']),bytes=size,
                    expiration_ms=int(obj['expirationTime']),storage_upper_usd=size/GIB*duration/(30*86400)*0.10)

    with ThreadPoolExecutor(max_workers=5) as pool:
        objects=list(pool.map(inspect,sorted((root/'results').glob('*_temp.json'))))
    storage=sum(o['storage_upper_usd'] for o in objects)
    total=billed*RATE/TIB+storage
    check(total<BUDGET,'New budget limit exceeded')
    save(root/'temporary-tables.json',objects)
    return dict(billed_bytes=billed,bigquery_jobs=len({r['job'] for r in jobs if r['status']=='done'}),
                analysis_usd=billed*RATE/TIB,storage_upper_usd=storage,total_usd=total,
                limit_usd=BUDGET,remaining_usd=BUDGET-total,vertex_ai_calls=0)


def make_reports(root, summary):
    def rows(stage):
        return read(root/'results'/f'{stage}.json')

    names={key(r):r for r in rows('50review_names')}
    affiliations={key(r):r['affiliations'] for r in rows('51review_affiliations')}
    papers=defaultdict(list)
    for r in rows('49review_headers'):
        occurrence=key(r)
        check(occurrence in names and occurrence in affiliations,'Review byline lost raw evidence')
        papers[r['case_id']].append(dict(r,**{f:names[occurrence][f] for f in ('raw_name','raw_orcid')},
                                         affiliations=affiliations[occurrence]))
    profiles=defaultdict(list)
    for r in rows('53review_profile_details'):
        profiles[r['case_id']].append(r)
    cases=rows('52review_cases')
    valid=one(root,'80finish')
    check(valid['report_cases']==valid['report_incoming_rows']==len(cases),'Sample case keys do not reconcile')
    additions=[]
    exceptions=[]
    for row in cases:
        case=row['case_id']
        incoming=[p for p in papers[case] if p['role']=='incoming']
        check(len(incoming)==1,'Expected one exact incoming byline')
        paper=incoming[0]
        label=LABELS[row['outcome']]
        explanation=EXPLANATIONS.get(row['reason_code'])
        if row['outcome']=='rejected_duplicate':
            explanation='The proposed profile already has this work or DOI, or more than one incoming byline competed for the same work or DOI.'
        elif row['outcome']=='competing_existing_profiles':
            explanation='The matching evidence supported more than one established profile, so this byline retained a provisional reference.'
        potential=[]
        for p in profiles[case]:
            recent=[work for work in papers[case] if work['role']=='recent' and work['profile_ref']==p['profile_ref']]
            check(len(recent)<=5,'Too many recent works')
            af=sorted({a for work in papers[case] if work['profile_ref']==p['profile_ref'] for a in work['affiliations']})
            potential.append(f'<section><h2>{e(p["canonical_name"])} · {e(p["orcid"])}</h2><p>{e(p["profile_ref"])} · '
                             f'{e(p["works"])} works · {e(p["first_year"])}–{e(p["last_year"])}</p>'
                             f'<h3>Observed affiliations on the displayed works</h3>{item_list(af)}'
                             '<h3>Recent works</h3>'+''.join(paper_line(work) for work in recent)+'</section>')
        witness=''.join(f'{paper_line(work)}<p>{e(work["raw_name"])}</p>{item_list(work["affiliations"])}'
                        for work in papers[case] if work['role'] in {'established_witness','provisional_anchor','supporting_byline'})
        search=' '.join(str(v or '') for v in (label,paper['raw_name'],paper['title'],row['final_ref'],row['account'],*paper['affiliations']))
        html=(f'<details class="case" data-search="{e(search.casefold())}"><summary>{e(label)} · {e(paper["raw_name"])}</summary>'
              f'<div class="card-content"><section>{paper_line(paper)}<p>{e(paper["raw_name"])} · {e(paper["raw_orcid"])} '
              f'· source {e(paper["source_updated_at"])} · byline {int(paper["author_offset"])+1}</p>{item_list(paper["affiliations"])}</section>'
              f'<section><h2>Decision and evidence</h2><p>{e(explanation)}</p><p>{e(row["final_ref"])}</p>{witness}</section>'
              +''.join(potential)+'</div></details>')
        (additions if row['outcome']=='existing_attachment' else exceptions).append(html)
    count=summary['attachments']['attachments']
    entries={}
    for kind,filename,title,description,cards,outcomes in (
        ('profile_additions','profile-additions.html','Attachments to established profiles',
         f'{count:,} attachments. Examples are stratified by match rule and publication year.',additions,count),
        ('new_profiles_and_rejections','new-profiles-and-rejections.html','Provisional profiles and declined proposals',
         'Examples are stratified by outcome, reason and year. Up to five candidates per case.',exceptions,
         summary['draft']['provisional_bylines']),
    ):
        write_report(root/filename,title,description,cards)
        entries[kind]=dict(path=filename,examples=len(cards),byline_outcomes=outcomes)
    entries['new_profiles_and_rejections'].update(
        provisional_profiles=summary['draft']['provisional_profiles'],
        competing_established_positions=summary['attachments']['competing_positions'],
        duplicate_guard_rejections=summary['attachments']['duplicate_guard_rejections'],
        split_partitions=summary['splits'].get('new_partitions',summary['splits'].get('split_profiles',0)))
    save(root/'review-reports.json',entries)


def write_projection(root):
    refs={r['stage']:r['table'].replace(':','.',1) for r in read(root/'temporary-tables.json')}
    baseline=read(RELEASE/'release.json')['dataset'].replace(':','.',1)
    reasons='\n'.join(f"WHEN '{reason}' THEN '{message}'" for reason,message in EXPLANATIONS.items())
    source=f"""WITH destination AS (
  SELECT CONCAT('https://openalex.org/W',CAST(w AS STRING)) AS work_id,ts AS source_updated_at,
         k AS author_offset,* EXCEPT(ts,k)
  FROM `{refs['42draft_index_temp']}`
)
SELECT q.work_id,q.source_updated_at,q.author_offset,q.profile_ref,q.profile_state,q.reason_code,
       CASE WHEN s.w IS NOT NULL THEN TO_JSON(s)
            WHEN m.w IS NOT NULL THEN TO_JSON(m)
            WHEN p.w IS NOT NULL THEN TO_JSON(p)
            ELSE a.evidence END AS evidence,
       IF(s.w IS NULL AND m.w IS NULL AND p.w IS NULL AND q.reason_code!='provisional_singleton',a.explanation,
          CASE q.reason_code
            {reasons}
            ELSE a.explanation END) AS explanation
FROM destination q
LEFT JOIN `{baseline}.authorship_assignments` a USING(work_id,source_updated_at,author_offset)
LEFT JOIN `{refs['28established_delta_temp']}` m ON q.w=m.w AND q.author_offset=m.k AND q.source_updated_at=m.ts
LEFT JOIN `{refs['35provisional_delta_temp']}` p ON q.w=p.w AND q.author_offset=p.k AND q.source_updated_at=p.ts
LEFT JOIN `{refs['40split_delta_temp']}` s ON q.w=s.w AND q.author_offset=s.k AND q.source_updated_at=s.ts
"""
    redirect_template=Path(__file__).with_name('provisional_scale_sql')/'draft_provisional_redirects.template'
    redirects=redirect_template.read_text().replace('__DRAFT__',refs['42draft_index_temp'])
    for filename,sql in (('draft_assignments.sql',source),('draft_provisional_redirects.sql',redirects)):
        path=root/filename
        if path.exists():
            check(path.read_text()==sql,'Draft projection changed')
        else:
            path.write_text(sql)


def compact_positions(records):
    n=0
    for record in records:
        members=record['members']
        if isinstance(members,dict):
            members=[members['temp']]
        check(members and 'reason' in record['header'] and all(len(member)==3 for member in members),
              'Malformed position or missing decision reason')
        n+=len(members)
    return n


def main():
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive',action='store_true')
    args=parser.parse_args()
    summary=totals(ROOT)
    if args.archive:
        from .recheck_seed_archive import archive
        count=(summary['attachments']['attachments']+summary['splits']['reassigned_bylines']
               +sum(group['bylines'] for group in summary['provisional_groups'].values()))
        archive(ROOT,stage='59compact_archive_temp',audit_stage='60compact_archive_audit',
                positions=count,approved=count,page_size=512,record_counter=compact_positions)
        return
    make_reports(ROOT,summary)
    cost=receipts(ROOT)
    write_projection(ROOT)
    save(ROOT/'summary.json',dict(state='audited_unpublished',**summary,cost=cost))
    print(read(ROOT/'summary.json'),flush=True)


if __name__=='__main__':
    main()
