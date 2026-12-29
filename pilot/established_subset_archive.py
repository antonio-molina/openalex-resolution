"""Archive current work evidence and existing redirects for the established draft."""
from concurrent.futures import ThreadPoolExecutor
import os

os.environ.setdefault('OPENALEX_COMPETING_RUN','reports/established-subsets-01')

from . import competing_profile_scale_archive as impl

impl.TABLES['aliases'] = ('34aliases_temp','previous_ref,profile_ref',
                          'previous_ref TEXT PRIMARY KEY,profile_ref TEXT NOT NULL')


def fetch(kind):
    impl.archive(kind,compact=kind=='works')


if __name__ == '__main__':
    os.umask(0o077)
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(fetch,('profiles','contests','aliases','works')))
