"""Summarize the audited second-pass results and billed usage."""
import argparse
from collections import Counter
import csv
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import unicodedata

from .compatible_names import compare
from .extract import GIB, RATE, TIB, check
from .publish_2026 import read
from .rules_only_audit import collect_sizes
from .scope_reconciliation import save
from .seed_affiliation import ROOT


def affiliation_tokens(text):
    normalized = unicodedata.normalize('NFKC',text).casefold()
    return re.findall(r'[^\W_]+',normalized)


def summarize(root):
    folder = root/'results'
    config = read(root/'run-settings.json')
    inventory = {key:int(value) for key,value in read(folder/'17inventory.json')[0].items()}
    review = {key:int(value) for key,value in read(folder/'50audit.json')[0].items()}
    preliminary = {key:int(value) for key,value in read(folder/'30audit.json')[0].items()}
    funnel = {row['gate']:int(row['positions']) for row in read(folder/'51funnel.json')}
    final = {key:int(value) for key,value in read(folder/'53final_audit.json')[0].items()}
    fingerprints = {key:int(value or 0) for key,value in read(folder/'56fingerprint.json')[0].items()}
    operations = Counter()
    for row in read(folder/'52annual.json'):
        operations[row['name_operation']] += int(row['proposed'])
    sample = read(folder/'55review_sample.json')
    for row in sample:
        check(compare(row['raw_name'],row['peer_raw_name'])[0]=='compatible'
              and affiliation_tokens(row['raw_affiliation'])==affiliation_tokens(row['peer_raw_affiliation']),
              'A sampled proposal failed an independent local normalization check')
    proposed = review['proposed']
    check(proposed==final['changed']==fingerprints['n']==funnel['targets_proposed_for_attachment']
          ==sum(operations.values())==review['unique_positions'] and final['missing']==0,
          'Final audit, proposal counts, and fingerprints do not reconcile')
    check(funnel['targets_with_name_and_affiliation_match']==funnel['targets_with_unique_match']
          +funnel['targets_with_competing_profiles']
          and funnel['targets_with_unique_match']==proposed+funnel['targets_blocked_by_duplicate_work_or_doi'],
          'The candidate funnel does not reconcile')
    check(read(root/'inputs-before.json')==read(root/'inputs-after.json'),'Published input pins changed')
    with (root/'cost-ledger.csv').open() as stream:
        ledger = list(csv.DictReader(stream))
    jobs = [r for r in ledger if r['status'] in {'done','error'} and r['billed']]
    check({r['job'] for r in ledger if r['status']=='submitted'}=={r['job'] for r in jobs},
          'Unreconciled BigQuery jobs')
    sizes = read(folder/'temp_sizes.json')
    tables = {r['purpose'] for r in jobs if r['status']=='done' and r['purpose'].endswith('_temp')}
    check(set(sizes)==tables and int(sizes['49delta_temp']['numRows'])==proposed,
          'Temporary receipts do not account for the full proposal table')
    billed = sum(int(r['billed']) for r in jobs)
    cost = billed*RATE/TIB
    storage = sum(int(t['numBytes'])/GIB*max(0,int(t['expirationTime'])-int(t['creationTime']))
                  /(30*86400*1000)*0.10 for t in sizes.values())
    spent = config['prior_usd']+cost+storage
    report = dict(state='tested_unpublished',baseline_release=config['baseline'],inventory=inventory,audit=review,
                  original_tokenization_proposals=preliminary['proposed'],
                  funnel=funnel,final=final,name_operations=dict(operations),fingerprints=fingerprints,
                  expiration=datetime.fromtimestamp(int(sizes['49delta_temp']['expirationTime'])/1000,
                                                   tz=timezone.utc).isoformat(),
                  proposal_job=read(folder/'49delta_temp.json')['job'],
                  review_sample_rows=len(sample),
                  missing_orcid_remaining=inventory['targets']-proposed,
                  coverage=proposed/inventory['targets'],billed_bytes=billed,bigquery_jobs=len(jobs),
                  analysis_usd=cost,temporary_storage_upper_usd=storage,incremental_estimated_usd=cost+storage,
                  cumulative_estimated_usd=spent,remaining_usd=300-spent,vertex_ai_calls=0,publisher_requests=0)
    save(root/'summary.json',report)
    return report


if __name__=='__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=ROOT)
    parser.add_argument('--summary-only',action='store_true',help='Reconcile the test without looking up review examples')
    args=parser.parse_args()
    if not (args.output/'results/temp_sizes.json').exists():
        collect_sizes(args.output)
    print(json.dumps(summarize(args.output),indent=2))
    if not args.summary_only:
        from .seed_affiliation_review_pair import report_pair

        print(json.dumps(report_pair(args.output),indent=2))
