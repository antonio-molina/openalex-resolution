"""Publish the approved second wave of seed-affiliation attachments."""
import os
from pathlib import Path

from .publish_seed_recheck import ROOT as BASELINE, Publication, publish
from .repeat_seed_affiliation import ROOT as REVIEW, RELEASE_REF, pins

ROOT=Path('reports/publish-seed-affiliation-repeat-2014-2026-v1')
DEST='openalex_resolution_sept26_seed_affiliation_repeat_2014_2026_v1'
ARCHIVE_SHA='cc22f161aa05c98cb07fc563a698cd57d58a33fbece685379573af3d4df51261'
RELEASE=Publication(ROOT,REVIEW,DEST,BASELINE,RELEASE_REF,pins,ARCHIVE_SHA,
                    '49delta_temp','p2_delta_numeric',repeat=True)


if __name__=='__main__':
    os.umask(0o077)
    (ROOT/'results').mkdir(mode=0o700,parents=True,exist_ok=True)
    (ROOT/'publication-ledger.jsonl').touch(exist_ok=True)
    publish(RELEASE)
