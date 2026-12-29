"""Second-version Gemini evidence contract and grounded response checks."""
from .evidence import require

VERSION = 'author-comparison-v2'
OUTPUT_LIMIT = 1024
PROMPT_LIMIT = 22000
PROMPT = """Decide whether one anonymous author entry on a paper belongs to one of the supplied candidate profiles. This is scholarly author disambiguation. Return a recommendation for review, using only the supplied comparisons. Candidate indices and each candidate's peer indices start at zero. Peer rows represent distinct papers already attributed to that candidate.

Compare alternatives before choosing one. Start with author-specific identifiers and name compatibility.
- A valid raw account match together with a compatible full name is strong evidence. An authenticated publisher account at the exact author position is strong evidence when the names are compatible. A publisher-reported position without authentication is weaker.
- A work listed by the public ORCID profile owner corroborates the DOI. It does not by itself establish the author position. A publisher or other party's ORCID deposit can repeat the same source; do not count it as independent evidence.
- Name operations distinguish exact normalization, punctuation, diacritics, reordered tokens, initials and omissions, one-token edits, incompatible names and missing evidence. A shortened name may fit more than one person. A one-token edit alone is inconclusive.

Inspect the affiliations and collaborators together on individual peer rows. Consistency across separate papers is stronger than one team appearing multiple times. Even two people with the same full name can share a department and recurring collaborators. An affiliation source tied to the candidate by public ORCID employment and dates has different provenance from a raw string match or catalog affiliation. The same venue and topic provide supporting context only. A change of employer, topic or location can be normal; a year gap is context, not a contradiction. Year-gap bins are 0 for the same year, 1 for 1–2 years, 2 for 3–5 years and 3 for more than 5 years. Coverage counts indicate how much was checked, not identity strength.

Null means no comparable evidence. A false or unconfirmed match supplies no positive evidence and does not establish that two people are different. A missing ORCID, absent public work claim, uncertain employment dates, or an incomplete candidate search must not justify KEEP_SEPARATE. If the shortlist is truncated or the search is incomplete, expect uniquely identifying evidence to choose a candidate rather than relying on a ranking margin.

Return LINK only for a single candidate with a compatible name and corroboration that distinguishes them from alternatives. For example, an authenticated matching publisher position separates a supported candidate from others with the same name. When two candidates share the same name, lab and collaborators and no author-specific evidence separates them, return INSUFFICIENT_EVIDENCE. Treat two different valid accounts or affirmative incompatible names as meaningful conflict. Return KEEP_SEPARATE only with affirmative evidence distinguishing the authorship from every candidate in a complete search. KEEP_SEPARATE does not certify a new profile.

For LINK return the candidate index. For other outcomes return -1. Return the reason code and up to four concise evidence citations using the supplied candidate and peer indices. Use peer -1 for a candidate-level signal. A LINK citation must refer to the selected candidate. For abstention use the reason code and optionally cite observed evidence that explains the ambiguity. Return only the specified structured fields."""
VERDICTS = ('LINK','KEEP_SEPARATE','INSUFFICIENT_EVIDENCE')
REASONS = ('UNIQUE_CORROBORATION','VERIFIED_DISTINCTION','COMPETING_PROFILES','CORRELATED_CONTEXT','EVIDENCE_GAP')
CANDIDATE_SIGNALS = ('NAME','SAME_ACCOUNT','DISTINCT_ACCOUNT','INCOMPATIBLE_NAME','PUBLIC_WORK_CLAIM',
                     'PUBLISHER_POSITION','PUBLIC_EMPLOYMENT','DATED_CATALOG_AFFILIATION','RECURRING_COLLABORATORS')
