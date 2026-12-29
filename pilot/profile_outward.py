"""Start from established identities and search outward for provisional bylines."""
import argparse
from pathlib import Path

from .established_retrieval import main
from .established_retrieval_large import ROOT as PRIOR
from .likely_match_convergence import ROOT as CONVERGENCE

ROOT = Path('reports/profile-outward-pilot-01')
SQL = Path(__file__).with_name('profile_outward_sql')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--end',type=int,default=99)
    parser.add_argument('--retrieval-only',action='store_true',help='Stop after retrieval for inspection')
    args = parser.parse_args()
    main(args.end,root=ROOT,overrides=SQL,prior_receipt=PRIOR/'cost-summary.json',cap=4.96,storage_reserve=.13,
         use_base_sql=False,extra_tables={
             'catalog':(CONVERGENCE,'14profiles_temp'),
             'final_catalog':(CONVERGENCE,'46profile_audit_temp'),
         })

    if args.end>=90 and not args.retrieval_only:
        from .profile_outward_merges import main as merge_evaluation
        from .profile_outward_merge_plan import plan
        from .profile_outward_merge_report import main as merge_report
        merge_evaluation()
        plan()
        merge_report()
