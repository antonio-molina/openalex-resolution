"""Confirm and iterate evidence-backed profile routes under a cumulative budget."""
import argparse
import csv
import json
import os
from pathlib import Path
import subprocess

from .extract import GIB, HEADER, PROJECT, RATE, REGION, TIB, check, run
from .full_export import temporary_table
from .publish_2026 import digest, read, show
from .publish_replay import write_sql
from .publish_seed_promotions import metadata
from .scope_reconciliation import save

ROOT=Path('reports/profile-equilibrium-2014-2026-01')
BASE=Path('reports/publish-cross-id-2014-2026-v1')
APPROVED=Path('reports/profile-subgroups-2014-2026-01')
SQL=Path(__file__).with_name('profile_equilibrium_sql')
PRIOR=read(APPROVED/'cost-summary.json')['cumulative_estimated_usd']
LIMIT=300
ROUND_STORAGE_RESERVE=1.5


def result(root,stage):
    return read(root/'results'/f'{stage}.json')


def round_path(number):
    return ROOT/f'round-{number:02d}'


def ref_of(root,stage):
    return temporary_table(result(root,stage)['job']).replace(':','.',1)


def fingerprint(ref):
    obj=show(ref.replace('.',':',1))
    check(obj['location']==REGION and obj['type']=='TABLE','Unexpected working table')
    return {k:obj[k] for k in ('numRows','numBytes','etag','creationTime','expirationTime','schema') if k in obj}


def ledger(root):
    with (root/'cost-ledger.csv').open() as stream:
        return list(csv.DictReader(stream))


def prior_for(number):
    if not number:
        return PRIOR
    return read(round_path(number-1)/'cost-summary.json')['cumulative_estimated_usd']


def runner(number,refs):
    root=round_path(number)
    (root/'results').mkdir(mode=0o700,parents=True,exist_ok=True)
    (root/'sql').mkdir(mode=0o700,exist_ok=True)
    if not (root/'cost-ledger.csv').exists():
        (root/'cost-ledger.csv').write_text(HEADER+'\n')
    pins={ref:fingerprint(ref) for ref in refs.values()}
    save(root/'inputs-before.json',metadata(pins))
    prior=prior_for(number)
    save(root/'budget-plan.json',dict(prior=prior,cumulative_limit_usd=LIMIT,storage_reserve_usd=ROUND_STORAGE_RESERVE,
                                     rule='rules_only',region=REGION))

    def execute(stage,text=None):
        sql=(SQL/f'{stage}.sql').read_text() if text is None else text
        for label,ref in refs.items():
            sql=sql.replace(f'__{label.upper()}__',ref)
        path=write_sql(root/'sql',stage,sql)
        if not (root/'results'/f'{stage}.json').exists():
            run(root,prior,path,extra_reads=pins,analysis_limit=LIMIT-prior-ROUND_STORAGE_RESERVE,
                cumulative_limit=LIMIT,storage_reserve=ROUND_STORAGE_RESERVE,allow_temp_function=True)
        else:
            check(any(row['purpose']==stage and row['status']=='done' and row['sha256']==digest(path)
                      for row in ledger(root)),'Saved stage lacks a matching receipt')
        return result(root,stage)

    def complete():
        after=metadata(pins)
        check(after==read(root/'inputs-before.json'),'A pinned working input changed during the round')
        save(root/'inputs-after.json',after)
        bytes_held=sum(int(fingerprint(ref_of(root,p.stem))['numBytes'])
                       for p in (root/'results').glob('*_temp.json'))
        storage=bytes_held/GIB*0.10/30
        billed=sum(int(r['billed'] or 0) for r in ledger(root))
        analysis=billed*RATE/TIB
        check(storage<=ROUND_STORAGE_RESERVE and prior+analysis+storage<=LIMIT,'Round storage or cumulative budget exceeded')
        save(root/'cost-summary.json',dict(analysis_usd=analysis,billed_bytes=billed,logical_bytes=bytes_held,
             one_day_storage_estimated_usd=storage,cumulative_estimated_usd=prior+analysis+storage,
             incremental_estimated_usd=analysis+storage,remaining_usd=LIMIT-prior-analysis-storage,vertex_ai_calls=0))

    execute('10start','SELECT 1 AS session_ready\n')
    return execute,complete


