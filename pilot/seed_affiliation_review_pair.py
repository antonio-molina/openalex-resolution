"""Produce the standard pair of private decision reports for a seed-affiliation run."""
import argparse
import json
import os
from pathlib import Path

from .extract import check
from .publish_2026 import read
from .publish_missing_orcid import DEST
from .scope_reconciliation import save
from .seed_affiliation import ROOT as REVIEW
from .seed_affiliation_rejected_examples import extract as extract_rejected
from .seed_affiliation_rejected_html import render as render_rejected
from .seed_affiliation_review_examples import extract as extract_additions, snapshot
from .seed_affiliation_review_html import render as render_additions


def report_pair(run, *, render_only=False, destination=DEST, snapshot_fn=snapshot):
    if not render_only:
        extract_additions(run,destination=destination,snapshot_fn=snapshot_fn)
        extract_rejected(run,destination=destination,snapshot_fn=snapshot_fn)
    positives = render_additions(run)
    exceptions = render_rejected(run)
    summary = read(run/'summary.json')
    additions = read(run/'100-examples/selection.json')['examples']
    rejected = read(run/'100-rejected/results/selection.json')
    accepted_keys = {(r['work_id'],r['source_updated_at'],int(r['author_offset'])) for r in additions}
    rejected_keys = {(r['work_id'],r['source_updated_at'],int(r['author_offset'])) for r in rejected}
    check(not accepted_keys & rejected_keys,'An occurrence appears in both outcome reports')
    cost = read(run/'100-rejected/cost-summary.json')
    rejected_total = (summary['funnel']['targets_with_competing_profiles']
                      +summary['funnel']['targets_blocked_by_duplicate_work_or_doi'])
    index = dict(
        state=summary['state'],
        profile_additions=dict(path=str(positives.relative_to(run)),examples=len(additions),
                               outcomes=summary['audit']['proposed']),
        new_profiles_and_rejections=dict(path=str(exceptions.relative_to(run)),examples=len(rejected),
                                         new_profiles=0,rejected_proposals=rejected_total),
        cumulative_estimated_usd=cost['cumulative_estimated_usd'],remaining_usd=cost['remaining_usd'])
    save(run/'review-reports.json',index)
    return index


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',type=Path,default=REVIEW)
    parser.add_argument('--render-only',action='store_true')
    args=parser.parse_args()
    os.umask(0o077)
    print(json.dumps(report_pair(args.run,render_only=args.render_only),indent=2))


if __name__=='__main__':
    main()
