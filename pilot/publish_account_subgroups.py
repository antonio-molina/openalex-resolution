"""Publish the approved ORCID subgroup routes through the shared account-index publisher."""
import os
from pathlib import Path

from . import publish_account_index as publisher
from .account_subgroups import BASE, ROOT

if __name__=='__main__':
    os.umask(0o077)
    publisher.BASE=BASE
    publisher.REVIEW=ROOT
    publisher.ROOT=Path('reports/publish-account-subgroups-2014-2026-v1')
    publisher.DEST='openalex_resolution_sept26_account_subgroups_2014_2026_v1'
    publisher.REASON_CODE='compatible_indexed_orcid_subgroup_v1'
    publisher.DESCRIPTION='Reviewed OpenAlex 2014–2026 ORCID subgroup matches. Validation is recorded in release_manifest.'
    publisher.APPROVED={
        'review-reports.json':'220ed418ce7517274f99dc531229341ac8484fd3b828add51eb074bd80d14f18',
        'summary.json':'5b4ed5b3043bf2f06887d245c9f2917644a9da4725d4f2fdef1d8f4df0c7f115',
        'archive-receipt.json':'64fcffae7077a17e404161d389bee290add5ca3f0ebc823fcc6765dacfcf2eb4',
        'sql/draft_assignment_projection.sql':'ff97f80175ae28dcc231350f2df9e910fed2ab039fda1559bd5079f811637328',
    }
    publisher.publish()
