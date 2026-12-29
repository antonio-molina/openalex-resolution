"""From project directory: python3 scripts/versions.py [--plan] 01metadata ... (SQL stems). Run serially."""
import csv,datetime,hashlib,json,math,pathlib,re,subprocess,sys,uuid
P='singular-ally-404614'
L='europe-west2'
R=pathlib.Path('reports/phase-1-versions')
ledger=R/'cost-ledger.csv'
rate=16
def call(*args):
    return subprocess.run(['bq','--quiet','--project_id='+P,'--location='+L,'--format=json',*args],capture_output=True,text=True)
def run(key):
    assert re.fullmatch('[0-9][0-9][a-zA-Z0-9_-]+',key)
    path=pathlib.Path('sql/01-versions',key+'.sql')
    q=path.read_text().strip().rstrip(';')
    assert re.match('^(CREATE TEMP TABLE|SELECT|WITH) ',q.replace('\n',' '),re.I) and ';' not in q
    assert all(t.startswith(P+'.openalex_sept26.') or (key=='20load' and t=='singular-ally-404614.region-europe-west2.INFORMATION_SCHEMA.JOBS_BY_USER') or (key=='24history' and t=='singular-ally-404614.region-europe-west2.INFORMATION_SCHEMA.JOBS_BY_PROJECT') for t in re.findall(r'`([^`]+)`',q))
    digest=hashlib.sha256(path.read_bytes()).hexdigest()
    rows=list(csv.DictReader(ledger.open()))
    if rows and rows[-1]['status']=='unknown':
        sys.exit('Reconcile unknown job before proceeding')
    cumulative=float(rows[-1]['cumulative_usd']) if rows else 0
    dry=cap=processed=billed=slot=estimate=job=''
    def log(status,note=''):
        with ledger.open('a') as f:
            csv.writer(f).writerow(['oa1v',1,datetime.datetime.now(datetime.timezone.utc).isoformat(),P,L,'openalex_sept26',key,path,digest,job,status,dry,cap,processed,billed,slot,'on-demand planning',rate,estimate,cumulative,4,note])
        print(key,status,dry,billed,note[:200],flush=True)
    temp=key.endswith('_temp')
    session=R/'.session'
    if temp:
        q=q.split(' AS\n',1)[1]
    args=['query','--use_legacy_sql=false']
    if int(key[:2])>=10:
        if key!='10start':
            args.append('--session_id='+session.read_text())
    d=call(*args,'--dry_run=true',q)
    out=d.stdout+d.stderr
    m=re.search(r'([0-9]+) bytes',out) or re.search(r'"totalBytesProcessed"\s*:\s*"?(\d+)',out)
    if d.returncode or not m:
        log('dry error',out[:500]);sys.exit(1)
    dry=int(m[1])
    cap=min(100*2**30,max(64*2**20,math.ceil(dry*1.03)+32*2**20))
    estimate=max(dry,10*2**20)*rate/2**40
    if dry>cap or cumulative+cap*rate/2**40>12:
        log('blocked','bytes gate');sys.exit(1)
    log('plan','maximum USD '+str(cap*rate/2**40))
    if '--plan' in sys.argv:return
    result=R/'results'/(key+'.json')
    assert not result.exists()
    job='oa1v_'+uuid.uuid4().hex
    if key=='10start':
        assert not session.exists()
        args.append('--create_session=true')
    if temp:
        q=path.read_text().strip()
        assert re.fullmatch(r'CREATE TEMP TABLE [a-z0-9_]+ AS\n.*',q,re.S)
    res=call('--job_id='+job,*args,'--maximum_bytes_billed='+str(cap),'--max_rows=20000',q)
    j=call('show','-j',job)
    if j.returncode:
        log('unknown',j.stdout[:300]+res.stdout[:300]);sys.exit(1)
    data=json.loads(j.stdout)
    s=data['statistics']
    a=s['query']
    processed=a.get('totalBytesProcessed',0)
    billed=a.get('totalBytesBilled',0)
    slot=a.get('totalSlotMs',s.get('totalSlotMs',''))
    estimate=int(billed)*rate/2**40
    cumulative+=estimate
    reserved=s.get('reservation_id') or s.get('reservationId') or s.get('edition')
    note='cache='+str(a.get('cacheHit'))+' reservation='+str(reserved)
    if res.returncode or data['status'].get('errorResult'):
        log('error',note+res.stdout[:400]+res.stderr[:300]);sys.exit(1)
    log('done',note)
    if key=='10start':session.write_text(s['sessionInfo']['sessionId'])
    if temp or key=='10start':
        result.write_text(json.dumps({'statement':a['statementType'],'job':job}))
    else:
        result.write_text(json.dumps(json.JSONDecoder().raw_decode(res.stdout.lstrip())[0],indent=2,ensure_ascii=False))
    if reserved and reserved!='unreserved':sys.exit('review pricing')
for arg in sys.argv[1:]:
    if arg!='--plan':run(arg)
