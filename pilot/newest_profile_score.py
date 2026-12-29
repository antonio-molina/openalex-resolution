"""Score frozen newest-first cases and render two private review reports."""
from collections import Counter
import os
from html import escape
from itertools import product

from .compatible_names import compare, tokens
from .evidence import orcid, yes
from .newest_profile_pilot import ROOT
from .orcid_misalignment_evidence import clean_doi
from .provisional_seed_pilot import shared_affiliation, shared_collaborator
from .publish_2026 import read
from .scope_reconciliation import save
from .seed_affiliation_review_html import write_report


def prepare(row):
    row['account'] = orcid(row['account'])
    row['affiliations'] = row.get('affiliations') or []
    row['team'] = [dict(t, frequency=int(t['frequency']) if t.get('frequency') else 10**9)
                   for t in row.get('team', []) if t['name']
                   and compare(row['raw_name'], t['name'])[0] != 'compatible']
    return row


def accounts(rows):
    return {r['account'] for r in rows if r['account']}


def pair(source, candidate, paths, same_account):
    profiles = (source, candidate)
    left, right = (p['members'] for p in profiles)
    if any(p['held'] or p['state'] not in {'grouped', 'provisional'} for p in profiles):
        return dict(reason='active_hold_or_ineligible_profile')
    if any(len(rows) != int(p['size']) or int(p['size']) > 65 for p, rows in zip(profiles, (left,right))):
        return dict(reason='complete_history_unavailable')
    if any(yes(r['explicit_hold']) or yes(r['repeated']) for r in left + right):
        return dict(reason='active_hold_or_repeated_byline')
    if len(accounts(left + right)) > 1:
        return dict(reason='conflicting_effective_orcids')
    for key in ('w','doi'):
        keys = [{clean_doi(r[key]) if key == 'doi' else r[key] for r in rows} - {None} for rows in (left,right)]
        if keys[0] & keys[1]:
            return dict(reason='shared_work_or_doi')
    for a,b in product({r['raw_name'] for r in left}, {r['raw_name'] for r in right}):
        if compare(a,b)[0] == 'conflict':
            return dict(reason='incompatible_full_names')
    options = []
    for a,b in product(left,right):
        # A repository concept DOI and a version DOI can identify the
        # same paper. Keep them out of independent corroboration.
        left_title,right_title=tokens(a.get('title')),tokens(b.get('title'))
        if len(left_title)>=5 and left_title==right_title:
            continue
        verdict, operation = compare(a['raw_name'],b['raw_name'])
        if verdict != 'compatible':
            continue
        if same_account:
            if a['account'] and a['account'] == b['account']:
                options.append((3,a,b,operation,None,None))
            continue
        if abs(int(a['y'])-int(b['y'])) > 12:
            continue
        aff, colleague = shared_affiliation(a,b), shared_collaborator(a,b)
        same_seed = bool(a['seed'] and a['seed'] == b['seed'] and 'seed' in paths)
        if (same_seed and (aff or colleague)) or (aff and colleague):
            options.append((int(bool(aff)) + int(bool(colleague)) + int(same_seed),a,b,operation,aff,colleague))
    if not options:
        return dict(reason='no_direct_compatible_account_witness' if same_account else 'insufficient_context')
    strength,a,b,operation,aff,colleague = max(options, key=lambda x: (x[0],bool(clean_doi(x[1]['doi']) and clean_doi(x[2]['doi'])),x[1]['y'],x[2]['y']))
    return dict(reason='supported',strength=strength,left=a,right=b,name_operation=operation,
                affiliation=aff,collaborator=colleague)


