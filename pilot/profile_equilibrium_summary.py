"""Write the working profile census and audit links from validated round receipts."""
import json
from pathlib import Path

from .extract import check
from .profile_equilibrium import ROOT, LIMIT, round_path
from .publish_2026 import read


def main():
    stops=ROOT/'stop.json'
    stop=read(stops) if stops.exists() else None
    snapshots=[]
    number=0
    while (round_path(number)/'snapshot.json').exists():
        root=round_path(number)
        row=read(root/'snapshot.json')
        costs=read(root/'cost-summary.json')
        check(number==row['round'] and row['protected_moves']==0 and row['bylines']==245510500,
              'Invalid working snapshot')
        snapshots.append(dict(row,cumulative_estimated_usd=costs['cumulative_estimated_usd'],
                              incremental_estimated_usd=costs['incremental_estimated_usd']))
        number+=1
    check(snapshots,'No confirmed working snapshot')
    if stop:
        check(stop['last_completed_round']==snapshots[-1]['round'],'Stop receipt does not identify the last audited round')
    latest=snapshots[-1]
    billed=stop['cumulative_estimated_usd'] if stop else latest['cumulative_estimated_usd']
    qa=ROOT/'quality-audit/summary.json'
    if qa.exists():
        quality=read(qa)
        billed=quality['cumulative_estimated_usd']
    else:
        quality=None
    check(billed<=LIMIT,'Final estimated cost exceeds the cumulative limit')
    report=dict(latest=latest,rounds=snapshots,stop=stop,quality_controls=quality,
        cumulative_estimated_usd=billed,remaining_usd=LIMIT-billed,vertex_ai_calls=0)
    (ROOT/'summary.json').write_text(json.dumps(report,indent=2)+'\n')

    rows=['| Round | Strategy | Active profiles | Established profiles | Pending bylines | Newly established bylines | Cumulative estimated cost | Review reports |',
          '|---:|---|---:|---:|---:|---:|---:|---|']
    labels={'confirmed_draft':'Confirmed draft','subgroup':'Provisional subgroups',
            'direct':'Established-first attachments','orcid':'ORCID account index',
            'established':'Established-profile merges','cross_provisional':'Cross-ID provisional subgroups'}
    for row in snapshots:
        n=row['round']
        method=labels[row.get('method','confirmed_draft')]
        reports=(f'[Additions](round-{n:02d}/profile-additions.html) · '
                 f'[Retained or rejected](round-{n:02d}/retained-or-rejected.html)' if n
                 else '[Approved draft](../profile-subgroups-2014-2026-01/README.md)')
        rows.append(f"| [{n}](round-{n:02d}/snapshot.json) | {method} | {row['profiles']:,} | "
            f"{row['established_profiles']:,} | {row['pending']:,} | {row['newly_established']:,} | "
            f"${row['cumulative_estimated_usd']:.2f} | {reports} |")
    explanation=(
        f"The last audited working snapshot has **{latest['profiles']:,} profiles** and **{latest['pending']:,} "
        f"pending bylines**, including **{latest['pending_missing_orcid']:,}** without a usable effective ORCID. "
        f"Cumulative estimated spending is **${billed:.2f}**, leaving **${LIMIT-billed:.2f}** of the $300 cap."
    )
    if stop:
        if stop['reason']=='zero_routes_across_all_enabled_strategies':
            explanation+=' Every enabled strategy produced zero routes after the final accepted change.'
        else:
            explanation+=' The next capped stage or its storage reserve would exceed the available budget.'
    quality_line=''
    if quality:
        quality_line=(f"\nThe stored independent panel contains {quality['controls']} occurrence-pair controls. "
                      f"The audit compared {quality['controls_compared']} pairs at both snapshots. ")
        if quality['new_verified_negative_merges'] is not None:
            quality_line+=(f"It found {quality['new_verified_negative_merges']} newly linked pairs among "
                           f"{quality['negative_controls_compared']} verified negatives. ")
        quality_line+='[Control audit](quality-audit/summary.json)\n'
    (ROOT/'ROUND_COUNTS.md').write_text('# Working author-resolution census\n\n'+explanation+'\n\n'
        +'\n'.join(rows)+'\n'+quality_line+'\n[Methods and audit](README.md)\n')


if __name__=='__main__':
    main()