def confirm():
    archive=read(APPROVED/'draft-archive.json')
    check(digest(APPROVED/'subgroup-draft.jsonl.gz')==archive['sha256'],'Approved local archive changed')
    positions=ref_of(APPROVED,'11positions_temp')
    draft=ref_of(APPROVED,'22draft_temp')
    check(draft==archive['table'].replace(':','.',1),'Approved warehouse draft changed')
    root=round_path(0)
    execute,complete=runner(0,dict(positions=positions,draft=draft))
    draft_audit={k:int(v) for k,v in execute('11verify_draft')[0].items()}
    check(not draft_audit.pop('invalid') and draft_audit==archive['counts'],'Approved draft failed reconciliation')
    execute('12routes_temp')
    routes={k:int(v) for k,v in execute('13routes_audit')[0].items()}
    check(not routes['invalid'] and not routes['intermediate_targets'] and routes['routes']==routes['unique_sources'],
          'Approved routes overlap or contain an intermediate reference')
    snapshot={k:int(v) for k,v in execute('14overlay_audit')[0].items()}
    base=read(BASE/'release.json')['manifest']
    check(snapshot['bylines']==base['authorships'] and snapshot['active_holds']==base['existing_assigned_holds']
          and snapshot['all_protected']==1018691 and not snapshot['protected_moves']
          and snapshot['newly_established']==draft_audit['attached_bylines']
          and snapshot['pending']==base['provisional_bylines']-snapshot['newly_established']
          and snapshot['profiles']==base['established_profiles']+base['provisional_profiles']-routes['routes']
          and snapshot['established_profiles']==base['established_profiles'],'Approved after-state differs from audit')
    execute('15applied_temp')
    check(int(fingerprint(ref_of(root,'15applied_temp'))['numRows'])==snapshot['bylines'],
          'Materialized bylines differ from the approved overlay')
    complete()
    save(root/'snapshot.json',snapshot|dict(round=0,established_bylines=snapshot['bylines']-snapshot['pending'],
         provisional_profiles=snapshot['profiles']-snapshot['established_profiles'],removed_profiles=routes['routes'],
         positions_round=0,positions_stage='15applied_temp',method='confirmed_draft',published=False))
    print(read(root/'snapshot.json'),flush=True)


def validate_overlay(overlay, routes, previous, expected_attachments, established_merges=False):
    check(not routes['invalid'] and not routes['intermediate_targets']
          and routes['routes']==routes['unique_sources'],'Profile routes are ambiguous or chained')
    check(overlay['bylines']==previous['bylines'] and overlay['active_holds']==previous['active_holds']
          and overlay['all_protected']==previous['all_protected'] and not overlay['protected_moves']
          and overlay['newly_established']==expected_attachments
          and overlay['pending']==previous['pending']-overlay['newly_established']
          and overlay['profiles']==previous['profiles']-routes['routes']
          and overlay['established_profiles']==previous['established_profiles']-(routes['routes'] if established_merges else 0),
          'A proposed route violates a byline, hold, profile or status invariant')


