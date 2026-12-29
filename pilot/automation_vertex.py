"""Bounded EU Vertex adjudication over de-identified comparison features."""
import json
from pathlib import Path
import subprocess
import sys

from . import adjudication_citations, adjudication_prompt
from .authorship_review_cases import digest
from .evidence import require
from .extract import PROJECT

MODEL = 'gemini-3.1-flash-lite'
REGION = 'eu'
VERSION = 'compact-author-comparison-v1'
PROMPT_VERSIONS = (VERSION, adjudication_prompt.VERSION, adjudication_citations.VERSION)
LIMIT = 12
OUTPUT_LIMIT = 256
PROMPT_LIMIT = 6000
INPUT_USD_PER_MILLION = 0.275
OUTPUT_USD_PER_MILLION = 1.65
PLANNING_LIMIT_USD = 0.10
VERDICTS = ('LINK', 'KEEP_SEPARATE', 'INSUFFICIENT_EVIDENCE')
SIGNALS = ('NAME', 'SAME_ACCOUNT', 'AFFILIATION', 'COLLABORATORS', 'COMPETING_CANDIDATES', 'MISSING_EVIDENCE')
PROMPT = (
    'Compare the anonymous authorship with the indexed candidate profiles using only the supplied features. '
    'A matching name or employer is insufficient on its own. Null is unknown. Rare collaborators and an exact '
    'affiliation can recur among different people in the same team. An unresolved comparison should abstain. '
    'Choose LINK only when positive evidence singles out one candidate. KEEP_SEPARATE requires positive evidence '
    'for separation. Return candidate index for LINK, otherwise -1, and up to four applicable signal labels. '
    'Output only the schema fields. Do not look up or infer identifiers.'
)
SCHEMA = {'type':'OBJECT', 'properties': {
    'verdict': {'type':'STRING','enum':list(VERDICTS)},
    'candidate': {'type':'INTEGER'},
    'signals': {'type':'ARRAY','maxItems':4,'items':{'type':'STRING','enum':list(SIGNALS)}},
}, 'required':['verdict','candidate','signals']}


def cloud_session():
    def config(args):
        result = subprocess.run(['gcloud', *args], capture_output=True, text=True, timeout=30)
        require(result.returncode == 0, 'Unable to verify the existing Scitility Cloud configuration')
        return result.stdout.strip()

    require(config(['config','get-value','project']) == PROJECT and
            config(['auth','list','--filter=status:ACTIVE','--format=value(account)']),
            'Unexpected GCP account or project')
    root = Path(config(['info','--format=value(installation.sdk_root)']))
    require((root/'lib/googlecloudsdk').is_dir(), 'Missing Cloud SDK client libraries')
    sys.path[0:0] = [str(root/'lib'), str(root/'lib/third_party')]
    from googlecloudsdk.core.credentials import requests
    return requests.GetSession(timeout=30, allow_account_impersonation=False,
                               redact_request_body_reason='private pilot',
                               redact_response_body_reason='private pilot')


