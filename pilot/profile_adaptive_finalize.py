"""Audit the composed profile histories and add raw evidence to all review panels."""
import os
from collections import Counter

from .extract import check
from .profile_adaptive import ROOT, SQL, execute, store_cost
from .profile_adaptive_review_evidence import main as enrich
from .publish_2026 import read


def main():
    os.umask(0o077)
    pins=read(ROOT/'inputs-before.json')
    result=execute('99final_integrity',(SQL/'final-integrity.sql').read_text(),pins)[0]
    check(not any(int(result[k]) for k in ('repeated_work_profiles','repeated_paper_profiles',
                                         'multiple_orcid_profiles','violated_separations')),
          'A composed profile failed structural validation')
    enrich()
    receipt=ROOT/'cost-summary.json'
    if receipt.exists():
        retained=ROOT/'cost-summary-before-review-evidence.json'
        check(not retained.exists(),'Check the previous cost receipt before refreshing')
        receipt.rename(retained)
    store_cost(pins)
    cost=read(receipt)
    rounds=[read(ROOT/f'round-{n:02d}.json') for n in range(1,11)]
    routes=Counter()
    for iteration in rounds:
        for lane in iteration['lanes']:
            routes[lane['strategy']]+=int(lane['routes'])
    retired=sum(iteration['retired'] for iteration in rounds)
    provisional=sum(iteration['retired_provisional'] for iteration in rounds)
    promoted=sum(iteration['established_bylines'] for iteration in rounds)
    lines=[
        '', '## Final audit and costs', '',
        f'The ten iterations retired {retired:,} profile references, including {provisional:,} provisional '
        f'and {retired-provisional:,} established, and promoted {promoted:,} bylines to established profiles.',
        '', f'The composed history audit covered {int(result["audited_receiving_profiles"]):,} receiving profiles '
        'and found zero repeated works, repeated papers, conflicting effective ORCIDs, or violated prior separations.',
        '', f'Total estimated cost is ${cost["estimated_usd"]:.2f} against the reset $200 budget. '
        f'Analysis accounts for ${cost["bigquery_analysis_estimated_usd"]:.2f} and one day of temporary storage '
        f'for ${cost["one_day_temporary_storage_usd"]:.2f}. The estimated balance is ${cost["remaining_usd"]:.2f}.',
        '', 'Accepted retirement routes by evidence strategy', '',
        *(f'- {name.capitalize()} · {total:,}' for name,total in routes.most_common()),
        '', '- [Final structural audit](results/99final_integrity.json)',
        '- [Cost summary](cost-summary.json)', '- [Query ledger](cost-ledger.csv)',
        '- [Replay contract](replay-contract.json)', '',
    ]
    summary=ROOT/'ROUND_COUNTS.md'
    base=summary.read_text().split('\n## Final audit and costs\n',1)[0].rstrip()
    summary.write_text(base+'\n'+'\n'.join(lines))


if __name__=='__main__':
    main()