def iterate(number,method):
    from .profile_subgroup_scale import SQL as GROUP_SQL

    previous=read(round_path(number-1)/'snapshot.json')
    old=ref_of(round_path(previous.get('positions_round',0)),previous.get('positions_stage','15applied_temp'))
    root=round_path(number)
    refs=dict(positions=old)
    if method=='established':
        refs['headers']=ref_of(Path('reports/cross-id-scale-2014-2026-01'),'17headers_temp')
    if method=='cross_provisional':
        refs['aff_dict']=ref_of(Path('reports/cross-id-scale-2014-2026-01'),'15affiliation_dictionary_temp')
        refs['teams']=ref_of(Path('reports/post-correction-rules-01'),'25teams_temp')
    execute,complete=runner(number,refs)
    if method=='subgroup':
        for name in ('12profiles_temp','13buckets_temp','14groups_temp','15supported_temp',
                     '16anchors_temp','17matches_temp','18collisions_temp','19summary'):
            text=(GROUP_SQL/f'{name}.sql').read_text()
            if name=='12profiles_temp':
                text=text.replace('sub_positions','`__POSITIONS__`')
            elif name!='14groups_temp' and name!='17matches_temp':
                text=text.replace('sub_positions','`__POSITIONS__`')
            execute(name,text)
        audit=result(root,'19summary')[0]
        check(int(audit['positions'])==previous['bylines'] and int(audit['provisional'])==previous['pending']
              and int(audit['held'])==previous['all_protected'] and int(audit['invalid'])==0,'Subgroup preflight differs')
        execute('20reports',(GROUP_SQL/'20reports.sql').read_text())
        execute('22draft_temp',(GROUP_SQL/'22draft_temp.sql').read_text())
        execute('23routes_temp',(SQL/'12routes_temp.sql').read_text().replace('`__DRAFT__`','sub_draft'))
        expected_attachments=int(audit['attached_bylines'] or 0)
    elif method=='direct':
        execute('12profiles_temp',(GROUP_SQL/'12profiles_temp.sql').read_text().replace('sub_positions','`__POSITIONS__`'))
        for stage in ('13direct_postings_temp','14direct_candidates_temp','15direct_unique_temp','15b_saturated_temp',
                      '16direct_blocks_temp','17direct_draft_temp','18direct_audit','20direct_reports','23direct_routes_temp'):
            execute(stage)
        audit=result(root,'18direct_audit')[0]
        check(int(audit['invalid'])==0,'Established-first proof failed')
        expected_attachments=int(audit['attached_bylines'] or 0)
    elif method=='orcid':
        from .provisional_seed_scale_udf import name_source
        from .account_subgroups import SQL as ACCOUNT_SQL

        for stage in ('12account_frame_temp','13account_histories_temp','14account_payload_temp'):
            execute(stage)
        js=name_source()+'\n'+(ACCOUNT_SQL/'cluster.js').read_text()
        execute('15account_udf',"CREATE TEMP FUNCTION eq_account_cluster(payload STRING) RETURNS STRING "
                +"LANGUAGE js AS r"+chr(39)*3+"\n"+js+chr(39)*3+"\n")
        for stage in ('16account_decisions_temp','17account_draft_temp','18account_audit',
                      '20account_reports','23account_routes_temp'):
            execute(stage)
        audit=result(root,'18account_audit')[0]
        check(int(audit['invalid'])==0,'Account route proof failed')
        expected_attachments=int(audit['attached_bylines'] or 0)
    elif method=='established':
        execute('12profiles_temp',(GROUP_SQL/'12profiles_temp.sql').read_text().replace('sub_positions','`__POSITIONS__`'))
        manual=read(Path('reports/established-subsets-01/review-constraints.json'))
        execute('13est_buckets_temp',(SQL/'13est_buckets_temp.sql').read_text().replace(
            '__MANUAL__',json.dumps(sorted({item['kept_separate'] for item in manual}))))
        for stage in ('14est_pairs_temp','15est_unique_temp','16est_blocked_temp','17est_draft_temp',
                      '18est_audit','20est_reports','23est_routes_temp'):
            execute(stage)
        audit=result(root,'18est_audit')[0]
        check(int(audit['invalid'])==0,'Established merge proof failed')
        expected_attachments=0
    elif method=='cross_provisional':
        execute('12profiles_temp',(GROUP_SQL/'12profiles_temp.sql').read_text().replace('sub_positions','`__POSITIONS__`'))
        for stage in ('12b_rare_teams_temp','12c_raw_context_keys_temp','13cross_provisional_buckets_temp','14cross_provisional_groups_temp',
               '15cross_provisional_supported_temp','17cross_provisional_draft_temp',
               '18cross_provisional_audit','20cross_provisional_reports','23cross_provisional_routes_temp'):
            execute(stage)
        audit=result(root,'18cross_provisional_audit')[0]
        check(int(audit['invalid'])==0,'Cross-ID provisional proof failed')
        expected_attachments=0
    else:
        raise ValueError(f'Unsupported strategy {method}')
    audit_stage='24routes_audit'
    audit_sql=(SQL/'13routes_audit.sql').read_text()
    if method=='established':
        audit_stage='24b_established_routes_audit'
        audit_sql=audit_sql.replace("NOT STARTS_WITH(r.previous_ref,'scitility-provisional:')",
          "STARTS_WITH(r.previous_ref,'scitility-provisional:') OR STARTS_WITH(r.target,'scitility-provisional:')")
    routes={k:int(v) for k,v in execute(audit_stage,audit_sql)[0].items()}
    overlay=(SQL/'14overlay_audit.sql').read_text()
    if method=='established':
        overlay=overlay.replace('COUNTIF(r.established)',"COUNTIF(r.established AND p.state='provisional')"
          ).replace("p.state!='provisional'","p.state!='grouped'",1)
    snapshot={k:int(v) for k,v in execute('25overlay_audit',overlay)[0].items()}
    validate_overlay(snapshot,routes,previous,expected_attachments,established_merges=method=='established')
    positions_round,positions_stage=previous.get('positions_round',0),previous.get('positions_stage','15applied_temp')
    if routes['routes']:
        execute('26applied_temp',(SQL/'15applied_temp.sql').read_text())
        check(int(fingerprint(ref_of(root,'26applied_temp'))['numRows'])==snapshot['bylines'],
              'Materialized bylines differ from the audited overlay')
        positions_round,positions_stage=number,'26applied_temp'
    complete()
    save(root/'snapshot.json',snapshot|dict(round=number,method=method,positions_round=positions_round,
        positions_stage=positions_stage,established_bylines=snapshot['bylines']-snapshot['pending'],
        provisional_profiles=snapshot['profiles']-snapshot['established_profiles'],
        removed_profiles=routes['routes'],published=False))
    stats=read(root/'snapshot.json')
    from .profile_equilibrium_reports import render
    render(root,method,stats)
    print(f'Round {number} ({method}) | profiles {stats["profiles"]:,} | established profiles '
          f'{stats["established_profiles"]:,} | pending bylines {stats["pending"]:,} | '
          f'newly established bylines {stats["newly_established"]:,} | retired references {stats["removed_profiles"]:,}',
          flush=True)


