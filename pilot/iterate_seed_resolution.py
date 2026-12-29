"""Run bounded rules-only resolution rounds from the newly published reviewed repeat."""
import argparse
from functools import partial
import json
import os
from pathlib import Path
import subprocess
import sys

from . import publish_competing_profiles as competing_publish
from . import repeat_seed_affiliation as seed
from .extract import RATE, TIB, check
from .publish_2026 import digest, read
from .publish_seed_recheck import Publication, publish
from .publish_seed_repeat_next import ROOT as START

ROOT = Path('reports/seed-affiliation-iteration-01')
BUDGET = 300
ROUND_ALLOWANCE = 28
SEED_ONLY_ALLOWANCE = 20.5


def command(module, *args, environment=None):
    subprocess.run([sys.executable,'-m',f'pilot.{module}',*map(str,args)],
                   env=environment,check=True)


def competing_round(path, inputs):
    environment = os.environ | {'OPENALEX_COMPETING_RUN': str(path)}
    if not (path/'summary.json').exists():
        command('competing_profile_scale','--end',33,'--seed',inputs.root,'--baseline',inputs.release,
                environment=environment)
        command('competing_profile_scale','--cost',environment=environment)
        commands = [('profiles',), ('contests',), ('works','--compact')]
        # These readers only touch distinct SQLite archives and immutable BigQuery results.
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=3) as pool:
            jobs = [pool.submit(command,'competing_profile_scale_archive',*args,environment=environment)
                    for args in commands]
            for job in jobs:
                job.result()
        command('competing_profile_scale_score',environment=environment)
    return read(path/'summary.json')


def prepare_publication(root):
    (root/'results').mkdir(mode=0o700,parents=True,exist_ok=True)
    (root/'publication-ledger.jsonl').touch(exist_ok=True)


def write_status(path, status):
    pending = path.with_suffix('.pending')
    pending.write_text(json.dumps(status, indent=2)+'\n')
    pending.replace(path)


def iterate(limit):
    ROOT.mkdir(mode=0o700,parents=True,exist_ok=True)
    overview = ROOT/'rounds.json'
    status = read(overview) if overview.exists() else dict(rounds=[],start_release=str(START),vertex_ai_calls=0)
    if status['rounds'] and status['rounds'][-1]['action'] in {'no_new_suggestions','budget_gate'}:
        return
    baseline = Path(status['rounds'][-1]['release']) if status['rounds'] else START
    for number in range(len(status['rounds'])+1,limit+1):
        record = read(baseline/'release.json')['manifest']
        prior = read(baseline/'cost-summary.json')['cumulative_estimated_usd']
        prefer_seed = bool(status['rounds'] and status['rounds'][-1]['action']=='competing_merge')
        available=BUDGET-prior
        if available < SEED_ONLY_ALLOWANCE:
            status.update(state='budget_gate',remaining_usd=BUDGET-prior,last_release=str(baseline))
            write_status(overview,status)
            return
        wave = ROOT/f'round-{number:02}'
        inputs = seed.PassInputs(wave/'seed',record['release_id'],baseline)
        competitions = wave/'competing'
        target = wave/'release'
        destination = f'openalex_resolution_sept26_rules_cycle_{number:02}_2014_2026_v1'
        status.update(state='running',active_round=number,last_release=str(baseline))
        write_status(overview,status)
        if not (inputs.root/'summary.json').exists() or not (inputs.root/'results/59archive_check.json').exists():
            seed.main_run(59,inputs)
        if not (inputs.root/'review-reports.json').exists():
            seed.costs(inputs)
            seed.reports(inputs)
        seed_summary = read(inputs.root/'summary.json')
        proposals = seed_summary['audit']['proposed']
        contest_count = seed_summary['funnel']['targets_with_competing_profiles']
        assess_competing = bool(contest_count and available>=ROUND_ALLOWANCE and not (prefer_seed and proposals))
        merged = competing_round(competitions,inputs) if assess_competing else dict(redirects=0,appended=0,relocated=0)
        checkpoint = (competitions/'cost-summary.json' if assess_competing else inputs.root/'review-reports.json')
        remaining = BUDGET-read(checkpoint)['cumulative_estimated_usd']
        row = dict(round=number,baseline=str(baseline),seed_review=str(inputs.root),seed_proposals=proposals,
                   competing_positions=contest_count,competing_review=str(competitions) if assess_competing else None,
                   competing_assessed=assess_competing,
                   new_redirects=merged['redirects'],competing_attachments=merged['appended'],
                   relocated=merged['relocated'],release=str(baseline),published_attachments=0)
        if not proposals and not merged['redirects'] and not merged['appended']:
            stop='budget_gate' if contest_count and not assess_competing else 'no_new_suggestions'
            status['rounds'].append(row|dict(remaining_usd=remaining,action=stop,
                                           estimated_round_usd=available-remaining))
            status.update(state=stop,remaining_usd=remaining)
            write_status(overview,status)
            return
        if remaining < 6:
            status.update(state='budget_gate_before_publication',remaining_usd=remaining,unpublished=row)
            write_status(overview,status)
            return
        if merged['redirects'] or merged['appended']:
            action = 'competing_merge'
            attached = merged['appended']
            if not (target/'release.json').exists():
                prepare_publication(target)
                competing_publish.publish(competing_publish.Publication(
                    target,competitions,destination,baseline,inputs.destination,merged['draft_sha256'],incremental=True))
        else:
            action = 'seed_attachments'
            attached = proposals
            if not (target/'release.json').exists():
                if not (inputs.root/'archive/manifest.json').exists():
                    seed.archive(inputs)
                prepare_publication(target)
                publish(Publication(target,inputs.root,destination,baseline,inputs.release_ref,partial(seed.pins,inputs),
                    digest(inputs.root/'archive/manifest.json'),'49delta_temp','p2_delta_numeric',repeat=True,
                    budget_checkpoint=checkpoint))
        after = read(target/'cost-summary.json')['cumulative_estimated_usd']
        row.update(action=action,release=str(target),published_attachments=attached,
                   estimated_round_usd=after-prior,remaining_usd=BUDGET-after)
        status['rounds'].append(row)
        status.update(last_release=str(target),remaining_usd=BUDGET-after)
        write_status(overview,status)
        baseline = target
    status.update(state='round_limit')
    write_status(overview,status)


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--limit',type=int,default=10)
    args = parser.parse_args()
    check(1<=args.limit<=10,'Round count must be between 1 and 10')
    iterate(args.limit)
