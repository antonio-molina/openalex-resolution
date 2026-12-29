"""Run and audit the automation-first flow on a private 1–24 authorship batch."""
import argparse
from collections import Counter, defaultdict
import os
from pathlib import Path

from . import adjudication_citations, adjudication_prompt
from .adjudication_context import verified_public_archive
from .authorship_review_cases import ROOT, prepare_batch, read
from .automation_first import POLICY, resolve_automatically
from .automation_vertex import INPUT_USD_PER_MILLION, OUTPUT_USD_PER_MILLION, PROMPT_VERSIONS, VERSION, VertexAdjudicator
from .evidence import read_extract, require
from .incremental_pilot import write
from .incremental_review import read_saved

REPORTS = ROOT/'reports'


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--batch',type=Path,default=REPORTS/'incremental-pilot-01/batch.json')
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--decisions',type=Path,default=REPORTS/'authorship-review/decisions.sqlite3')
    parser.add_argument('--vertex',action='store_true')
    parser.add_argument('--prompt-version',choices=PROMPT_VERSIONS)
    parser.add_argument('--preview-prompts',action='store_true',help='Save the exact anonymous requests locally')
    args = parser.parse_args()
    out = args.output
    out.mkdir(mode=0o700,parents=True,exist_ok=True)
    receipts = {read(p)['prompt_version'] for p in (out/'ai').glob('*.json')}
    pin = out/'prompt-version.json'
    if pin.exists():
        receipts.add(read(pin)['version'])
    require(len(receipts)<=1, 'Run directory has mixed prompt versions')
    version = args.prompt_version or next(iter(receipts),adjudication_citations.VERSION)
    require(not receipts or receipts=={version}, 'Choose a new run directory to change prompt versions')
    if not pin.exists():
        write(pin,dict(version=version))
    prior_report = ('rules-only-2014-2026-01/summary.json' if version==adjudication_prompt.VERSION
                    else 'publish-replay-2014-2026-v1/cost-summary.json')
    if version == adjudication_citations.VERSION:
        prior_report = 'orcid-deterministic-update-01/summary.json'
        published_cost = 'publish-orcid-2014-2026-v1/cost-summary.json'
        if (REPORTS/published_cost).exists():
            prior_report = published_cost
    prior = read(REPORTS/prior_report)['cumulative_estimated_usd']
    batch = read(args.batch)
    require(0 < len(batch['cases']) <= 24, 'A pilot batch must contain 1–24 authorships')
    if (out/'batch.json').exists():
        require(read(out/'batch.json') == batch, 'Pinned pilot input changed')
    else:
        write(out/'batch.json',batch)
    local = defaultdict(list)
    if batch['snapshot'].endswith('.works_raw'):
        for row in read_extract(REPORTS/'pilot-01'):
            local[row['id']].append(row)
    public = None
    if version != VERSION:
        public = (verified_public_archive(REPORTS/'validation-01/orcid')
                  if batch['snapshot'].endswith('.works_raw') else ({},{}))
    model = VertexAdjudicator(out/'ai',send=args.vertex,prior_usd=prior,version=version,
                             previews=out/'prompt-previews' if args.preview_prompts else None)
    with read_saved(args.decisions) as db:
        assignments = resolve_automatically(batch,db,adjudicate=model,raw_rows=local,public_evidence=public)
        model.send = False
        replay = resolve_automatically(dict(batch,cases=list(reversed(batch['cases']))),db,
                                       adjudicate=model,raw_rows=local,public_evidence=public)
    # A provider failure is part of the audited result. Replay completed cases from cache.
    require({x['case_id']:x for x in assignments} == {x['case_id']:x for x in replay},
            'Reversed batch replay differs')
    require(all(row['profile_ref'] and row['explanation'] for row in assignments), 'Missing authored outcome')
    pending = {r['case_id']: {k:r[k] for k in ('profile_ref','explanation','review_reason','hold')}
               for r in assignments if r['needs_review']}
    require(len({x['profile_ref'] for x in pending.values()}) == len(pending), 'Provisional reference collision')
    ordered = prepare_batch(batch)
    write(out/'assignments.json',assignments)
    write(out/'review-batch.json',dict(batch,automation_review=pending,
        cases=[item for key,item in zip(ordered,batch['cases'],strict=True) if key in pending]))
    receipts = [read(p) for p in (out/'ai').glob('*.json')]
    usage = [r.get('usage',{}) for r in receipts]
    inputs = sum(v.get('promptTokenCount',0) for v in usage)
    outputs = sum(v.get('candidatesTokenCount',0)+v.get('thoughtsTokenCount',0) for v in usage)
    cost = (inputs*INPUT_USD_PER_MILLION+outputs*OUTPUT_USD_PER_MILLION)/1e6
    summary = dict(policy=POLICY, prompt_version=version, cases=len(assignments),
        counts=dict(Counter(r['action'] for r in assignments)),
        review_reasons=dict(Counter(r['review_reason'] for r in assignments if r['needs_review'])),
        ai_status=dict(Counter(r['ai']['status'] for r in assignments)),
        ai_verdicts=dict(Counter(r['ai']['verdict'] for r in assignments if 'verdict' in r['ai'])),
        protected_holds=sum(r['hold'] for r in assignments), review_queue=len(pending),
        reused_saved_reviews=sum(r['reason']=='saved_review' for r in assignments),
        ai_requests=len(receipts), ai_prompt_tokens=inputs, ai_output_and_thinking_tokens=outputs,
        ai_receipts_without_usage=sum(not r.get('usage') for r in receipts), estimated_ai_usd=cost,
        cumulative_estimated_usd=prior+cost, remaining_usd=300-prior-cost, order_replay_equal=True)
    write(out/'summary.json',summary)
    print(summary,flush=True)


if __name__ == '__main__':
    main()
