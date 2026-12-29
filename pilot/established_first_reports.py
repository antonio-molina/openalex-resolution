"""Render and verify the private established-first review."""
from . import post_correction_reports as report
from .established_first import BASE, ROOT

if __name__=='__main__':
    report.BASE=BASE
    report.ROOT=ROOT
    report.main(established_first=True)
