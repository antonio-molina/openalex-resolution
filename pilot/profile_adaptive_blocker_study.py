"""Measure retrieval coverage and exact name witnesses without changing the checkpoint."""
import os

from .extract import check
from .profile_adaptive import ROOT, SQL, execute, store_cost
from .publish_2026 import read


def main():
    os.umask(0o077)
    limit=int((ROOT/'STOP_AFTER_ROUND').read_text())
    pins=read(ROOT/'inputs-before.json')
    for prefix,name in ((86,'coverage'),(87,'cover-sheet'),(88,'account-witnesses')):
        text=(SQL/f'diagnose-{name}.sql').read_text()
        text=text.replace('__R__',f'{limit:02d}').replace('__P__',f'{limit-1:02d}')
        execute(f'{prefix}diagnose_{name.replace("-","_")}',text,pins)
    receipt=ROOT/'cost-summary.json'
    if receipt.exists():
        retained=ROOT/'cost-summary-before-blocker-study.json'
        check(not retained.exists(),'Previous study receipt already exists')
        receipt.rename(retained)
    store_cost(pins)


if __name__=='__main__':
    main()
