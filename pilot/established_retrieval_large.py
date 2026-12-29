"""Fresh, missing-ORCID-weighted validation of established-first retrieval."""
import argparse
from pathlib import Path

from .established_retrieval import ROOT as PILOT, main as run

ROOT = Path('reports/established-retrieval-validation-02')
SQL = Path(__file__).with_name('established_retrieval_large_sql')
PRIOR = PILOT/'publisher-validation'/'cost-summary.json'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--end',type=int,default=99)
    args = parser.parse_args()
    run(args.end,root=ROOT,overrides=SQL,prior_receipt=PRIOR,cap=12,
        extra_tables={'old_frame':(PILOT,'11frame_temp')})
