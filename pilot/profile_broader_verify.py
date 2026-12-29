"""Verify the completed unpublished replay from local archive receipts."""
from collections import Counter
import gzip
import json

from .extract import check
from .profile_broader_scale import ROOT
from .publish_2026 import digest, read
from .scope_reconciliation import save


def archive_rows(name):
    zipped=ROOT/f'{name}.jsonl.gz'
    receipt=read(ROOT/f'{name}-archive.json')
    check(digest(zipped)==receipt['sha256'],f'The archived bytes changed for {name}')
    with gzip.open(zipped,'rt') as stream:
        count=0
        for line in stream:
            count+=1
            yield json.loads(line)
    check(count==receipt['rows'],f'The archived row count differs for {name}')


def main():
    plan=read(ROOT/'followup-replay.json')
    first=read(ROOT/'round-07.json')
    last=plan['rounds'][-1]
    expected=first['before']['profiles']
    after=first['census'] if last==7 else read(ROOT/f'round-{last:02d}.json')['after']
    redirects={}
    counts=Counter()
    exact_positions=set()
    for number in plan['rounds']:
        retirement='retired-reference-delta' if number==7 else f'round-{number:02d}-redirect-transport'
        attachment='byline-attachment-draft' if number==7 else f'round-{number:02d}-attachment-transport'
        current={r['source']:r['target'] for r in archive_rows(retirement)}
        check(not (set(current)&redirects.keys()),'A reference was retired in more than one round')
        check(not (set(current.values())&(set(current)|redirects.keys())),
              'An archived route points to a source already retired at that checkpoint')
        redirects.update(current)
        counts[str(number)]=len(current)
        for move in archive_rows(attachment):
            key=(int(move['w']),int(move['k']),int(move['source_updated_at_us']))
            check(key not in exact_positions and move['explanation'] and move['witnesses'],
                  'An exact-position move was duplicated or is missing its explanation or proof')
            exact_positions.add(key)
    check(expected-after['active_profiles']==len(redirects),'The complete profile counts and redirect archives disagree')
    save(ROOT/'local-replay-audit.json',dict(rounds=plan['rounds'],net_retired=len(redirects),
         exact_attachment_positions=len(exact_positions),retirements_by_round=dict(counts),
         final_active_profiles=after['active_profiles'],final_provisional_bylines=after['provisional_bylines'],
         final_bylines=after['bylines'],published=False))


if __name__=='__main__':
    main()