def decide(case, profiles):
    source = profiles[case['profile_ref']]
    focal = next(r for r in source['members'] if (r['w'],r['k']) == (case['w'],case['k']))
    masked = case['stratum'] == 'masked_orcid'
    same_account = case['stratum'].startswith('missed_orcid')
    result = dict(case_id=case['case_id'],stratum=case['stratum'],source=case['profile_ref'],focal=focal,
                  candidate_count=int(case['candidates'] or 0),comparisons=[])
    if result['candidate_count'] > 32 or int(case['witnesses'] or 0) > 256:
        return dict(result,decision='retain',reason='candidate_search_overflow')
    source_input = dict(source, size=1, members=[dict(focal, account=None)]) if masked else source
    for hit in case.get('refs') or []:
        ref = hit['ref']
        if ref == case['profile_ref'] and not masked:
            continue
        candidate = profiles.get(ref)
        if candidate is None:
            result['comparisons'].append(dict(ref=ref,reason='complete_history_unavailable'))
            continue
        available = candidate
        if masked:
            members = [r for r in candidate['members'] if r['w'] != focal['w'] and
                       (not clean_doi(focal['doi']) or clean_doi(r['doi']) != clean_doi(focal['doi']))]
            removed = len(candidate['members']) - len(members)
            available = dict(candidate,members=members,size=int(candidate['size'])-removed)
        comparison = pair(source_input,available,hit['paths'],same_account)
        result['comparisons'].append(dict(comparison,ref=ref,state=candidate['state'],paths=hit['paths']))
    if same_account and any(c['reason'] in {
        'incompatible_full_names','complete_history_unavailable','active_hold_or_ineligible_profile',
        'active_hold_or_repeated_byline','conflicting_effective_orcids','shared_work_or_doi'
    } for c in result['comparisons']):
        return dict(result,decision='retain',reason='account_block_requires_review')
    supported = [c for c in result['comparisons'] if c['reason']=='supported']
    established = [c for c in supported if c['state']=='grouped']
    pool = sorted(established or supported,key=lambda c:(-c['strength'],c['ref']))
    if not pool:
        return dict(result,decision='retain',reason='no_supported_candidate')
    if len(pool)>1 and (same_account or pool[0]['strength']==pool[1]['strength']):
        return dict(result,decision='retain',reason='competing_supported_profiles')
    if not established and not same_account and pool[0]['strength'] < 2:
        return dict(result,decision='retain',reason='insufficient_cluster_support')
    winner = pool[0]
    return dict(result,decision='attach' if established else 'provisional_merge',winner=winner,
                margin=winner['strength']-pool[1]['strength'] if len(pool)>1 else None,
                reason='compatible_name_and_effective_orcid' if same_account else 'compatible_name_and_profile_history')


def history(profiles, ref):
    p = profiles[ref]
    rows = p['members'][:5]
    recent = ''.join(f"<li>{escape(r['title'] or 'Untitled')} ({escape(r['published'] or r['y'])})</li>" for r in rows)
    affs = sorted({a for r in p['members'] for a in r['affiliations']})
    names = sorted({r['raw_name'] for r in p['members'] if r['raw_name']})
    observed = ', '.join('-'.join(a[i:i+4] for i in range(0,16,4)) for a in sorted(accounts(p['members'])))
    return f"<p>{escape(' / '.join(names[:5]))} · {escape(observed or 'No effective ORCID')}</p><p>{escape(ref)} · {escape(p['state'] or 'unknown')} · {int(p['size'])} bylines</p><ul>{recent}</ul><p>{escape(' | '.join(affs[:10]) or 'No raw affiliation')}</p>"


