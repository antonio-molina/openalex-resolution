"""Citation-safe Gemini response format, converted to the existing evidence contract."""
from . import adjudication_prompt as evidence
from .evidence import require

VERSION = 'author-comparison-v3'
PREFIX = evidence.PROMPT.split('For LINK return the candidate index.',1)[0].rstrip()
PROMPT = PREFIX + """

Return the exact structured fields below. All candidate and paper indices are zero-based.
- For LINK, set both candidate and name_candidate to the selected candidate index. name_candidate is the required NAME citation. Use it only when the supplied candidate has exact_full_name or compatible_full_name. Always set name_candidate to -1 for KEEP_SEPARATE and INSUFFICIENT_EVIDENCE. Set candidate to -1 for either of those verdicts.
- Profile-level citations go in profile_evidence and contain only candidate and signal. SAME_ACCOUNT, DISTINCT_ACCOUNT, INCOMPATIBLE_NAME, PUBLIC_WORK_CLAIM, PUBLISHER_POSITION, PUBLIC_EMPLOYMENT, DATED_CATALOG_AFFILIATION and RECURRING_COLLABORATORS are profile-level. RECURRING_COLLABORATORS summarizes multiple papers and has no paper index.
- Paper-level citations go in paper_evidence and contain candidate, peer and signal. peer must be the index of a specific paper within that candidate's peers array. Only RAW_AFFILIATION, COLLABORATORS, TOPIC and VENUE can cite a paper. A missing paper index cannot be filled with a dummy value.
- Use at most four citations total, including the mandatory name citation for LINK. Provide the strongest grounded corroboration first. For LINK, cite only the selected candidate. Use empty arrays for evidence you do not have.

Examples of the response shape, using hypothetical indices and evidence:
Authenticated exact publisher position and compatible name for candidate 1:
{"verdict":"LINK","candidate":1,"name_candidate":1,"reason":"UNIQUE_CORROBORATION","profile_evidence":[{"candidate":1,"signal":"PUBLISHER_POSITION"}],"paper_evidence":[]}

Candidate 0 has compatible name, corroborated recurring coauthors and exact affiliation on peer paper 2:
{"verdict":"LINK","candidate":0,"name_candidate":0,"reason":"UNIQUE_CORROBORATION","profile_evidence":[{"candidate":0,"signal":"RECURRING_COLLABORATORS"}],"paper_evidence":[{"candidate":0,"peer":2,"signal":"RAW_AFFILIATION"}]}

Candidates have overlapping context with no unique identity evidence:
{"verdict":"INSUFFICIENT_EVIDENCE","candidate":-1,"name_candidate":-1,"reason":"CORRELATED_CONTEXT","profile_evidence":[],"paper_evidence":[]}

The examples illustrate the format. Apply the decision and candidate-coverage rules to the actual case. Output only the requested fields."""
PROFILE_SIGNALS = tuple(s for s in evidence.CANDIDATE_SIGNALS if s!='NAME')


def citation_list(signals, *, paper):
    properties = {'candidate':{'type':'INTEGER','minimum':0,'maximum':11},
                  'signal':{'type':'STRING','enum':list(signals)}}
    if paper:
        properties['peer'] = {'type':'INTEGER','minimum':0,'maximum':4}
    return {'type':'ARRAY','maxItems':4,'items':{'type':'OBJECT','properties':properties,
                                               'required':list(properties)}}


SCHEMA = {'type':'OBJECT','properties':{
    'verdict':{'type':'STRING','enum':list(evidence.VERDICTS)},
    'candidate':{'type':'INTEGER','minimum':-1,'maximum':11},
    'name_candidate':{'type':'INTEGER','minimum':-1,'maximum':11,
                      'description':'Required name citation. For LINK equal candidate, otherwise -1.'},
    'reason':{'type':'STRING','enum':list(evidence.REASONS)},
    'profile_evidence':citation_list(PROFILE_SIGNALS,paper=False),
    'paper_evidence':citation_list(evidence.PEER_SIGNALS,paper=True),
}, 'required':['verdict','candidate','name_candidate','reason','profile_evidence','paper_evidence']}


def canonical_response(reply):
    """Render explicit citation scopes in the form required by the original validator."""
    verdict, index, name = (reply[key] for key in ('verdict','candidate','name_candidate'))
    require(type(name) is int and name==(index if verdict=='LINK' else -1),
            'Required name citation does not refer to the selected candidate')
    profile, paper = reply['profile_evidence'],reply['paper_evidence']
    require(isinstance(profile,list) and isinstance(paper,list), 'Invalid citation lists')
    citations = []
    if verdict=='LINK':
        citations.append(dict(candidate=name,peer=-1,signal='NAME'))
    for c in profile:
        require(isinstance(c,dict) and set(c)=={'candidate','signal'} and c['signal'] in PROFILE_SIGNALS,
                'Invalid profile-level citation')
        citations.append(dict(c,peer=-1))
    for c in paper:
        require(isinstance(c,dict) and set(c)=={'candidate','peer','signal'}
                and type(c['peer']) is int and c['peer']>=0 and c['signal'] in evidence.PEER_SIGNALS,
                'Invalid paper-level citation')
        citations.append(c)
    return dict(verdict=verdict,candidate=index,reason=reply['reason'],evidence=citations)