class VertexAdjudicator:
    def __init__(self, directory, *, send=False, prior_usd=0, version=adjudication_citations.VERSION, previews=None):
        self.directory = directory
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.send = send
        self.session = None
        self.attempted = sum(1 for _ in directory.glob('*.json'))
        self.failed = False
        self.unavailable = {}
        require(version in PROMPT_VERSIONS, 'Unknown adjudication prompt version')
        self.version = version
        self.previews = previews
        self.rich = version != VERSION
        self.citation_safe = version == adjudication_citations.VERSION
        self.format = adjudication_citations if self.citation_safe else adjudication_prompt
        input_limit = adjudication_prompt.PROMPT_LIMIT if self.rich else PROMPT_LIMIT
        output_limit = adjudication_prompt.OUTPUT_LIMIT if self.rich else OUTPUT_LIMIT
        estimate = LIMIT * (input_limit * INPUT_USD_PER_MILLION + output_limit * OUTPUT_USD_PER_MILLION)/1e6
        require(estimate <= PLANNING_LIMIT_USD and prior_usd + PLANNING_LIMIT_USD <= 300,
                'Inference planning cap exceeded')

    def request_body(self, features):
        keys = ('exact_full_name','compatible_full_name','same_valid_raw_account','raw_affiliation_match',
                'catalog_affiliation_match','comparable_peer_bylines','shared_rare_collaborators')
        if self.rich:
            compact = adjudication_prompt.compact_evidence(features)
        else:
            compact = [{k: row[k] for k in keys} for row in features]
            require(all(type(v) in (bool,int,type(None)) for row in compact for v in row.values()),
                    'Unexpected model input')
        return {
            'systemInstruction': {'parts':[{'text':self.format.PROMPT if self.rich else PROMPT}]},
            'contents': [{'role':'user','parts':[{'text':json.dumps(compact,separators=(',',':'))}]}],
            'generationConfig': {'temperature':0,
                'maxOutputTokens':adjudication_prompt.OUTPUT_LIMIT if self.rich else OUTPUT_LIMIT,
                'thinkingConfig':{'thinkingLevel':'LOW' if self.rich else 'MINIMAL'},
                'responseMimeType':'application/json',
                'responseSchema':self.format.SCHEMA if self.rich else SCHEMA},
        }

    def __call__(self, features):
        body = self.request_body(features)
        request_id = digest(dict(body=body, model=MODEL, region=REGION, version=self.version))
        input_limit = adjudication_prompt.PROMPT_LIMIT if self.rich else PROMPT_LIMIT
        if len(json.dumps(body).encode()) > input_limit:
            return dict(status='context_budget_exceeded', request_id=request_id)
        if self.previews is not None:
            self.previews.mkdir(mode=0o700,parents=True,exist_ok=True)
            path = self.previews/f'{request_id}.json'
            if not path.exists():
                path.write_text(json.dumps(body,indent=2)+'\n')
        receipt = self.directory / f'{request_id}.json'
        if receipt.exists():
            result = json.loads(receipt.read_text())
            require(result.get('request') == body and result.get('model') == MODEL
                    and result.get('region') == REGION and result.get('prompt_version')==self.version,
                    'Cached request differs from the scored evidence')
        elif request_id in self.unavailable:
            return self.unavailable[request_id]
        elif not self.send or self.failed or self.attempted >= LIMIT:
            result = dict(status='unavailable' if self.failed else 'not_run', request_id=request_id)
            self.unavailable[request_id] = result
            return result
        else:
            result = self.request(body, receipt, len(features))
        recommendation = {k:result[k] for k in ('status','verdict','signals','reason','evidence','model_version')
                          if k in result}
        recommendation['request_id'] = request_id
        if recommendation.get('verdict') == 'LINK':
            candidate = result.get('candidate')
            require(type(candidate) is int and 0 <= candidate < len(features), 'Invalid cached candidate ordinal')
            recommendation['suggested_profile_ref'] = features[candidate]['candidate_ref']
        if not receipt.exists():
            self.unavailable[request_id] = recommendation
        return recommendation

    def request(self, body, receipt, count):
        if self.session is None:
            try:
                self.session = cloud_session()
            except Exception:
                self.failed = True
                return dict(status='authentication_unavailable')
        self.attempted += 1
        data = dict(status='pending', model=MODEL, region=REGION, prompt_version=self.version, request=body)
        # Reserve the request hash before sending. A transport interruption leaves a receipt for review.
        with receipt.open('x') as stream:
            json.dump(data, stream, indent=2)
        url = (f'https://aiplatform.{REGION}.rep.googleapis.com/v1/projects/{PROJECT}/locations/{REGION}'
               f'/publishers/google/models/{MODEL}:generateContent')
        try:
            response = self.session.post(url, json=body, timeout=35)
            data['http_status'] = response.status_code
            if response.status_code == 200:
                content = response.json()
                data.update(response_id=content.get('responseId'), model_version=content.get('modelVersion'),
                            usage=content.get('usageMetadata',{}))
                candidate = content['candidates'][0]
                data['finish_reason'] = candidate.get('finishReason')
                parsed = json.loads(''.join(p['text'] for p in candidate['content']['parts']
                                            if not p.get('thought')))
                require(data['finish_reason']=='STOP', 'Incomplete adjudication')
                code, index = parsed.get('verdict'), parsed.get('candidate')
                if code in VERDICTS and type(index) is int and (0<=index<count if code=='LINK' else index==-1):
                    # Preserve only the decision for evaluation even if evidence validation rejects it.
                    data.update(raw_verdict=code, raw_candidate=index)
                if self.rich:
                    compact = json.loads(body['contents'][0]['parts'][0]['text'])
                    if parsed.get('reason') in adjudication_prompt.REASONS:
                        data['raw_reason'] = parsed['reason']
                    citations = parsed.get('evidence')
                    if isinstance(citations,list) and len(citations)<=4 and all(
                            isinstance(c,dict) and type(c.get('candidate')) is int
                            and type(c.get('peer')) is int and c.get('signal') in
                            adjudication_prompt.CANDIDATE_SIGNALS+adjudication_prompt.PEER_SIGNALS
                            for c in citations):
                        data['raw_evidence'] = [{k:c[k] for k in ('candidate','peer','signal')} for c in citations]
                    try:
                        canonical = adjudication_citations.canonical_response(parsed) if self.citation_safe else parsed
                        verdict = adjudication_prompt.validated_response(canonical, compact)
                    except (ValueError, KeyError, TypeError) as error:
                        data.update(status='response_rejected', error_type=type(error).__name__)
                        # ValueError messages are fixed by the local evidence validator.
                        if type(error) is ValueError:
                            data['validation_failure'] = str(error)
                        elif self.citation_safe and type(error) is KeyError:
                            data['validation_failure'] = 'Missing required response field'
                else:
                    code, index, signals = parsed['verdict'], parsed['candidate'], parsed['signals']
                    require(code in VERDICTS and type(index) is int
                            and (0 <= index < count if code == 'LINK' else index == -1)
                            and len(signals) <= 4 and all(s in SIGNALS for s in signals), 'Malformed adjudication')
                    verdict = dict(verdict=code,candidate=index,signals=signals)
                if data['status']!='response_rejected':
                    data.update(status='completed', **verdict)
            else:
                data['status'] = 'service_rejected'
                error = response.json().get('error', {})
                data['service_status'] = error.get('status')
                self.failed = response.status_code in (400,401,403,404)
        except Exception as error:
            data.update(status='request_failed', error_type=type(error).__name__)
        temporary = receipt.with_suffix('.tmp')
        temporary.write_text(json.dumps(data,indent=2)+'\n')
        temporary.replace(receipt)
        return data