def render(results,profiles,truth):
    for positive,filename,title in (
        (True,'profile-additions.html','Proposed profile additions'),
        (False,'retained-or-rejected.html','Retained provisional profiles and declined proposals'),
    ):
        cards=[]
        examples=Counter()
        for item in results:
            if (item['decision'] in ('attach','provisional_merge')) != positive:
                continue
            if examples[item['stratum']] >= 20 and not positive:
                continue
            examples[item['stratum']] += 1
            r=item['focal']
            label=truth.get(item['case_id'],{}).get('verdict','no proposal to validate')
            comparisons = ''.join(
                f"<li><details><summary>{escape(c['ref'])} · {escape(c['reason'].replace('_',' '))}</summary>"
                f"{history(profiles,c['ref']) if c['ref'] in profiles else '<p>History was outside the pilot cap.</p>'}</details></li>"
                for c in item['comparisons'][:5]
            )
            winner=item.get('winner')
            panel=history(profiles,winner['ref']) if winner else ''
            if winner:
                witness=winner['right']
                panel += f"<p>Supporting paper: {escape(witness['title'] or 'Untitled')} · {escape(witness['raw_name'] or '')}</p>"
            details = ''
            if winner:
                details = f"<p>Name evidence: {escape(winner['name_operation'].replace('_',' '))}</p>"
                if winner['affiliation']:
                    details += f"<p>Affiliation witness: {escape(winner['affiliation']['left'])} · {escape(winner['affiliation']['right'])}</p>"
                if winner['collaborator']:
                    details += f"<p>Collaborator witness: {escape(winner['collaborator']['left'])}</p>"
            search = ' '.join((r['title'] or '', r['raw_name'] or '', r['w'], item['stratum'],
                               item['reason'], *(c['ref'] for c in item['comparisons']), *r['affiliations']))
            cards.append(f"""<details class="case" data-search="{escape(search.casefold(), quote=True)}">
<summary><div><strong>{escape(r['title'] or 'Untitled')}</strong><span>{escape(r['raw_name'] or '')} · {escape(r['published'] or r['y'])}</span></div>
<div class="summary-profile"><span>{escape(item['stratum'].replace('_',' '))}</span><strong>{escape(item['decision'].replace('_',' '))}</strong></div></summary>
<div class="card-content"><section><h2>Incoming work</h2>
<p>{escape(' | '.join(r['affiliations']) or 'No raw affiliation')}</p>
<p><a href="https://openalex.org/W{escape(r['w'])}">OpenAlex W{escape(r['w'])}</a> · author position {int(r['k'])+1}</p>
<p>Source version {escape(r['ts'])}</p></section>
<section><h2>Decision and candidate evidence</h2>
<p>{escape(item['reason'].replace('_',' '))} · {escape(label)}</p>
{panel}{details}<details><summary>Candidate comparisons ({item['candidate_count']} retrieved, up to 5 shown)</summary><ul>{comparisons}</ul></details></section></div></details>""")
        write_report(ROOT/filename,title,'Newest-first rules-only pilot. Masked cases are validation controls. Results are hypothetical.',cards)


def load_truth():
    automatic=ROOT/'independent-truth.json'
    manual=ROOT/'manual-public-adjudication.json'
    findings=read(automatic) if automatic.exists() else {}
    if manual.exists():
        for case,record in read(manual).items():
            if findings.get(case,{}).get('verdict')=='unverified':
                findings[case]=record
    return findings


def main():
    profiles = {p['ref']:p for p in read(ROOT/'results/18profiles.json')}
    anchor=ROOT/'results/25anchor_profiles.json'
    if anchor.exists():
        for p in read(anchor):
            if p['ref'] not in profiles:
                profiles[p['ref']]=p
            else:
                prior=profiles[p['ref']]
                prior['members']=sorted({(r['w'],r['k']):r for r in prior['members']+p['members']}.values(),
                                        key=lambda r:(r.get('published') or '',r['w'],r['k']),reverse=True)
    guards={g['ref']:g for g in read(ROOT/'results/26profile_guards.json')}
    if set(guards)!=set(profiles):
        raise ValueError('Profile evidence and current publication guards do not reconcile')
    for p in profiles.values():
        p.update(guards[p['ref']])
        p['held'] = yes(p['held'])
        p['members'] = [prepare(r) for r in p['members']]
    cases=read(ROOT/'results/15cases.json')
    if anchor.exists():
        cases+=read(ROOT/'results/22anchor_cases.json')
    results=[decide(c,profiles) for c in cases]
    # Joint audit excludes overlapping draft operations, including two operations
    # sharing a target. Masked controls remain observational.
    use=Counter(ref for row in results if row['stratum']!='masked_orcid' and row.get('winner')
                for ref in (row['source'],row['winner']['ref']))
    for row in results:
        if row.get('winner') and row['stratum']!='masked_orcid' and any(
                use[ref]>1 for ref in (row['source'],row['winner']['ref'])):
            row.update(decision='retain',reason='overlapping_pilot_operations')
            del row['winner']
    save(ROOT/'decisions.json',results)
    render(results,profiles,load_truth())


if __name__=='__main__':
    os.umask(0o077)
    main()
