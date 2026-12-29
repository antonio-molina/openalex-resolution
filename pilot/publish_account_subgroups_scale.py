"""Publish the reviewed remaining complete-link subgroup moves."""
import os
from pathlib import Path

from . import publish_account_index as publisher
from .account_subgroups import SCALE_BASE, SCALE_ROOT

if __name__=='__main__':
    os.umask(0o077)
    publisher.BASE=SCALE_BASE
    publisher.REVIEW=SCALE_ROOT
    publisher.ROOT=Path('reports/publish-account-subgroups-scale-2014-2026-v1')
    publisher.DEST='openalex_resolution_sept26_account_subgroups_scale_2014_2026_v1'
    publisher.REASON_CODE='compatible_indexed_orcid_subgroup_scale_v1'
    publisher.DESCRIPTION='Reviewed OpenAlex 2014–2026 compatible subgroups from the remaining complete-link deferrals. Validation is recorded in release_manifest.'
    publisher.APPROVED={
        'review-reports.json':'0074cd3e4d1ed59c373a5325a7cf2355ade068942f6fd6ee7ae72d8eec3941a4',
        'summary.json':'ed2b6a157d47c1e5c4a0057523dca941359e8d8fe0e9d125fed0d024b1a901c8',
        'archive-receipt.json':'8c88554c4062bc9093127b69152eeb26a81dd4f382b8ccea05eb75342a88459f',
        'sql/draft_assignment_projection.sql':'f4c73cc01af8025b1526ad1a3978dd20bf70d98dd467040e1ec9b8826e2878be',
    }
    publisher.publish()