BASE_METHODS=('subgroup','direct','orcid','established')
METHODS=('cross_provisional',)+BASE_METHODS


def method_for(number):
    if number<=13:
        return BASE_METHODS[(number-1)%len(BASE_METHODS)]
    return METHODS[(number-14)%len(METHODS)]


def unattended():
    if not (round_path(0)/'snapshot.json').exists():
        confirm()
    number=1
    quiet_methods=set()
    while True:
        root=round_path(number)
        method=method_for(number)
        snapshot=root/'snapshot.json'
        if not snapshot.exists():
            if LIMIT-prior_for(number)<=ROUND_STORAGE_RESERVE:
                save(ROOT/'stop.json',dict(reason='remaining_budget_protects_storage_reserve',last_completed_round=number-1,
                    cumulative_estimated_usd=prior_for(number),limit_usd=LIMIT))
                return
            try:
                iterate(number,method)
            except SystemExit:
                history=ledger(root)
                last=history[-1]
                if not (last['status']=='blocked' and int(last['dry_bytes'])<=100*GIB):
                    raise
                billed=sum(int(row['billed'] or 0) for row in history)
                logical=sum(int(fingerprint(ref_of(root,p.stem))['numBytes'])
                            for p in (root/'results').glob('*_temp.json'))
                storage=logical/GIB*0.10/30
                total=prior_for(number)+billed*RATE/TIB+storage
                check(total<=LIMIT,'Cumulative budget exceeded')
                save(ROOT/'stop.json',dict(reason='next_capped_stage_would_exceed_the_budget',
                    last_completed_round=number-1,blocked_round=number,blocked_stage=last['purpose'],
                    completed_analysis_usd=billed*RATE/TIB,temporary_storage_usd=storage,
                    cumulative_estimated_usd=total,limit_usd=LIMIT,
                    planned_next_stage_maximum_usd=int(last['cap'])*RATE/TIB))
                print(f'Stopped after round {number-1}. The next capped stage would exceed the budget.',flush=True)
                return
        stats=read(snapshot)
        check(stats['method']==method,'Working round uses an unexpected method')
        if not (root/'review-reports.json').exists():
            from .profile_equilibrium_reports import render
            render(root,method,stats)
        if stats['removed_profiles'] or stats['newly_established']:
            quiet_methods.clear()
        else:
            quiet_methods.add(method)
        if quiet_methods==set(METHODS):
            save(ROOT/'stop.json',dict(reason='zero_routes_across_all_enabled_strategies',
                last_completed_round=number,cumulative_estimated_usd=read(root/'cost-summary.json')['cumulative_estimated_usd'],
                limit_usd=LIMIT))
            print(f'Equilibrium verified after round {number}. All enabled strategies returned zero routes.',flush=True)
            return
        number+=1


def main():
    os.umask(0o077)
    check(subprocess.check_output(['gcloud','config','get-value','project'],text=True).strip()==PROJECT,
          'Unexpected Cloud project')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--confirm-only',action='store_true')
    parser.add_argument('--round',type=int)
    parser.add_argument('--unattended',action='store_true')
    parser.add_argument('--method',default='subgroup')
    args=parser.parse_args()
    if args.unattended:
        unattended()
    elif args.round is not None:
        iterate(args.round,args.method)
    else:
        confirm()


if __name__=='__main__':
    main()
