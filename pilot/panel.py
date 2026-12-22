"""Freeze the strict block roster for a later full-input refresh (offline SQL generation)."""
import argparse
import hashlib
import json
from pathlib import Path
import re
from .evidence import require


def render(blocks):
    require(0<len(blocks)<=124,'Panel outside pilot scope')
    require(len({x['block'] for x in blocks})==len(blocks),'Duplicate block')
    entries = []
    for r in sorted(blocks,key=lambda x:x['block']):
        label = r['stratum']
        require(re.fullmatch('[a-z_]+',label),'Unexpected label')
        fingerprint = hashlib.sha256(r['block'].encode()).hexdigest()
        entries.append(f"STRUCT('{fingerprint}' AS signature, '{label}' AS stratum)")
    return """CREATE TEMP TABLE chosen_blocks AS
WITH panel AS (
 SELECT * FROM UNNEST([
 """+',\n '.join(entries)+"""
 ])
)
SELECT block,COUNT(*) n,COUNT(DISTINCT seed) seeds,ANY_VALUE(stratum) stratum
FROM universe JOIN panel ON LOWER(TO_HEX(SHA256(block)))=signature
GROUP BY block
"""


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('previous',type=Path)
    parser.add_argument('target',type=Path)
    args = parser.parse_args()
    blocks = json.loads((args.previous/'results/18blocks.json').read_text())
    args.target.mkdir(mode=0o700,parents=True,exist_ok=True)
    with (args.target/'17blocks_temp.sql').open('x') as out:
        out.write(render(blocks))


def verify_sql(blocks):
    body = render(blocks).split(' AS\n',1)[1]
    return """WITH refreshed AS (
""" + body + """)
SELECT COUNT(*) blocks,SUM(a.n) occurrences,
 COUNTIF(a.n IS DISTINCT FROM b.n OR a.seeds IS DISTINCT FROM b.seeds
 OR a.stratum IS DISTINCT FROM b.stratum) differences
FROM refreshed a FULL JOIN chosen_blocks b USING(block)
"""
