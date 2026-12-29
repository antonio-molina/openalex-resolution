"""Publish the reviewed 365,853 attachments from the second repeat."""
from functools import partial
import os
from pathlib import Path

from .publish_seed_recheck import Publication, publish
from .repeat_seed_affiliation import NEXT, pins

ROOT = Path('reports/publish-seed-affiliation-repeat-02-2014-2026-v1')
DEST = 'openalex_resolution_sept26_seed_affiliation_repeat_02_2014_2026_v1'
RELEASE = Publication(
    ROOT, NEXT.root, DEST, NEXT.release, NEXT.release_ref, partial(pins, NEXT),
    '91565b9586f2e5dbb11488c09c35276ef6532aa6e54d11accc2b8938df42947b',
    '49delta_temp', 'p2_delta_numeric', repeat=True, checkpoint_groups=True,
)


if __name__ == '__main__':
    os.umask(0o077)
    (ROOT/'results').mkdir(mode=0o700,parents=True,exist_ok=True)
    (ROOT/'publication-ledger.jsonl').touch(exist_ok=True)
    publish(RELEASE)
