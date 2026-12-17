import json,gzip,time,urllib.parse,urllib.request
from datetime import datetime,timedelta,timezone
from concurrent.futures import ThreadPoolExecutor
B='https://monitor.protezionecivile.fvg.it/api'
Z0=datetime(2023,10,15);fine=datetime.now(timezone.utc).replace(tzinfo=None)
out={35:{},144:{},86:{},9:{}};job=[]
def g(u):
    for k in range(4):
        try:return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'idrometri-jalmicco'}),timeout=90))
        except Exception:time.sleep(3)
    return {}
def fai(j):
    s,a=j;q=urllib.parse.urlencode({'from':f'{a:%Y-%m-%d %H:%M:%S}','to':f'{a+timedelta(days=45):%Y-%m-%d %H:%M:%S}','last':10000,'offset':0},quote_via=urllib.parse.quote)
    for m in g(f'{B}/stations/{s}/sensors/24/measures?{q}').get('measures',[]):
        if m.get('value') is not None:out[s][int((datetime.strptime(m['dt'],'%Y-%m-%d %H:%M:%S')-Z0).total_seconds()//900)]=round(float(m['value'])*100)
for s in out:
    a=datetime(2025,10,10)
    while a<fine:job.append((s,a));a+=timedelta(days=45)
with ThreadPoolExecutor(4) as ex:list(ex.map(fai,job))
N=int((fine-Z0).total_seconds()//900)+1
open('storico.json.gz','wb').write(gzip.compress(json.dumps({'liv':{s:[v.get(i) for i in range(N)] for s,v in out.items()}}).encode(),9))
