"""Private BigQuery extracts -> checked occurrence records. No researcher linkage here."""
import json
import re
import unicodedata
from collections import Counter


def norm(text):
    return ' '.join(unicodedata.normalize('NFKC', text or '').casefold().split())


def orcid(text):
    value = re.sub(r'^HTTPS?://(WWW\.)?ORCID\.ORG/', '', (text or '').strip().upper())
    value = re.sub(r'[-\s]', '', value)
    if not re.fullmatch(r'[0-9]{15}[0-9X]', value):
        return None
    acc = 0
    for digit in value[:15]:
        acc = (acc + int(digit))*2 % 11
    return value if value[-1] == '0123456789X'[(12-acc) % 11] else None


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def yes(value):
    return value is True or value == 'true'


def key(row):
    return row['id'], row['ts'], int(row['k'])


def check_blocks(rows, counts):
    require(len(rows) == len({key(r) for r in rows}), 'Duplicate occurrence')
    require(Counter(r['block'] for r in rows) == counts, 'Incomplete name block')
    require(all(int(r['frequency']) == counts[r['block']] for r in rows), 'Frequency mismatch')
    latest = {}
    for r in rows:
        require(latest.setdefault(r['id'],r['ts']) == r['ts'], 'Multiple current versions')
        require(0 <= int(r['k']) < int(r['n']), 'Invalid author offset')


def read_extract(root):
    def get(stem):
        return json.loads((root/'results'/(stem+'.json')).read_text())

    require(get('01metadata') == get('26metadata'), 'Source changed during extraction')
    audit = get('25audit')[0]
    require(int(audit['errors']) == 0, 'Array alignment failure')
    blocks = get('18blocks')
    counts = {b['block']:int(b['n']) for b in blocks}
    require(len(counts) == int(audit['blocks']) == len(blocks), 'Block count mismatch')
    rows = get('20context')
    check_blocks(rows, counts)
    require(len(rows) == int(audit['expected']), 'Occurrence count mismatch')
    history = get('21versions')
    prior = {r['id']:r for r in history}
    require(len(history)==len(prior)==int(audit['earlier_versions']), 'History mismatch')
    require(len(prior)+len({r['id'] for r in rows})==int(audit['version_count']), 'Version mismatch')
    arrays = get('24affiliations')
    affiliations = {key(r):r for r in arrays}
    require(len(affiliations)==len(arrays), 'Duplicate affiliation row')
    large = get('27large_history')
    extras = {key(r) for r in large}
    require(len(extras)==len(large) and len(large)==sum(int(v['n']) for v in history if int(v['n'])>100),
            'Large history count mismatch')
    comparisons = {v['id']:v for v in get('28version_checks')}
    require(set(comparisons)=={r['id'] for r in rows}, 'Missing version comparisons')
    for v in history:
        if int(v['n'])>100:
            require(all((v['id'],v['ts'],k) in extras for k in range(int(v['n']))), 'Partial large history')
        if int(v['n']) <= 100:
            require(len(v['earlier_byline']) == int(v['n']), 'Partial earlier byline')
            for k in range(int(v['n'])):
                require((v['id'],v['ts'],k) in affiliations, 'Partial earlier evidence')
    for row in rows:
        a = affiliations[key(row)]
        row['raw_affiliations'] = [x['element'] for x in a['affs']]
        row['catalog'] = a['institutions']
        old = prior.get(row['id'])
        row['earlier'] = old['ts'] if old else None
        row['version_flags'] = []
        changes = comparisons[row['id']]
        require(int(changes['versions'])==1+int(bool(old)), 'Unexpected version count')
        row['changes'] = [k for k,val in changes.items() if k.endswith('_change') and yes(val)]
        if old:
            require(old['latest']==row['ts'] and old['ts']<row['ts'], 'Stale current version')
            if yes(old['flag']) or old['kind']=='retraction':
                row['version_flags'].append('earlier_sensitive')
            if old['doi']!=row['doi'] or not yes(old['eligible']):
                row['version_flags'].append('bibliography_changed')
            if yes(changes['raw_change']) or int(old['n'])!=int(row['n']):
                row['version_flags'].append('byline_review')
            if yes(changes['aff_change']) or yes(changes['inst_change']):
                row['version_flags'].append('affiliation_review')
    return rows
