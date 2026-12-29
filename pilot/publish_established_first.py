"""Publish the approved established-first draft using the shared merge publisher."""
import os
from pathlib import Path

from . import publish_post_correction as publisher
from .established_first import BASE, ROOT

if __name__=='__main__':
    os.umask(0o077)
    publisher.BASE=BASE
    publisher.REVIEW=ROOT
    publisher.ROOT=Path('reports/publish-established-first-2014-2026-v1')
    publisher.DEST='openalex_resolution_sept26_established_first_2014_2026_v1'
    publisher.APPROVED={
        'review-reports.json':'0639ed8f5539e6c45718abe2a1a369a70e77f0fe8ba8264eb4a1e4c4eefe4fa0',
        'draft-sql/authorship_assignments.sql':'c33a79782284623a8365e5346d988da9400ab7bc5ddd2d02f5dc54c6f3cb1c34',
        'draft-sql/profile_redirects.sql':'097eab6ff77088e2bf29762283ba9b6de8166344bf9d341d65d75960455ee974',
    }
    publisher.publish(established_first=True)
