import json, gzip, time, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from concurrent.futures import ThreadPoolExecutor
B='https://monitor.protezionecivile.fvg.it/api'
def g(p,n=4):
    for k in range(n):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(B+p,headers={'User-Agent':'idrometri-jalmicco'}),timeout=90))
        except Exception as e: err=e; time.sleep(3)
    return {'measures':[],'errore':str(err)}
def mis(sid,sen,a,b):
    q=urllib.parse.urlencode({'from':f'{a:%Y-%m-%d %H:%M:%S}','to':f'{b:%Y-%m-%d %H:%M:%S}','last':10000,'offset':0},quote_via=urllib.parse.quote)
    return g(f'/stations/{sid}/sensors/{sen}/measures?{q}')
Z0=datetime(2023,10,15); fine=datetime.now(timezone.utc).replace(tzinfo=None)
IDS=[203,30,86,200,141,631,630,88,125,66,67,115]
job=[]
for s in IDS:
    a=Z0 if s not in(630,631) else datetime(2026,3,1)
    while a<fine: job.append((s,a)); a+=timedelta(days=45)
out={s:{} for s in IDS}; err=[]
def fai(j):
    s,a=j; d=mis(s,24,a,a+timedelta(days=45))
    if d.get('errore'): err.append([s,str(a),d['errore']])
    for m in d.get('measures',[]):
        if m.get('value') is not None:
            t=datetime.strptime(m['dt'],'%Y-%m-%d %H:%M:%S')
            out[s][int((t-Z0).total_seconds()//900)]=round(float(m['value'])*100)
with ThreadPoolExecutor(4) as ex: list(ex.map(fai,job))
R={}
for s in (221,610,229,189,141,36,48,210,517,594,86):
    for sen in (53,54,55,57):
        d=mis(s,sen,fine-timedelta(hours=3),fine+timedelta(days=1)); R[f'{s}/{sen}']=d.get('measures',[])[-2:]
N=int((fine-Z0).total_seconds()//900)+1
res={'z0':'2023-10-15T00:00Z','err':err,'pioggia':R,'liv':{s:[v.get(i) for i in range(N)] for s,v in out.items()}}
open('storico.json.gz','wb').write(gzip.compress(json.dumps(res,separators=(',',':')).encode(),9))
print({s:len(v) for s,v in out.items()},err[:5])