PEER_SIGNALS = ('RAW_AFFILIATION','COLLABORATORS','TOPIC','VENUE')
SCHEMA = {'type':'OBJECT','properties':{
    'verdict':{'type':'STRING','enum':list(VERDICTS)},
    'candidate':{'type':'INTEGER'},
    'reason':{'type':'STRING','enum':list(REASONS)},
    'evidence':{'type':'ARRAY','maxItems':4,'items':{'type':'OBJECT','properties':{
        'candidate':{'type':'INTEGER'},'peer':{'type':'INTEGER'},
        'signal':{'type':'STRING','enum':list(CANDIDATE_SIGNALS+PEER_SIGNALS)},
    },'required':['candidate','peer','signal']}},
},'required':['verdict','candidate','reason','evidence']}
NAME_OPERATIONS = {
    'normalized_name','punctuation','diacritics','token_order','initials_or_omitted_tokens',
    'one_token_edit_requires_review','incompatible_full_names','insufficient_name_alignment','missing_name',
}
PEER_FIELDS = ('year_gap','raw_affiliation_match','rare_collaborator_overlap','same_topic','same_venue')
CASE_FIELDS = ('search_complete','shortlist_truncated','has_usable_raw_orcid','has_raw_affiliation',
               'candidate_count','eligible_candidate_count')
CANDIDATE_FIELDS = ('name_operation','compatible_aliases','uncertain_aliases','candidate_works',
                    'closest_known_work_gap','comparable_peers',
                    'rare_collaborators_repeated','account_relation','public_work_claim',
                    'publisher_position','public_employment','catalog_affiliation')
ENUMS = {
    'name_operation': NAME_OPERATIONS,
    'account_relation':{'same','different','unavailable'},
    'public_work_claim':{'owner','third_party','absent','unavailable'},
    'publisher_position':{'authenticated_position','reported_position','unconfirmed','unavailable'},
    'public_employment':{'dated_match','date_uncertain','unconfirmed',None},
    'catalog_affiliation':{'observed_date_match','match_timing_unconfirmed','unconfirmed','unavailable'},
}


def compact_evidence(features):
    require(0 < len(features) <= 12, 'Invalid candidate shortlist size')
    case = {k:features[0]['case_context'][k] for k in CASE_FIELDS}
    for key, value in case.items():
        require(type(value) is (int if key.endswith('_count') else bool) and value>=0,
                'Invalid case comparison value')
    require(case['candidate_count']>=case['eligible_candidate_count']>=len(features)
            and case['shortlist_truncated']==(case['eligible_candidate_count']>len(features)),
            'Candidate coverage does not match the shortlist')
    candidates = []
    for row in features:
        require({k:row['case_context'][k] for k in CASE_FIELDS}==case, 'Candidate case coverage differs')
        rich = row['rich_context']
        candidate = {k:rich[k] for k in CANDIDATE_FIELDS}
        for key, value in candidate.items():
            require(value in ENUMS[key] if key in ENUMS else (
                type(value) is int and value>=0 or key in ('rare_collaborators_repeated','closest_known_work_gap')
                and value is None),
                'Unexpected candidate context value')
        require(type(row['exact_full_name']) is bool and type(row['compatible_full_name']) is bool,
                'Invalid name comparison feature')
        require(len(rich['peers'])<=5, 'Peer evidence exceeds its bound')
        candidate.update(exact_full_name=row['exact_full_name'],compatible_full_name=row['compatible_full_name'],
                         peers=[{k:p[k] for k in PEER_FIELDS} for p in rich['peers']])
        for peer in candidate['peers']:
            for key, value in peer.items():
                expected = int if key in ('year_gap','rare_collaborator_overlap') else bool
                require(value is None or type(value) is expected and value>=0, 'Invalid peer comparison feature')
            require(peer['year_gap'] is None or peer['year_gap']<=3, 'Invalid publication date gap')
        candidates.append(candidate)
    return dict(case=case, candidates=candidates)


