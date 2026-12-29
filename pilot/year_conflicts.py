"""Archive every flagged published anchor as private JSON Lines."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from .extract import PROJECT, bq, check


def export(root):
    results = root/'results'
    job = json.loads((results/'36anchor_review_temp.json').read_text())['job']
    summary = json.loads((results/'30conflict_counts.json').read_text())[0]
    expected = int(summary['anchors_flagged_for_review'])
    response = bq('show','-j',job)
    check(response.returncode==0,'Anchor review job unavailable')
    t = json.loads(response.stdout)['statistics']['query']['ddlTargetTable']
    check(t['projectId']==PROJECT and t['datasetId'].startswith('_'),'Wrong anchor review table')
    table = f"{PROJECT}:{t['datasetId']}.{t['tableId']}"
    target = root/'anchor_review.jsonl'
    check(not target.exists(),'Anchor review already archived')
    working = root/'anchor_review.incomplete.jsonl'
    seen = set()
    counts = dict(name_or_work_conflict=0,cross_year_doi=0,accepted_2025=0)
    with working.open('w') as f:
        for index in range(0,expected,10000):
            size = min(10000,expected-index)
            response = bq('head','--table','--start_row='+str(index),'--max_rows='+str(size),table)
            check(response.returncode==0,f'Could not read review page {index}')
            rows = json.loads(response.stdout)
            check(len(rows)==size,'Anchor review page truncated')
            for row in rows:
                ref = row['published_ref']
                check(ref not in seen,'Duplicate published anchor')
                seen.add(ref)
                for flag in ('name_or_work_conflict','cross_year_doi'):
                    counts[flag] += row[flag] is True or row[flag]=='true'
                counts['accepted_2025'] += int(row['accepted_2025'])>0
                f.write(json.dumps(row,separators=(',',':'))+'\n')
    check(len(seen)==expected and counts==dict(
        name_or_work_conflict=int(summary['anchors_with_global_conflict']),
        cross_year_doi=int(summary['anchors_with_cross_year_doi']),
        accepted_2025=int(summary['anchors_extended_with_a_flag'])),'Review archive count discrepancy')
    working.replace(target)
    with target.open('rb') as f:
        digest=hashlib.file_digest(f,'sha256').hexdigest()
    receipt=dict(rows=len(seen),sha256=digest,flags=counts,job=job)
    (root/'anchor-review-receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(json.dumps(receipt),flush=True)


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser()
    parser.add_argument('run_directory',type=Path)
    export(parser.parse_args().run_directory)
