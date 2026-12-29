"""Reconcile the scoped institution review and measured BigQuery cost."""
import argparse
import csv
import json
import os
from pathlib import Path

from .extract import check
from .history_audit import costs
from .institution_scale import ROOT, stage_result
from .institution_scale_archive import BUNDLE, REASONS, lookup
from .institution_scale_profiles import BUNDLE as PROFILE_BUNDLE
from .publish_2025 import save
from .publish_2026 import digest, read


def review(root,cloud_only):
    scope = {k:int(v) for k,v in stage_result(root,'12scope_check')[0].items()}
    evidence = {k:int(v) for k,v in stage_result(root,'27evidence_check')[0].items()}
    archive = {k:int(v) for k,v in stage_result(root,'31archive_check')[0].items()}
    parity = {k:int(v) for k,v in stage_result(root,'33pilot_check')[0].items()}
    guards = {k:int(v) for k,v in stage_result(root,'35hold_guard')[0].items()}
    position = {k:int(v) for k,v in stage_result(root,'29position_counts')[0].items()}
    check(not scope['invalid'] and scope['works']==scope['distinct_works']
          and scope['eligible_works']==archive['works']==archive['distinct_works']
          and scope['eligible_positions']==archive['authorships'],'Published input scope or reviewed archive coverage mismatch')
    check(not evidence['invalid'] and evidence['raw_inputs']==evidence['decided_raw']
          and evidence['linked_inputs']==evidence['linked_mappings']==evidence['decided_linked']
          and evidence['input_claims']==evidence['decisions']==archive['explicit_claims'],
          'The review lost raw or linked affiliation offsets')
    check(not parity['errors'] and not guards['violations'] and not guards['missing_source_codes'],
          'Pilot parity, original disposition or protection gate failed')
    check(stage_result(root,'02release')==stage_result(root,'38release')
          and read(root/'sources-before.json')==read(root/'sources-after.json'),'Published input pin changed')
    reasons = {REASONS[r['reason']]:dict(claims=int(r['claims']),proposals=int(r['proposals']),
                                       institutions=int(r['institutions'])) for r in stage_result(root,'28reasons')}
    check(sum(v['claims'] for v in reasons.values())==archive['explicit_claims']
          and position['explicit_positions']<=archive['authorships'],'Review decisions do not reconcile')
    metrics = dict(works=archive['works'],authorships=archive['authorships'],explicit_claims=archive['explicit_claims'],
                   proposals=sum(v['proposals'] for v in reasons.values()),
                   held_claims=sum(reasons.get(REASONS[c],{}).get('claims',0) for c in ('H','T','C','D')),
                   unresolved_explicit_claims=sum(reasons.get(REASONS[c],{}).get('claims',0) for c in ('U','M')),
                   positions_without_explicit_claims=archive['authorships']-position['explicit_positions'],
                   positions_with_proposals=position['positions_with_proposals'])
    check(metrics['proposals']+metrics['held_claims']+metrics['unresolved_explicit_claims']==archive['explicit_claims'],
          'Claims have unmatched decision codes')
    profiles = {k:int(v) for k,v in stage_result(root,'37profile_check')[0].items()}
    check(not profiles['errors'] and profiles['claims']<=metrics['proposals'], 'Profile rollup does not reconcile')
    local = None
    local_profiles = None
    if not cloud_only:
        local_profiles = read(root/'profile-archive-receipt.json')
        profile_file = root/PROFILE_BUNDLE
        check(profile_file.is_file() and local_profiles['bytes']==profile_file.stat().st_size
              and local_profiles['sha256']==digest(profile_file)
              and local_profiles['job']==stage_result(root,'36xprofile_institutions_temp')['job']
              and local_profiles['verified_shards']==len(stage_result(root,'37xprofile_shards'))
              and all(local_profiles[k]==profiles[k] for k in ('pairs','profiles','claims')),
              'Local profile rollup differs from the verified review')
        local = read(root/'archive-receipt.json')
        bundle = root/BUNDLE
        check(bundle.is_file() and local['bytes']==bundle.stat().st_size
              and local['sha256']==digest(bundle)
              and local['job']==stage_result(root,'30packed_temp')['job']
              and local['verified_shards']==len(stage_result(root,'32archive_shards'))
              and all(local[k]==archive[k] for k in ('works','authorships','explicit_claims')),
              'Local archive differs from the verified review')
        # Check sample decisions using the published work key and original array offsets.
        for example in stage_result(root,'34review_examples'):
            key = int(example['work_num'])
            info = lookup(root,str(key))
            exact = [r for r in info['positions'] if r['author_offset']==int(example['author_offset'])]
            check(len(exact)==1 and any(a.get('proposal')==example.get('proposal')
                  and a['reason']==REASONS[example['reason']]
                  and a.get('raw_offsets')==[int(k) for k in example['raw_offsets']]
                  and a.get('linked_offsets')==[int(k) for k in example['linked_offsets']]
                  for a in exact[0]['claims']), 'Archive lookup differs from reviewed source offsets')
    return dict(**costs(root),**metrics,scope=scope,evidence=evidence,reasons=reasons,
                position_counts=position,hold_checks=guards,pilot_parity=parity,profile_rollup=profiles,
                archive=local,profile_archive=local_profiles)


def examples(root):
    results = stage_result(root,'34review_examples')
    with (root/'review-examples.csv').open('w',newline='') as f:
        columns = ('work_id','author_offset','publication_date','raw','raw_offsets','linked_offsets',
                   'reason','proposal','proposed_institution','candidates')
        writer = csv.DictWriter(f,fieldnames=columns,extrasaction='ignore')
        writer.writeheader()
        for row in results:
            converted = dict(row,work_id='https://openalex.org/W'+str(row['work_num']),reason=REASONS[row['reason']])
            for k in ('candidates','raw_offsets','linked_offsets'):
                converted[k] = json.dumps(row[k],ensure_ascii=False)
            writer.writerow(converted)


if __name__=='__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument('--root',type=Path,default=ROOT)
    parser.add_argument('--cloud-only',action='store_true')
    args = parser.parse_args()
    audited = review(args.root,args.cloud_only)
    save(args.root/('cloud-audit.json' if args.cloud_only else 'audit.json'),audited)
    examples(args.root)
    print(json.dumps({k:v for k,v in audited.items() if not isinstance(v,(dict,list))},indent=2))
