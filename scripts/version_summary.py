"""Summarize raw-only transition counts and keep the works comparison separate."""
import json,pathlib
path=pathlib.Path('reports/phase-1-versions/results')
def get(key):
    return json.loads((path/(key+'.json')).read_text())
def total(rows,k='ids'):
    return sum(int(r[k]) for r in rows)
def cohort(rows):
    a={k:total(rows,k) for k in ('ids','same_known','different_known','together','together_both','any_repo','any_journal','doi_conflicts','type_change','count_change','fewer','lost_lists')}
    for old in ['journal','repository']:
        for new in ['journal','repository']:
            group=[r for r in rows if r['old_src']==old and r['new_src']==new]
            a[old+'_'+new]=total(group)
            a[old+'_'+new+'_same']=total(group,'same_known')
    a['switches']=a['journal_repository']+a['repository_journal']
    a['switch_pct']=round(100*a['switches']/a['ids'],5)
    return a
def direct(r):
    return any(r[k] in ('notice','article_review') for k in ('old_reason','new_reason'))
data=get('40raw_transitions')
pairs=[r for r in data if r['copies']=='2']
summary={
 'all_pairs':cohort(pairs),
 'both_dates_2026':cohort([r for r in pairs if r['old_2026']==r['new_2026']=='true']),
 'any_direct':cohort([r for r in pairs if direct(r)]),
 'latest_direct':cohort([r for r in pairs if r['new_reason'] in ('article_review','notice')]),
 'both_direct':cohort([r for r in pairs if all(r[k] in ('notice','article_review') for k in ('old_reason','new_reason'))]),
 'all_ids':total(data),
 'direct_ids':total([r for r in data if direct(r)]),
 'direct_singles':total([r for r in data if direct(r) and r['copies']=='1']),
 'single_both_locations':total([r for r in data if direct(r) and r['copies']=='1'],'together')
}
a=get('30audit')
summary['works_comparison_only']={k:total(a,k) for k,v in a[0].items() if v.isdigit()}
print(json.dumps(summary,indent=2))
