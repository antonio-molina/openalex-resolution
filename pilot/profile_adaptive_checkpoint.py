"""Archive the last audited round and diagnose bottlenecks without assigning new bylines."""
import os

from .extract import check
from .likely_match_scale_archive import archive
from .profile_adaptive import ROOT, SQL, OUTWARD, execute, store_cost
from .profile_adaptive_review_evidence import main as enrich
from .publish_2026 import digest, read
from .scope_reconciliation import save


def main():
    os.umask(0o077)
    limit=int((ROOT/'STOP_AFTER_ROUND').read_text())
    pins=read(ROOT/'inputs-before.json')
    latest=read(ROOT/f'round-{limit:02d}.json')
    check(latest['round']==limit and not latest['invalid'],'The checkpoint has not passed the round audit')
    current=f'{limit:02d}'
    previous=f'{limit-1:02d}'
    def query(file):
        return (SQL/file).read_text().replace('__R__',current).replace('__P__',previous)
    verified=execute('80checkpoint_integrity',query('final-integrity.sql').replace('ar_m10',f'ar_m{current}'),pins)[0]
    check(not any(int(verified[k]) for k in ('repeated_work_profiles','repeated_paper_profiles',
                                         'multiple_orcid_profiles','violated_separations')),
          'The checkpoint failed its independent structural audit')
    for prefix,name in ((81,'funnel'),(82,'overlap'),(83,'names')):
        execute(f'{prefix}diagnose_{name}',query(f'diagnose-{name}.sql'),pins)
    routes=' UNION ALL '.join(f"""SELECT a,b,strategy,best.reason AS rule,score,explanation,
 best.aw AS source_work,best.ak AS source_offset,UNIX_MICROS(best.ats) AS source_updated_at_us,
 best.bw AS witness_work,best.bk AS witness_offset,UNIX_MICROS(best.bts) AS witness_updated_at_us,{n} AS iteration
 FROM ar_y{n:02d}""" for n in range(1,limit+1))
    execute('84checkpoint_routes_temp','CREATE TEMP TABLE ar_checkpoint_routes AS\n'+routes,pins)
    execute('85checkpoint_map_temp',f'CREATE TEMP TABLE ar_checkpoint_map AS\nSELECT * FROM ar_m{current}',pins)
    archive('84checkpoint_routes_temp','profile-route-delta',latest['mapped'],root=ROOT)
    archive('85checkpoint_map_temp','flattened-redirect-delta',latest['mapped'],root=ROOT)
    save(ROOT/'replay-contract.json',dict(input=OUTWARD.name,input_sha256=digest(OUTWARD/'summary.json'),
         round=limit,scope_bylines=latest['bylines'],published=False,
         rule='Apply routes in iteration order to the audited outward profile reference. The last applicable route supplies the final explanation. Compose older redirect targets through the flattened delta and preserve existing sources.'))
    enrich()
    receipt=ROOT/'cost-summary.json'
    if receipt.exists():
        interim=ROOT/'cost-summary-before-review-evidence.json'
        check(not interim.exists(),'Check the previous cost receipt before refreshing')
        receipt.rename(interim)
    store_cost(pins)


if __name__=='__main__':
    main()