def cited_signal(candidate, citation):
    signal, peer = citation['signal'], citation['peer']
    if signal in PEER_SIGNALS:
        require(type(peer) is int and 0<=peer<len(candidate['peers']), 'Invalid peer evidence ordinal')
        paper = candidate['peers'][peer]
        return {
            'RAW_AFFILIATION': paper['raw_affiliation_match'] is True,
            'COLLABORATORS': (paper['rare_collaborator_overlap'] or 0)>0,
            'TOPIC': paper['same_topic'] is True,
            'VENUE': paper['same_venue'] is True,
        }[signal]
    require(type(peer) is int and peer==-1 and signal in CANDIDATE_SIGNALS, 'Invalid candidate evidence ordinal')
    return {
        'NAME': candidate['exact_full_name'] or candidate['compatible_full_name'],
        'SAME_ACCOUNT': candidate['account_relation']=='same',
        'DISTINCT_ACCOUNT': candidate['account_relation']=='different',
        'INCOMPATIBLE_NAME': candidate['name_operation']=='incompatible_full_names',
        'PUBLIC_WORK_CLAIM': candidate['public_work_claim']=='owner',
        'PUBLISHER_POSITION': candidate['publisher_position'] in ('authenticated_position','reported_position'),
        'PUBLIC_EMPLOYMENT': candidate['public_employment']=='dated_match',
        'DATED_CATALOG_AFFILIATION': candidate['catalog_affiliation']=='observed_date_match',
        'RECURRING_COLLABORATORS': (candidate['rare_collaborators_repeated'] or 0)>0,
    }[signal]


def validated_response(result, compact):
    candidates = compact['candidates']
    verdict,index,reason,citations = (result[k] for k in ('verdict','candidate','reason','evidence'))
    require(verdict in VERDICTS and reason in REASONS and type(index) is int and (
        0<=index<len(candidates) if verdict=='LINK' else index==-1),
        'Invalid decision or candidate ordinal')
    require(isinstance(citations,list) and len(citations)<=4, 'Invalid evidence citation list')
    seen = set()
    for c in citations:
        idx = c['candidate']
        require(type(idx) is int and 0<=idx<len(candidates)
                and cited_signal(candidates[idx],c), 'Evidence citation is not supported by the request')
        evidence_key = (idx,c['peer'],c['signal'])
        require(evidence_key not in seen, 'Duplicate evidence citation')
        seen.add(evidence_key)

    signals = {signal for _,_,signal in seen}
    if verdict=='LINK':
        chosen = candidates[index]
        require(reason=='UNIQUE_CORROBORATION' and all(idx==index for idx,_,_ in seen)
                and 'NAME' in signals and chosen['account_relation']!='different'
                and chosen['name_operation']!='incompatible_full_names', 'Link lacks consistent name support')
        direct = ('SAME_ACCOUNT' in signals or
                  'PUBLISHER_POSITION' in signals and chosen['publisher_position']=='authenticated_position')
        require(not any(i!=index and (candidate['account_relation']=='same'
                or candidate['publisher_position']=='authenticated_position')
                for i,candidate in enumerate(candidates)), 'A competing profile has direct evidence')
        context = ('PUBLIC_WORK_CLAIM' in signals and bool(signals & {
                   'PUBLISHER_POSITION','PUBLIC_EMPLOYMENT','DATED_CATALOG_AFFILIATION',
                   'RAW_AFFILIATION','RECURRING_COLLABORATORS'})) or (
                   bool(signals & {'PUBLIC_EMPLOYMENT','DATED_CATALOG_AFFILIATION','RAW_AFFILIATION'})
                   and 'RECURRING_COLLABORATORS' in signals)
        require(direct or context and compact['case']['search_complete']
                and not compact['case']['shortlist_truncated'], 'Link lacks corroboration or candidate coverage')
    elif verdict=='KEEP_SEPARATE':
        distinguished = {idx for idx,_,signal in seen if signal in {'DISTINCT_ACCOUNT','INCOMPATIBLE_NAME'}}
        require(reason=='VERIFIED_DISTINCTION' and compact['case']['search_complete']
                and not compact['case']['shortlist_truncated'] and len(distinguished)==len(candidates),
                'Separation requires complete search and affirmative evidence for each candidate')
    else:
        require(reason in ('COMPETING_PROFILES','CORRELATED_CONTEXT','EVIDENCE_GAP'), 'Invalid abstention reason')
    return dict(verdict=verdict,candidate=index,reason=reason,evidence=citations)
